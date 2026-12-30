import { RecordFailure } from "./RecordContract";
import { Alert, Button, Code, Group, List, Stack, Text } from "@mantine/core";
import type { Action, Entity, Target } from "@siren-js/client";
import { Component, type ReactNode } from "react";
import { SirenResponseError } from "../../client/SirenError";
import {
  useSirenActionExecution,
  type SirenActionExecutor,
} from "../siren/SirenActionExecution";
import type { SirenEntityProps } from "../siren/SirenEntity";
import { RelativeTime } from "../time/RelativeTime";
import { Section } from "../resource/ResourcePrimitives";
import {
  recordContract as contract,
  type Available,
  type ResourceInput,
} from "./RecordContract";
import { RecordLoader } from "./RecordLoader";
import { RecordSource } from "./RecordSource";
import { RecordLink } from "./RecordPrimitives";
import { RecordReview, ReviewChanges } from "./RecordReview";

type Snapshot = {
  page: Entity;
  title: string;
  category: string;
  tags: string[];
  content: string;
  resources: ResourceInput[];
};
type Pending = { review: RecordReview; action: Action };
type HistoryProps = SirenEntityProps & { revision: number };
type HistoryState = {
  page: Available<Entity>;
  snapshot: Available<Snapshot>;
  pending: Available<Pending>;
  busy: boolean;
  error: string;
  approval: Available<string>;
};
class RecordHistoryView extends Component<
  HistoryProps & { execute: SirenActionExecutor },
  HistoryState
> {
  state: HistoryState = {
    page: { kind: "unavailable" },
    snapshot: { kind: "unavailable" },
    pending: { kind: "unavailable" },
    busy: false,
    error: "",
    approval: { kind: "unavailable" },
  };
  private async run(task: () => Promise<void>): Promise<void> {
    if (this.state.busy) return;
    this.setState({ busy: true, error: "", approval: { kind: "unavailable" } });
    try {
      await task();
    } catch (reason) {
      if (reason instanceof SirenResponseError && reason.entity) {
        const data = contract.object(reason.entity.properties);
        if (
          data.reason_code === RecordFailure.ApprovalRequired &&
          typeof data.approval_request_id === "string"
        ) {
          this.setState({
            approval: { kind: "available", value: data.approval_request_id },
          });
          return;
        }
      }
      this.setState({ error: contract.message(reason) });
    } finally {
      this.setState({ busy: false });
    }
  }
  private async list(target: Target): Promise<void> {
    const page = await this.props.onLoad(target);
    this.setState({
      page: { kind: "available", value: page },
      snapshot: { kind: "unavailable" },
      pending: { kind: "unavailable" },
    });
  }
  private async inspect(target: Target): Promise<void> {
    const page = await this.props.onLoad(target);
    const data = contract.object(page.properties);
    const record = contract.object(this.props.entity.properties);
    const source = await new RecordLoader(this.props.onLoad).text(
      target,
      contract.string(data.revision),
      { record_id: contract.string(record.id) },
      page,
    );
    const document = new RecordSource(source);
    const saved = contract.object(JSON.parse(source));
    const detail = contract.object(saved.detail);
    const resources = contract.array(saved.resources).map((item) => {
      const file = contract.object(item);
      return {
        path: contract.string(file.path),
        language: contract.string(file.language),
        content: contract.string(file.content),
      };
    });
    this.setState({
      snapshot: {
        kind: "available",
        value: {
          page,
          title: contract.string(detail.title),
          category: contract.category(detail.category).title,
          tags: contract
            .array(detail.tags)
            .map((item) => contract.tag(item).name),
          content: new RecordSource(
            document.text(["detail", "content"]),
          ).formatted(),
          resources,
        },
      },
      pending: { kind: "unavailable" },
    });
  }
  private async preview(
    entity: Entity,
    operation: "restore" | "delete",
  ): Promise<void> {
    const preview = contract.required(
      contract.action(entity, "preview_record_" + operation),
      "Review unavailable.",
    );
    const action = contract.required(
      contract.action(entity, operation + "_record"),
      "This action is unavailable.",
    );
    const values = { expected_revision: this.props.revision };
    const result = await this.props.execute(
      contract.writeAction(preview, values),
      values,
    );
    if (result.kind !== "entity")
      throw new Error("The server did not return a preview.");
    this.setState({
      pending: {
        kind: "available",
        value: { action, review: new RecordReview(result.entity) },
      },
    });
  }
  private async confirm({ review, action }: Pending): Promise<void> {
    const values = {
      expected_revision: this.props.revision,
      receipt: review.receipt,
    };
    await this.props.execute(contract.writeAction(action, values), values);
    if (action.method === "DELETE") {
      this.props.onFollow(
        contract.required(
          contract.collection(this.props.root, "records"),
          "Records unavailable.",
        ),
      );
    } else this.props.onRefresh();
  }
  private versions(page: Entity): ReactNode {
    const next = contract.next(page);
    return (
      <Stack>
        <List
          listStyleType="none"
          spacing="xs"
          styles={{
            itemWrapper: { width: "100%" },
            itemLabel: { width: "100%" },
          }}
        >
          {page.entities.map((item) => {
            const data = contract.object(contract.properties(item));
            return (
              <List.Item key={contract.number(data.revision)}>
                <RecordLink
                  target={contract.target(item)}
                  label={contract.string(data.title)}
                  description={
                    <RelativeTime
                      prefix="Saved "
                      timestamp={contract.string(data.saved_at)}
                    />
                  }
                  onFollow={(target) =>
                    void this.run(() => this.inspect(target))
                  }
                />
              </List.Item>
            );
          })}
        </List>
        {next.kind === "available" && (
          <Button
            variant="light"
            onClick={() => void this.run(() => this.list(next.value))}
          >
            Older saves
          </Button>
        )}
      </Stack>
    );
  }
  private version(saved: Snapshot): ReactNode {
    return (
      <Stack>
        <Text fw={600}>{saved.title}</Text>
        <Text size="sm" c="dimmed">
          {[saved.category, ...saved.tags].join(" · ")}
        </Text>
        <Code block>{saved.content}</Code>
        {saved.resources.map((file) => (
          <Stack key={file.path} gap="xs">
            <Text size="sm">
              {file.path} · {file.language}
            </Text>
            <Code block>{file.content}</Code>
          </Stack>
        ))}
        <Group>
          <Button
            variant="default"
            onClick={() => this.setState({ snapshot: { kind: "unavailable" } })}
          >
            Back to history
          </Button>
          <Button
            onClick={() =>
              void this.run(() => this.preview(saved.page, "restore"))
            }
          >
            Review restore
          </Button>
        </Group>
      </Stack>
    );
  }
  render(): ReactNode {
    const history = this.props.entity.links.find(
      (link) =>
        link.rel.includes("collection") &&
        new URL(contract.href(link), window.location.origin).pathname.endsWith(
          "/versions",
        ),
    );
    const { pending, page, snapshot, error, busy, approval } = this.state;
    const removal = contract.action(this.props.entity, "preview_record_delete");
    return (
      <Stack>
        {pending.kind === "available" ? (
          <Section title="Review changes">
            <ReviewChanges review={pending.value.review} />
            <Group>
              <Button
                variant="default"
                disabled={busy}
                onClick={() =>
                  this.setState({
                    pending: { kind: "unavailable" },
                    error: "",
                    approval: { kind: "unavailable" },
                  })
                }
              >
                Cancel
              </Button>
              {pending.value.action.method === "DELETE" ? (
                <Button
                  color="red"
                  loading={busy}
                  onClick={() =>
                    void this.run(() => this.confirm(pending.value))
                  }
                >
                  Permanently delete record and history
                </Button>
              ) : (
                <Button
                  loading={busy}
                  onClick={() =>
                    void this.run(() => this.confirm(pending.value))
                  }
                >
                  Restore as a new save
                </Button>
              )}
            </Group>
          </Section>
        ) : (
          <>
            <Group>
              {history && (
                <Button
                  variant="default"
                  onClick={() => void this.run(() => this.list(history))}
                >
                  {page.kind === "available"
                    ? "Latest saves"
                    : "Version history"}
                </Button>
              )}
              {removal.kind === "available" && (
                <Button
                  variant="subtle"
                  color="red"
                  onClick={() =>
                    void this.run(() =>
                      this.preview(this.props.entity, "delete"),
                    )
                  }
                >
                  Review deletion
                </Button>
              )}
            </Group>
            {snapshot.kind === "available"
              ? this.version(snapshot.value)
              : page.kind === "available" && this.versions(page.value)}
          </>
        )}
        {busy && <Text role="status">Loading…</Text>}
        {error && (
          <Alert color="red" role="alert">
            {error}
          </Alert>
        )}
        {approval.kind === "available" && (
          <Alert title="One-time approval required">
            An authorized reviewer must{" "}
            <a
              href={
                "#/siren/security/approval-requests/" +
                encodeURIComponent(approval.value)
              }
              target="_blank"
              rel="noopener"
            >
              approve this deletion
            </a>{" "}
            before you retry.
          </Alert>
        )}
      </Stack>
    );
  }
}

export function RecordHistory(props: HistoryProps): ReactNode {
  const execution = useSirenActionExecution();
  return execution.kind === "available" ? (
    <RecordHistoryView {...props} execute={execution.execute} />
  ) : (
    <></>
  );
}
