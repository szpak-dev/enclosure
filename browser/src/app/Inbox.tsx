import {
  useMantineTheme,
  ActionIcon,
  Alert,
  Badge,
  Button,
  Divider,
  Drawer,
  Group,
  Indicator,
  Loader,
  Menu,
  Paper,
  SegmentedControl,
  Stack,
  Text,
} from "@mantine/core";
import { useDisclosure, useMediaQuery } from "@mantine/hooks";
import { notifications } from "@mantine/notifications";
import {
  IconBell,
  IconBellExclamation,
  IconLogout,
  IconUserCircle,
} from "@tabler/icons-react";
import {
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { EmbeddedLink, type Entity, type Target } from "@siren-js/client";
import { useMemo, useState, type ReactElement } from "react";
import {
  BrowserContract,
  Destination,
  HttpStatus,
  InboxFilter,
  InboxOperation,
  InboxParameter,
  MutationNetwork,
  QueryScope,
  Receipt,
  Refresh,
  Relation,
  WorkKind,
  type Notice,
} from "../client/BrowserContract";
import { SirenResponseError } from "../client/SirenClient";
import { useAccount, type Account } from "./providers/SessionProvider";

enum MessageState {
  Closed = "closed",
  Showing = "showing",
}

type DrawerMessage =
  | { kind: MessageState.Closed }
  | { kind: MessageState.Showing; entry: Notice["entry"] };

type InboxProps = {
  follow: (target: Target) => void;
};
type Page = { entity: Entity; items: Notice[] };
type Update = {
  operation: InboxOperation;
  entity: Entity;
  values: Record<string, string>;
};
class InboxClient {
  readonly contract = new BrowserContract();
  readonly item: ReturnType<BrowserContract["item"]>;
  constructor(readonly account: Account) {
    this.item = this.contract.item(account.itemIdLimit);
  }
  async page(target: string, signal: AbortSignal): Promise<Page> {
    const entity = await this.account.client.get(target, { signal });
    const meta = this.contract.page.parse(entity.properties);
    if (
      meta.has_more &&
      !entity.links.some((link) => link.rel.includes(Relation.Next))
    )
      throw new Error("Missing next page.");
    const items = entity.entities.map((item) => {
      if (item instanceof EmbeddedLink) throw new Error("Missing inbox entry.");
      return this.item.parse(item.properties);
    });
    return { entity, items };
  }
  async update({ operation, entity, values }: Update): Promise<void> {
    await this.account.client.execute(
      this.contract.action(entity, operation),
      values,
    );
  }
}

export function UserMenu(): ReactElement {
  const account = useAccount();
  const logout = useMutation({
    networkMode: MutationNetwork.Immediate,
    mutationFn: account.signOut,
    retry: false,
    onError: () => {
      if (!account.client.active) return;
      notifications.show({
        closeButtonProps: { "aria-label": "Dismiss notification" },
        color: "red",
        message: "Sign-out failed. Try again.",
      });
    },
  });
  return (
    <Menu position="bottom-end">
      <Menu.Target>
        <ActionIcon
          aria-label={`Account for ${account.username}`}
          variant="subtle"
          color="gray"
          size="lg"
          loading={logout.isPending}
        >
          <IconUserCircle />
        </ActionIcon>
      </Menu.Target>
      <Menu.Dropdown>
        <Menu.Label>{account.username}</Menu.Label>
        <Menu.Item
          leftSection={<IconLogout size={16} />}
          onClick={() => logout.mutate()}
        >
          Sign out
        </Menu.Item>
      </Menu.Dropdown>
    </Menu>
  );
}

export function NotificationBell(props: InboxProps): ReactElement {
  const account = useAccount();
  const [opened, drawer] = useDisclosure();
  const api = useMemo(() => new InboxClient(account), [account]);
  const summary = useQuery({
    queryKey: [
      QueryScope.Inbox,
      account.id,
      QueryScope.Summary,
      account.summary,
    ],
    queryFn: async ({ signal }) =>
      api.contract.summary.parse(
        (await account.client.get(account.summary, { signal })).properties,
      ),
    retry: false,
    refetchInterval: Refresh.Summary,
    refetchIntervalInBackground: false,
    refetchOnWindowFocus: true,
  });
  const label = summary.isError
    ? "Notifications unavailable"
    : summary.isPending
      ? "Loading notifications"
      : `Notifications, ${summary.data.pending_count} pending request${summary.data.pending_count === 1 ? "" : "s"}`;
  return (
    <>
      <Indicator
        color="red"
        size={17}
        disabled={!summary.data || summary.data.pending_count === 0}
        label={summary.data && summary.data.pending_count}
      >
        <ActionIcon
          size="lg"
          variant="subtle"
          color={summary.isError ? "red" : "gray"}
          aria-label={label}
          title={label}
          onClick={() => {
            drawer.open();
            void summary.refetch();
          }}
        >
          {summary.isError ? (
            <IconBellExclamation size={21} />
          ) : (
            <IconBell size={21} />
          )}
        </ActionIcon>
      </Indicator>
      <NotificationDrawer
        {...props}
        api={api}
        opened={opened}
        close={drawer.close}
        label={label}
      />
    </>
  );
}

function NotificationDrawer({
  api,
  opened,
  close,
  label,
  follow,
}: InboxProps & {
  api: InboxClient;
  opened: boolean;
  close: () => void;
  label: string;
}): ReactElement {
  const account = api.account;
  const [message, setMessage] = useState<DrawerMessage>({
    kind: MessageState.Closed,
  });
  const [filter, setFilter] = useState(InboxFilter.Pending);
  const theme = useMantineTheme();
  const narrow = useMediaQuery(`(max-width: ${theme.breakpoints.sm})`);
  const queries = useQueryClient();
  const url = new URL(account.inbox);
  url.searchParams.set(InboxParameter.Filter, filter);
  url.searchParams.set(InboxParameter.Limit, String(account.pageLimit));
  const pages = useInfiniteQuery({
    queryKey: [QueryScope.Inbox, account.id, QueryScope.Page, url.href],
    enabled: opened,
    initialPageParam: url.href,
    queryFn: ({ signal, pageParam }) => api.page(pageParam, signal),
    retry: false,
    getNextPageParam: ({ entity }) => {
      const next = entity.links.find((link) =>
        link.rel.includes(Relation.Next),
      );
      if (next) return next.href.toString();
      return undefined;
    },
  });
  const change = useMutation({
    networkMode: MutationNetwork.Immediate,
    mutationFn: (update: Update) => api.update(update),
    retry: false,
    onSuccess: async () => {
      if (!account.client.active) return;
      await queries.invalidateQueries({
        queryKey: [QueryScope.Inbox, account.id],
      });
    },
    onError: async (error) => {
      if (!account.client.active) return;
      const revoked =
        error instanceof SirenResponseError &&
        (error.status === HttpStatus.Forbidden ||
          error.status === HttpStatus.NotFound);
      if (revoked) {
        setMessage({ kind: MessageState.Closed });
        await queries.resetQueries({
          queryKey: [QueryScope.Inbox, account.id],
        });
        if (!account.client.active) return;
      }
      notifications.show({
        closeButtonProps: { "aria-label": "Dismiss notification" },
        color: "red",
        message: revoked
          ? "This notification is no longer available."
          : "Could not change read status. Refresh the inbox and try again.",
      });
    },
  });
  const first = pages.data && pages.data.pages[0];
  return (
    <Drawer
      opened={opened}
      onClose={() => {
        setMessage({ kind: MessageState.Closed });
        close();
      }}
      closeButtonProps={{ "aria-label": "Close notifications" }}
      title="Notifications"
      styles={{ title: theme.headings.sizes.h3 }}
      size={narrow ? "100%" : "md"}
      position="right"
      returnFocus
    >
      <Stack>
        <Text size="sm" c="dimmed" aria-live="polite">
          {label}
        </Text>
        <SegmentedControl
          aria-label="Filter inbox"
          fullWidth
          value={filter}
          onChange={(value) => {
            setMessage({ kind: MessageState.Closed });
            setFilter(api.contract.pageFilter.parse(value));
          }}
          data={[
            { label: "Pending", value: InboxFilter.Pending },
            { label: "Unread", value: InboxFilter.Unread },
            { label: "All", value: InboxFilter.All },
          ]}
        />
        {message.kind === MessageState.Showing && (
          <Alert
            title={message.entry.title}
            withCloseButton
            closeButtonLabel="Close message"
            onClose={() => setMessage({ kind: MessageState.Closed })}
          >
            <Text style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>
              {message.entry.description}
            </Text>
          </Alert>
        )}
        {first && (
          <Button
            variant="subtle"
            size="compact-sm"
            disabled={change.isPending}
            onClick={() =>
              change.mutate({
                operation: InboxOperation.AllRead,
                entity: first.entity,
                values: {},
              })
            }
          >
            Mark all read
          </Button>
        )}
        {pages.isPending ? (
          <Loader role="status" aria-label="Loading notifications" />
        ) : pages.isError ? (
          <Alert color="red" title="Unable to load the inbox">
            <Button variant="light" onClick={() => void pages.refetch()}>
              Retry
            </Button>
          </Alert>
        ) : (
          <NotificationList
            show={(entry) => setMessage({ kind: MessageState.Showing, entry })}
            pages={pages.data.pages}
            busy={change.isPending}
            change={(update) => change.mutateAsync(update)}
            open={(href) => {
              if (!account.client.active) return;
              setMessage({ kind: MessageState.Closed });
              close();
              follow(href);
            }}
          />
        )}
        {pages.hasNextPage && (
          <Button
            variant="default"
            loading={pages.isFetchingNextPage}
            onClick={() => void pages.fetchNextPage()}
          >
            Load more
          </Button>
        )}
      </Stack>
    </Drawer>
  );
}

type ItemControls = {
  show: (entry: Notice["entry"]) => void;
  busy: boolean;
  change: (update: Update) => Promise<void>;
  open: (href: string) => void;
};
function NotificationList({
  pages,
  ...controls
}: ItemControls & { pages: Page[] }): ReactElement {
  const rows = pages.flatMap((page) =>
    page.items.map((notice) => (
      <NotificationItem
        key={JSON.stringify(notice.entry.key)}
        notice={notice}
        entity={page.entity}
        {...controls}
      />
    )),
  );
  return rows.length ? (
    <Stack gap="sm">{rows}</Stack>
  ) : (
    <Text ta="center" py="xl" c="dimmed">
      No notifications in this view.
    </Text>
  );
}

function NotificationItem({
  notice,
  entity,
  change,
  open,
  show,
  busy,
}: ItemControls & { notice: Notice; entity: Entity }): ReactElement {
  const { entry, receipt } = notice;

  const read = receipt.kind === Receipt.Read;
  const toggle = () =>
    change({
      operation: read ? InboxOperation.Unread : InboxOperation.Read,
      entity,
      values: entry.key,
    });
  async function inspect(): Promise<void> {
    if (entry.destination.kind === Destination.Inline) show(entry);
    if (!read) await toggle();
    if (entry.destination.kind === Destination.Link)
      open(entry.destination.href.slice(1));
  }
  return (
    <Paper p="md" radius="md" withBorder component="article">
      <Stack gap="xs">
        <Group justify="space-between">
          <Text fw={600}>{entry.title}</Text>
          {entry.work.kind === WorkKind.Request && (
            <Badge variant="light">{entry.work.state}</Badge>
          )}
        </Group>
        <Text size="sm" lineClamp={3}>
          {entry.description}
        </Text>
        <Text size="xs" c="dimmed">
          {new Date(entry.created_at).toLocaleString()}
        </Text>
        {entry.work.kind === WorkKind.Request && (
          <Text size="xs">
            Expiry · {new Date(entry.work.expires_at).toLocaleString()}
          </Text>
        )}
        <Text size="xs" fw={500}>
          {receipt.kind === Receipt.Read
            ? `Read · ${new Date(receipt.read_at).toLocaleString()}`
            : "Unread"}
        </Text>
        <Divider />
        <Group justify="space-between">
          <Button
            size="xs"
            variant="light"
            disabled={busy}
            onClick={() => void inspect().catch(() => undefined)}
          >
            {entry.destination.kind === Destination.Link
              ? "Open"
              : "View message"}
          </Button>
          <Button
            size="compact-xs"
            variant="subtle"
            disabled={busy}
            onClick={() => void toggle().catch(() => undefined)}
          >
            {read ? "Mark unread" : "Mark read"}
          </Button>
        </Group>
      </Stack>
    </Paper>
  );
}
