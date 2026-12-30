import {
  Alert,
  Button,
  Group,
  Select,
  Skeleton,
  Stack,
  Text,
} from "@mantine/core";
import { type Action, type Link, type Target } from "@siren-js/client";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useWorkspaceCheck } from "./useWorkspaceCheck";
import { useMemo, useState } from "react";
import type { SirenEntityProps } from "../../siren/SirenEntity";
import { projectPresentation } from "../ProjectPresentation";
import { readOutline, type Outline } from "./contracts";
import { indexOutline } from "./indexing";
import { evidenceIndex, Outcome } from "./outcomes";
import { OutcomeFilter } from "./OutcomeFilter";
import { AcceptedSources } from "./AcceptedView";
import { FileExplorer } from "./FileExplorer";

type Load = SirenEntityProps["onLoad"];
type Workspace = { root: string; active: boolean; target: Target };

function workspaceLabel(workspace: Workspace) {
  return workspace.active ? `${workspace.root} · Active` : workspace.root;
}
const message = (error: unknown) =>
  error instanceof Error ? error.message : "The request failed.";

async function workspaces(load: Load, link?: Link) {
  const options: Workspace[] = [];
  let pageLink = link;
  while (pageLink) {
    const page = await load(pageLink);
    for (const item of page.entities) {
      const location = projectPresentation.itemTarget(item);
      if (location.kind === "present") {
        const { root, active } = projectPresentation.itemProperties(
          item,
        ) as Pick<Workspace, "root" | "active">;
        options.push({ root, active, target: location.target });
      }
    }
    pageLink = page.links.find((next) => next.rel.includes("next"));
  }
  return options;
}

function WorkspaceView({
  reloadOutline,
  reloadChoices,
  outline,
  options,
  workspace,
  setSelected,
  workspaceCheck,
}: {
  reloadOutline: () => void;
  reloadChoices: () => void;
  outline: Outline;
  options: Workspace[];
  workspace?: Workspace;
  setSelected: (root: string) => void;
  workspaceCheck: ReturnType<typeof useWorkspaceCheck>;
}) {
  const { check, completed, freshness, ready, restoreError } = workspaceCheck;
  const stale =
    !!completed && completed.manifest_digest !== outline.manifest_digest;
  const result = !stale && completed;
  const [picked, setPicked] = useState("");
  const [selectedFilter, setFilter] = useState(Outcome.All);
  const filter = result ? selectedFilter : Outcome.All;
  const index = useMemo(
    () => (result ? indexOutline(outline, result) : indexOutline(outline)),
    [outline, result],
  );
  const evidence = useMemo(() => evidenceIndex(index.files), [index]);
  const unverified = result
    ? result.notices.filter((note) => note.kind === "unverified").length
    : 0;
  const summary =
    result &&
    [
      [result.notices.length - unverified, "failed"],
      [unverified, "unverified"],
      [result.omissions.length, "omitted"],
    ]
      .filter(([count]) => count)
      .map(([count, status]) => `${count} ${status}`)
      .join(" · ");
  return (
    <Stack gap="md">
      <Group gap="xs">
        {!!options?.length && (
          <Group gap="xs" wrap="nowrap" maw="100%">
            {options.length > 1 && (
              <Select
                aria-label="Workspace"
                size="xs"
                miw={0}
                w="20rem"
                data={options.map((item) => ({
                  value: item.root,
                  label: workspaceLabel(item),
                }))}
                value={workspace?.root ?? ""}
                placeholder="Select workspace"
                onChange={(value) => {
                  setFilter(Outcome.All);
                  if (typeof value !== "string") return;
                  setSelected(value);
                  setPicked("");
                }}
                allowDeselect={false}
              />
            )}
            {options.length === 1 && workspace && (
              <Text size="xs" truncate="start" title={workspace.root}>
                {workspaceLabel(workspace)}
              </Text>
            )}
            <Button
              variant="default"
              size="xs"
              flex="0 0 auto"
              disabled={!ready}
              loading={check.isFetching}
              onClick={async () => {
                const response = await check.refetch({ cancelRefetch: false });
                if (response.isSuccess) reloadChoices();
                if (
                  response.isSuccess &&
                  response.data.manifest_digest !== outline.manifest_digest
                )
                  reloadOutline();
              }}
            >
              {completed ? "Check again" : "Check workspace"}
            </Button>
            {result && (
              <OutcomeFilter
                value={filter}
                counts={evidence.counts}
                onChange={setFilter}
              />
            )}
          </Group>
        )}
        {completed && (
          <Text
            component="time"
            dateTime={completed.checked_at}
            size="xs"
            c="dimmed"
            title={new Date(completed.checked_at).toLocaleString()}
          >
            Last checked{" "}
            {new Date(completed.checked_at).toLocaleString([], {
              dateStyle: "short",
              timeStyle: "short",
            })}
          </Text>
        )}
        {result && (
          <Text role="status" size="sm" c="dimmed">
            {summary || "No findings"}
          </Text>
        )}
        {options?.length === 0 && (
          <Text size="sm" c="dimmed">
            No workspace check available
          </Text>
        )}
      </Group>
      {freshness.isFetching && (
        <Text role="status" size="xs" c="dimmed">
          Checking saved result…
        </Text>
      )}
      {freshness.isError && !stale && (
        <Alert variant="default" title="Saved check could not be confirmed">
          {message(freshness.error)} Check again to update the result.
        </Alert>
      )}
      {stale && (
        <Alert variant="default" title="Previous check is stale">
          The accepted design has changed. Check again to compare this design.
        </Alert>
      )}
      {restoreError && !completed && (
        <Alert color="red" title="Saved check unavailable">
          {message(restoreError)}
        </Alert>
      )}
      {check.isError && (
        <Alert color="red" title="Check unavailable">
          {message(check.error)}
        </Alert>
      )}
      <FileExplorer
        key={JSON.stringify(result ? [filter, result.revision] : [filter])}
        picked={picked}
        setPicked={setPicked}
        index={index}
        evidence={evidence}
        filter={filter}
        checked={!!result}
      />
    </Stack>
  );
}

export function ProjectConformance({
  outlineLink,
  diagramAction,
  coverageAction,
  workspaceLink,
  onLoad,
}: {
  outlineLink: Action;
  diagramAction?: Action;
  coverageAction?: Action;
  workspaceLink?: Link;
  onLoad: Load;
}) {
  const outline = useQuery({
    queryKey: ["conformance-outline", outlineLink.href.toString()],
    queryFn: async () =>
      readOutline((await onLoad(outlineLink.href)).properties),
    retry: false,
    refetchOnWindowFocus: false,
  });
  const client = useQueryClient();
  const choicesKey = [
    "project-workspaces",
    outlineLink.href.toString(),
    ...(workspaceLink ? [workspaceLink.href.toString()] : []),
  ];
  const bindings = useQuery({
    queryKey: choicesKey,
    queryFn: () => workspaces(onLoad, workspaceLink),
    retry: false,
  });
  const [selected, setSelected] = useState("");
  const options = bindings.data ?? [];
  const workspace =
    options.length === 1
      ? options[0]
      : (options.find((item) => item.root === selected) ??
        options.find((item) => item.active));
  const workspaceCheck = useWorkspaceCheck(
    outlineLink.href.toString(),
    onLoad,
    workspace?.target,
    outline.data?.manifest_digest,
  );
  if (outline.isPending)
    return <Skeleton role="status" aria-label="Loading conformance" h={32} />;
  if (outline.isError)
    return (
      <Alert color="red" title="Conformance unavailable">
        {message(outline.error)}{" "}
        <Button
          size="compact-xs"
          variant="subtle"
          onClick={() => void outline.refetch()}
        >
          Retry
        </Button>
      </Alert>
    );
  if (!outline.data.manifest_digest || !outline.data.publication_id)
    return (
      <Text c="dimmed" size="sm">
        No accepted architecture contract.
      </Text>
    );
  return (
    <Stack gap="sm">
      {outline.isFetching && (
        <Text role="status" size="xs">
          Refreshing accepted design…
        </Text>
      )}
      {bindings.isError && (
        <Alert title="Workspaces unavailable">{message(bindings.error)}</Alert>
      )}
      <AcceptedSources.Provider
        value={{
          publication: outline.data.publication_id,
          ...(diagramAction ? { diagram: diagramAction } : {}),
          ...(coverageAction ? { coverage: coverageAction } : {}),
        }}
      >
        <WorkspaceView
          key={outlineLink.href.toString()}
          {...(workspace ? { workspace } : {})}
          setSelected={setSelected}
          workspaceCheck={workspaceCheck}
          reloadOutline={() => void outline.refetch()}
          reloadChoices={() =>
            void client.invalidateQueries({ queryKey: choicesKey })
          }
          outline={outline.data}
          options={options}
        />
      </AcceptedSources.Provider>
    </Stack>
  );
}
