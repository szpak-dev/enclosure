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
import { useEffect, useMemo, useState } from "react";
import type { SirenEntityProps } from "../../siren/SirenEntity";
import { projectPresentation } from "../ProjectPresentation";
import type { Outline } from "./contracts";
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
type Loaded<T> =
  | { kind: "ready"; value: T }
  | { kind: "loading" }
  | { kind: "error"; message: string };
const message = (error: unknown) =>
  error instanceof Error ? error.message : "The request failed.";

async function workspaces(link: Link | undefined, load: Load) {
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
  options: Workspace[] | undefined;
  workspace: Workspace | undefined;
  setSelected: (root: string | null) => void;
  workspaceCheck: ReturnType<typeof useWorkspaceCheck>;
}) {
  const { check, completed, freshness, ready, restoreError } = workspaceCheck;
  const stale =
    !!completed && completed.manifest_digest !== outline.manifest_digest;
  const result = stale ? undefined : completed;
  const [picked, setPicked] = useState<string>();
  const [selectedFilter, setFilter] = useState(Outcome.All);
  const filter = result ? selectedFilter : Outcome.All;
  const index = useMemo(() => indexOutline(outline, result), [outline, result]);
  const evidence = useMemo(() => evidenceIndex(index.files), [index]);
  const unverified =
    result?.notices.filter((note) => note.kind === "unverified").length ?? 0;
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
                value={workspace?.root ?? null}
                placeholder="Select workspace"
                onChange={(value) => {
                  setFilter(Outcome.All);
                  setSelected(value);
                  setPicked(undefined);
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
            {new Date(completed.checked_at).toLocaleString(undefined, {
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
        key={JSON.stringify([filter, result?.revision])}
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
  diagramAction?: Action | undefined;
  coverageAction?: Action | undefined;
  workspaceLink: Link | undefined;
  onLoad: Load;
}) {
  const [outline, setOutline] = useState<Loaded<Outline>>({ kind: "loading" });
  const client = useQueryClient();
  const choicesKey = [
    "project-workspaces",
    outlineLink.href.toString(),
    workspaceLink?.href.toString(),
  ];
  const bindings = useQuery({
    queryKey: choicesKey,
    queryFn: () => workspaces(workspaceLink, onLoad),
    retry: false,
  });
  const [selected, setSelected] = useState<string | null>(null);
  const options = bindings.data;
  const workspace =
    options?.find((item) => item.root === selected) ??
    options?.find((item) => item.active) ??
    (options?.length === 1 ? options[0] : undefined);
  const workspaceCheck = useWorkspaceCheck(
    outlineLink.href.toString(),
    workspace?.target,
    outline.kind === "ready" ? outline.value.manifest_digest : null,
    onLoad,
  );
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    let current = true;
    setOutline({ kind: "loading" });
    void onLoad(outlineLink.href)
      .then((response) => {
        if (current)
          setOutline({ kind: "ready", value: response.properties as Outline });
      })
      .catch((error) => {
        if (current) setOutline({ kind: "error", message: message(error) });
      });
    return () => {
      current = false;
    };
  }, [outlineLink, onLoad, retry]);
  if (outline.kind === "loading")
    return <Skeleton role="status" aria-label="Loading conformance" h={32} />;
  if (outline.kind === "error")
    return (
      <Alert color="red" title="Conformance unavailable">
        {outline.message}{" "}
        <Button
          size="compact-xs"
          variant="subtle"
          onClick={() => setRetry(retry + 1)}
        >
          Retry
        </Button>
      </Alert>
    );
  if (!outline.value.manifest_digest)
    return (
      <Text c="dimmed" size="sm">
        No accepted architecture contract.
      </Text>
    );
  return (
    <Stack gap="sm">
      {bindings.isError && (
        <Alert title="Workspaces unavailable">{message(bindings.error)}</Alert>
      )}
      <AcceptedSources.Provider
        value={{
          publication: outline.value.publication_id,
          diagram: diagramAction,
          coverage: coverageAction,
        }}
      >
        <WorkspaceView
          key={outlineLink.href.toString()}
          workspace={workspace}
          setSelected={setSelected}
          workspaceCheck={workspaceCheck}
          reloadOutline={() => setRetry((value) => value + 1)}
          reloadChoices={() =>
            void client.invalidateQueries({ queryKey: choicesKey })
          }
          outline={outline.value}
          options={options}
        />
      </AcceptedSources.Provider>
    </Stack>
  );
}
