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
  readonly browser: string;
  readonly sources: { label: string; href: string }[];
  readonly receipt: string;
  readonly shared: boolean;
  readonly incompleteHistory: boolean;
  readonly differences: string[];
  readonly projects: {
    title: string;
    href: string;
    workspaces: string[];
    effects: string[];
  }[];
  readonly references: string;
  readonly published: { title: string; href: string }[];

  constructor(entity: Entity) {
    const data = contract.object(entity.properties);
    this.browser = contract.string(data.browser);
    this.receipt = contract.string(data.receipt);
    if (typeof data.requires_approval !== "boolean")
      throw new Error("Missing review decision.");
    this.shared = data.requires_approval;
    const change = contract.object(data.change);
    const impact = contract.object(data.impact);
    this.incompleteHistory = impact.incomplete_history === true;
    this.sources = contract.array(change.sources).map((row) => {
      const source = contract.object(row);
      return {
        label: contract.string(source.label),
        href: contract.string(source.href),
      };
    });
    this.differences = contract
      .array(change.differences)
      .map((line) => contract.string(line))
      .filter((line) => !this.sources.some((source) => source.label === line));
    this.projects = contract.array(impact.projects).map((row) => {
      const project = contract.object(row);
      return {
        title: contract.string(project.title),
        href: contract.string(project.href),
        workspaces: contract
          .array(project.workspaces)
          .map((root) => contract.string(root)),
        effects: contract
          .array(project.effects)
          .map((effect) => contract.string(effect)),
      };
    });
    const previous = contract.array(change.previous_references);
    const proposed = contract.array(change.references);
    this.references =
      previous.length || proposed.length
        ? JSON.stringify({ current: previous, proposed })
        : "";
    const roles = new Map<string, string[]>();
    const current = new Map<string, string>();
    for (const entry of contract.array(impact.bindings)) {
      const binding = contract.object(entry);
      current.set(
        contract.string(binding.project_id),
        contract.string(contract.object(binding.contract).id),
      );
    }
    for (const entry of contract.array(change.proposed_bindings)) {
      const binding = contract.object(entry);
      const before = current.get(contract.string(binding.project_id));
      const after = contract.string(contract.object(binding.contract).id);
      if (before) roles.set(before, ["Current"]);
      roles.set(after, [...(roles.get(after) ?? []), "Proposed"]);
    }
    const revisions = new Map<string, number[]>();
    for (const row of contract.array(impact.revisions)) {
      const revision = contract.object(row);
      const id = contract.string(revision.contract_id);
      const versions = revisions.get(id) ?? [];
      versions.push(contract.number(revision.version));
      revisions.set(id, versions);
    }
    this.published = Object.entries(contract.object(impact.contracts)).map(
      ([id, row]) => {
        const item = contract.object(row);
        const versions = revisions.get(id) ?? [];
        const role = roles.get(id);
        const label = contract.string(item.label);
        const title = role ? role.join(" and ") + " · " + label : label;
        return {
          title: versions.length ? title + " · " + versions.join(", ") : title,
          href: contract.string(item.href),
        };
      },
    );
  }

  downloadReferences(): void {
    const link = document.createElement("a");
    const file = new Blob([this.references], { type: "application/json" });
    const url = URL.createObjectURL(file);
    link.href = url;
    link.download = "contract-references.json";
    try {
      link.click();
    } finally {
      window.setTimeout(() => URL.revokeObjectURL(url), 0);
    }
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
              <Anchor target="_blank" rel="noopener" href={review.browser}>
                Open review in a new tab
              </Anchor>
            </>
          )}
        </Alert>
      )}
      {review.sources.length > 0 && (
        <Stack gap="xs">
          <Text fw={600}>Guidance sources</Text>
          {review.sources.map(({ label, href }) => (
            <Anchor key={href} href={href} target="_blank" rel="noopener">
              {label}
            </Anchor>
          ))}
        </Stack>
      )}
      {review.incompleteHistory && (
        <Alert color="yellow" title="Incomplete routing history">
          Other projects may have used this guidance before routing history was
          recorded.
        </Alert>
      )}
      <Text fw={600}>Affected projects</Text>
      {review.projects.length ? (
        <List spacing="xs">
          {review.projects.map(({ title, href, workspaces, effects }) => (
            <List.Item key={href}>
              <Anchor size="sm" href={href} target="_blank" rel="noopener">
                {title}
              </Anchor>
              {workspaces.map((root) => (
                <Text
                  key={root}
                  size="xs"
                  c="dimmed"
                  style={{ overflowWrap: "anywhere" }}
                >
                  {root}
                </Text>
              ))}
              {effects.map((effect, i) => (
                <Text key={i} size="xs" c="dimmed">
                  {effect}
                </Text>
              ))}
            </List.Item>
          ))}
        </List>
      ) : (
        <Text size="sm">No known projects.</Text>
      )}
      {review.published.length > 0 && (
        <Stack gap="xs">
          <Text fw={600}>Operating contracts and revisions</Text>
          {review.published.map(({ title, href }) => (
            <Anchor
              key={href}
              href={href}
              target="_blank"
              rel="noopener"
              size="sm"
            >
              {title}
            </Anchor>
          ))}
          <Text size="sm" c="dimmed">
            Changing a referenced record can make existing guidance stale.
            Published revisions stay unchanged.
          </Text>
        </Stack>
      )}
      <Text fw={600}>Proposed changes</Text>
      {review.references && (
        <Button
          variant="default"
          size="xs"
          onClick={() => review.downloadReferences()}
        >
          Download current and proposed references
        </Button>
      )}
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
