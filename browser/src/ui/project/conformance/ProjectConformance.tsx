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
import { useMutation } from "@tanstack/react-query";
import { useEffect, useMemo, useState } from "react";
import type { SirenEntityProps } from "../../siren/SirenEntity";
import { projectPresentation } from "../ProjectPresentation";
import type { CheckResult, Outline } from "./contracts";
import { indexOutline } from "./indexing";
import { evidenceIndex, Outcome } from "./outcomes";
import { OutcomeFilter } from "./OutcomeFilter";
import { AcceptedSources } from "./AcceptedView";
import { FileExplorer } from "./FileExplorer";

type Load = SirenEntityProps["onLoad"];
type Workspace = { label: string; target: Target };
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
      if (location.kind === "present")
        options.push({
          label: projectPresentation.text(
            projectPresentation.itemProperties(item),
            "root",
          ),
          target: location.target,
        });
    }
    pageLink = page.links.find((next) => next.rel.includes("next"));
  }
  return options;
}

function WorkspaceView({
  outline,
  choices,
  onLoad,
}: {
  outline: Outline;
  choices: Loaded<Workspace[]>;
  onLoad: Load;
}) {
  const [selected, setSelected] = useState<string | null>(null);
  const options = choices.kind === "ready" ? choices.value : [];
  const workspace =
    options.find((item) => item.label === selected) ?? options[0];
  const check = useMutation({
    mutationFn: async (target: Target) => {
      const binding = await onLoad(target);
      const action = binding.actions.find(
        (action) => action.name === "check_workspace_conformance",
      );
      if (!action)
        throw new Error(
          "This workspace does not advertise a conformance check.",
        );
      const response = await onLoad(action.href);
      const value = response.properties as CheckResult;
      if (value.manifest_digest !== outline.manifest_digest)
        throw new Error(
          "The accepted design changed during this check. Reload the conformance view.",
        );
      return value;
    },
  });
  const [picked, setPicked] = useState<string>();
  const result = check.data;
  const [selectedFilter, setFilter] = useState(Outcome.All);
  const filter = result ? selectedFilter : Outcome.All;
  const index = useMemo(() => indexOutline(outline, result), [outline, result]);
  const evidence = useMemo(
    () => evidenceIndex(index.files, index.outside),
    [index],
  );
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
        {workspace && (
          <Group gap="xs" wrap="nowrap" maw="100%">
            {options.length > 1 && (
              <Select
                aria-label="Workspace"
                size="xs"
                miw={0}
                w="20rem"
                data={options.map((item) => item.label)}
                value={workspace.label}
                onChange={(value) => {
                  check.reset();
                  setFilter(Outcome.All);
                  setSelected(value);
                }}
                allowDeselect={false}
              />
            )}
            <Button
              variant="default"
              size="xs"
              flex="0 0 auto"
              loading={check.isPending}
              onClick={() => check.mutate(workspace.target)}
            >
              {result ? "Check again" : "Check workspace"}
            </Button>
            <OutcomeFilter
              value={filter}
              counts={evidence.counts}
              disabled={!result}
              onChange={setFilter}
            />
          </Group>
        )}
        {result && (
          <Text role="status" size="sm" c="dimmed">
            {summary || "No findings"}
          </Text>
        )}
        {choices.kind === "ready" && !workspace && (
          <Text size="sm" c="dimmed">
            No workspace check available
          </Text>
        )}
      </Group>
      {check.isError && (
        <Alert color="red" title="Check unavailable">
          {message(check.error)}
        </Alert>
      )}
      <FileExplorer
        key={filter}
        picked={picked}
        setPicked={setPicked}
        index={index}
        markers={evidence.markers}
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
  const [choices, setChoices] = useState<Loaded<Workspace[]>>({
    kind: "loading",
  });
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    let current = true;
    setOutline({ kind: "loading" });
    setChoices({ kind: "loading" });
    void onLoad(outlineLink.href)
      .then((response) => {
        if (current)
          setOutline({ kind: "ready", value: response.properties as Outline });
      })
      .catch((error) => {
        if (current) setOutline({ kind: "error", message: message(error) });
      });
    void workspaces(workspaceLink, onLoad)
      .then((value) => {
        if (current) setChoices({ kind: "ready", value });
      })
      .catch((error) => {
        if (current) setChoices({ kind: "error", message: message(error) });
      });
    return () => {
      current = false;
    };
  }, [outlineLink, workspaceLink, onLoad, retry]);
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
      {choices.kind === "error" && (
        <Alert title="Workspaces unavailable">{choices.message}</Alert>
      )}
      <AcceptedSources.Provider
        value={{
          publication: outline.value.publication_id,
          diagram: diagramAction,
          coverage: coverageAction,
        }}
      >
        <WorkspaceView
          key={outline.value.manifest_digest}
          outline={outline.value}
          choices={choices}
          onLoad={onLoad}
        />
      </AcceptedSources.Provider>
    </Stack>
  );
}
