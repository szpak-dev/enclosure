import { Alert, Anchor, Button, Code, List, Stack, Text } from "@mantine/core";
import type { Entity } from "@siren-js/client";
import { Component, type ReactNode } from "react";
import type { SirenEntityProps } from "../siren/SirenEntity";
import {
  useSirenActionExecution,
  type SirenActionExecutor,
} from "../siren/SirenActionExecution";
import { ResourcePage } from "../resource/ResourcePrimitives";
import { recordContract as contract } from "./RecordContract";
import { RecordBoundary } from "./RecordPrimitives";

export class RecordReview {
  readonly receipt: string;
  readonly shared: boolean;
  readonly differences: string[];
  readonly projects: { title: string; effects: string[] }[];
  readonly published: string[];

  constructor(entity: Entity) {
    const data = contract.object(entity.properties);
    this.receipt = contract.string(data.receipt);
    if (typeof data.requires_approval !== "boolean")
      throw new Error("Missing review decision.");
    this.shared = data.requires_approval;
    const change = contract.object(data.change);
    const impact = contract.object(data.impact);
    const operation = contract.string(change.operation);
    this.differences = contract.array(change.differences).map((line, index) => {
      const text = contract.string(line);
      if (operation !== "publish" || index === 0) return text;
      const reference: unknown = JSON.parse(text);
      return contract.string(contract.object(reference).title);
    });
    const bindings = contract
      .array(impact.bindings)
      .map((row) => contract.object(row));
    const scopes = contract
      .array(impact.scopes)
      .map((row) => contract.object(row));
    const relationships = contract
      .array(impact.relationships)
      .map((row) => contract.object(row));
    const titles = new Map<string, string>();
    this.projects = contract.array(impact.projects).map((row) => {
      const project = contract.object(row);
      const id = contract.string(project.id);
      const effects: string[] = [];
      for (const binding of bindings.filter((item) => item.project_id === id)) {
        const policy = contract.object(binding.contract);
        const title = contract.string(policy.title);
        const contractId = contract.string(policy.id);
        titles.set(contractId, title);
        const revision = contract.object(binding.effective_revision);
        const follows = binding.update_policy === "follow-latest";
        const updates =
          operation === "publish" && contractId === change.target && follows;
        effects.push(
          title +
            " · " +
            (follows ? "Follows latest" : "Pinned") +
            " · Revision " +
            contract.number(revision.version) +
            (updates ? " → new revision" : ""),
        );
      }
      if (operation === "pinned" || operation === "follow-latest") {
        if (id === change.target) effects.push("Binding will change");
      }
      for (const scope of scopes.filter((item) => item.project_id === id))
        effects.push("Guidance position " + contract.number(scope.position));
      for (const relation of relationships.filter(
        (item) => item.project_id === id,
      ))
        effects.push("Relationship · " + contract.string(relation.kind));
      return { title: contract.string(project.title), effects };
    });
    const revisions = new Map<string, number[]>();
    for (const row of contract.array(impact.revisions)) {
      const revision = contract.object(row);
      const id = contract.string(revision.contract_id);
      const versions = revisions.get(id) ?? [];
      versions.push(contract.number(revision.version));
      revisions.set(id, versions);
    }
    this.published = Array.from(
      revisions,
      ([id, versions]) =>
        (titles.get(id) ?? "Unbound contract") + " · " + versions.join(", "),
    );
  }
}

export function ReviewChanges({
  review,
  decision = false,
}: {
  review: RecordReview;
  decision?: boolean;
}): ReactNode {
  return (
    <Stack>
      {review.shared && (
        <Alert title="Human approval required">
          A signed-in reviewer must confirm this change and its affected
          projects.
          {!decision && (
            <>
              {" "}
              <Anchor
                target="_blank"
                rel="noopener"
                href={
                  "#/siren/security/approval-requests/guidance-reviews/" +
                  encodeURIComponent(review.receipt)
                }
              >
                Open review in a new tab
              </Anchor>
            </>
          )}
        </Alert>
      )}
      <Text fw={600}>Affected projects</Text>
      {review.projects.length ? (
        <List spacing="xs">
          {review.projects.map(({ title, effects }, index) => (
            <List.Item key={index}>
              <Text size="sm">{title}</Text>
              {effects.map((effect, i) => (
                <Text key={i} size="xs" c="dimmed">
                  {effect}
                </Text>
              ))}
            </List.Item>
          ))}
        </List>
      ) : (
        <Text size="sm">No projects use this record.</Text>
      )}
      {review.published.length > 0 && (
        <Stack gap="xs">
          <Text fw={600}>Published revisions</Text>
          {review.published.map((title, i) => (
            <Text key={i} size="sm">
              {title}
            </Text>
          ))}
          <Text size="sm" c="dimmed">
            Changing a referenced record can make existing guidance stale.
            Published revisions stay unchanged.
          </Text>
        </Stack>
      )}
      <Text fw={600}>Proposed changes</Text>
      <Code block>{review.differences.join("\n") || "No content changes"}</Code>
    </Stack>
  );
}

class ReviewDecision extends Component<
  { entity: Entity; execute: SirenActionExecutor },
  { pending: boolean; error: string; approved: boolean }
> {
  state = { pending: false, error: "", approved: false };
  private async approve(): Promise<void> {
    this.setState({ pending: true, error: "" });
    try {
      const action = contract.required(
        contract.action(this.props.entity, "approve_guidance_review"),
        "Sign in as a permitted reviewer to approve.",
      );
      const values = {
        scope_digest: contract.string(
          contract.object(this.props.entity.properties).scope_digest,
        ),
      };
      await this.props.execute(contract.writeAction(action, values), values);
      this.setState({ approved: true });
    } catch (reason) {
      this.setState({ error: contract.message(reason) });
    } finally {
      this.setState({ pending: false });
    }
  }
  render(): ReactNode {
    const review = new RecordReview(this.props.entity);
    return (
      <ResourcePage title="Review guidance">
        <ReviewChanges review={review} decision />
        {this.state.error && <Alert color="red">{this.state.error}</Alert>}
        {this.state.approved ? (
          <Alert color="teal">
            Approved for a single save. Return to the draft to finish.
          </Alert>
        ) : (
          review.shared && (
            <Button
              loading={this.state.pending}
              onClick={() => void this.approve()}
            >
              Approve these changes for the listed projects
            </Button>
          )
        )}
      </ResourcePage>
    );
  }
}

export function GuidanceReviewPage(props: SirenEntityProps): ReactNode {
  const execution = useSirenActionExecution();
  return (
    <RecordBoundary entity={props.entity} onRefresh={props.onRefresh}>
      {execution.kind === "available" ? (
        <ReviewDecision
          key={contract.string(
            contract.object(props.entity.properties).receipt,
          )}
          entity={props.entity}
          execute={execution.execute}
        />
      ) : (
        <ReviewChanges review={new RecordReview(props.entity)} />
      )}
    </RecordBoundary>
  );
}
