import {
  Alert,
  Button,
  Center,
  Container,
  Loader,
  Paper,
  PasswordInput,
  Stack,
  Text,
  TextInput,
  Title,
} from "@mantine/core";
import { notifications } from "@mantine/notifications";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  createContext,
  useContext,
  useState,
  type FormEvent,
  type ReactElement,
} from "react";
import { SirenClient } from "../../client/SirenClient";
import {
  BrowserContract,
  type BrowserShell,
  ClientKind,
  QueryScope,
  SessionKind,
} from "../../client/BrowserContract";

export type Account = {
  id: string;
  username: string;
  summary: string;
  inbox: string;
  pageLimit: number;
  itemIdLimit: number;
  client: SirenClient;
  canApprove: boolean;
  approvals: string;
  signOut: () => Promise<void>;
};

type BrowserSession =
  | {
      kind: SessionKind.Anonymous;
      signIn: (username: string, password: string) => Promise<void>;
    }
  | { kind: SessionKind.Authenticated; account: Account };

const AccountContext = createContext<Account | SessionKind.Anonymous>(
  SessionKind.Anonymous,
);

export function useAccount(): Account {
  const account = useContext(AccountContext);
  if (account === SessionKind.Anonymous)
    throw new Error("A signed-in session is required.");
  return account;
}

type SessionProps = {
  shell: BrowserShell;
  children: ReactElement;
};

function LoginPage({
  signIn,
}: {
  signIn: (username: string, password: string) => Promise<void>;
}): ReactElement {
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  async function submit(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    if (busy) return;
    const form = event.currentTarget;
    const data = new FormData(form);
    const username = data.get("username");
    const password = data.get("password");
    if (typeof username !== "string" || typeof password !== "string")
      throw new Error("Missing credentials.");
    setBusy(true);
    setFailed(false);
    try {
      await signIn(username, password);
    } catch {
      form.reset();
      setFailed(true);
    } finally {
      setBusy(false);
    }
  }
  return (
    <Center mih="90dvh">
      <Container w="100%" size={420}>
        <Paper p="xl" radius="lg" withBorder>
          <form onSubmit={(event) => void submit(event)}>
            <Stack gap="md">
              <Text size="sm" fw={700} c="blue">
                Enclosure
              </Text>
              <Title order={1} size="h2">
                Sign in
              </Title>
              <Text size="sm" c="dimmed">
                Access your workspace and review pending requests.
              </Text>
              {failed && (
                <Alert role="alert" color="red">
                  Sign-in failed. Check your credentials or try again later.
                </Alert>
              )}
              <TextInput
                name="username"
                label="Username"
                autoComplete="username"
                required
              />
              <PasswordInput
                name="password"
                label="Password"
                autoComplete="current-password"
                required
              />
              <Button type="submit" loading={busy} fullWidth>
                Sign in
              </Button>
            </Stack>
          </form>
        </Paper>
      </Container>
    </Center>
  );
}

class SessionGateway {
  readonly contract = new BrowserContract();
  readonly publicClient = new SirenClient();
  readonly lifetime = new AbortController();
  constructor(readonly shell: BrowserShell) {}
  async load(
    refresh: () => void,
    signal: AbortSignal,
  ): Promise<BrowserSession> {
    const entity = await this.publicClient.get(this.shell.sessionTarget, {
      signal,
    });
    const { session } = this.contract.session.parse(entity.properties);
    const prefix = this.shell.csrfCookie + "=";
    const token = document.cookie
      .split("; ")
      .find((cookie) => cookie.startsWith(prefix));
    if (!token) throw new Error("The browser session requires cookies.");
    const headers = {
      [this.shell.csrfHeader]: decodeURIComponent(token.slice(prefix.length)),
    };
    if (session.kind === SessionKind.Anonymous) {
      const login = new SirenClient(
        { headers },
        {
          kind: ClientKind.SignIn,
          signal: this.lifetime.signal,
          refresh,
        },
      );
      return {
        kind: session.kind,
        signIn: async (username: string, password: string): Promise<void> => {
          await login.session(this.shell.loginTarget, { username, password });
          refresh();
        },
      };
    }
    const client = new SirenClient(
      { headers },
      {
        kind: ClientKind.Session,
        signal: this.lifetime.signal,
        user: session.user_id,
        refresh,
      },
    );

    const inbox = new URL(this.shell.inboxTarget, window.location.origin).href;
    const approvals = new URL(
      this.shell.approvalsTarget,
      window.location.origin,
    ).href;
    const account: Account = {
      id: session.user_id,
      username: session.username,
      client,
      summary: this.shell.summaryTarget,
      inbox,
      canApprove: session.can_approve,
      approvals,
      pageLimit: this.shell.pageLimit,
      itemIdLimit: this.shell.itemIdLimit,
      signOut: async (): Promise<void> => {
        await client.session(this.shell.logoutTarget, {});
        if (!client.active) return;
        window.history.replaceState({}, "", window.location.pathname);
        refresh();
      },
    };
    return { kind: session.kind, account };
  }

  async recheck(
    account: Account,
    signal: AbortSignal,
    refresh: () => void,
  ): Promise<Account> {
    const entity = await account.client.get(this.shell.sessionTarget, {
      signal,
    });
    const { session } = this.contract.session.parse(entity.properties);
    signal.throwIfAborted();
    if (
      session.kind === SessionKind.Anonymous ||
      session.user_id !== account.id
    ) {
      refresh();
      throw new Error("Session changed. Please review and try again.");
    }
    return {
      ...account,
      username: session.username,
      canApprove: session.can_approve,
    };
  }
}

export function SessionProvider({
  shell,
  children,
}: SessionProps): ReactElement {
  const queries = useQueryClient();
  const [gateway, setGateway] = useState(() => new SessionGateway(shell));
  function refresh(): void {
    if (gateway.lifetime.signal.aborted) return;
    gateway.lifetime.abort();
    queries.clear();
    notifications.clean();
    setGateway(new SessionGateway(shell));
  }
  const session = useQuery({
    queryKey: [QueryScope.Session, shell.sessionTarget],
    queryFn: async ({ signal, client, queryKey }): Promise<BrowserSession> => {
      const current = client.getQueryData<BrowserSession>(queryKey);
      if (!current || current.kind === SessionKind.Anonymous)
        return gateway.load(refresh, signal);
      const account = await gateway.recheck(current.account, signal, refresh);
      if (account.canApprove !== current.account.canApprove) {
        void client.resetQueries({
          queryKey: [QueryScope.Inbox, current.account.id],
        });
      }
      return { kind: current.kind, account };
    },
    retry: false,
    refetchOnWindowFocus: ({ state }) =>
      Boolean(state.data && state.data.kind === SessionKind.Authenticated),
  });
  if (session.isPending)
    return (
      <Center mih="90dvh">
        <Loader role="status" aria-label="Restoring session" />
      </Center>
    );
  if (session.isLoadingError)
    return (
      <Alert color="red" title="Unable to restore the session">
        <Button onClick={() => void session.refetch()}>Retry</Button>
      </Alert>
    );
  const state = session.data;
  if (state.kind === SessionKind.Anonymous)
    return <LoginPage signIn={state.signIn} />;
  return (
    <AccountContext.Provider key={state.account.id} value={state.account}>
      {children}
    </AccountContext.Provider>
  );
}
