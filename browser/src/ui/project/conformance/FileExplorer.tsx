import {
  Accordion,
  Stack,
  Grid,
  Group,
  ScrollArea,
  Text,
  Tree,
  useTree,
  getTreeExpandedState,
  Tooltip,
} from "@mantine/core";
import { IconFolder, IconFolderOpen, IconFile } from "@tabler/icons-react";
import { useMemo, useState } from "react";
import {
  EvidenceCounts,
  Outcome,
  filterEvidence,
  evidenceIndex,
} from "./outcomes";
import { fileTree, type indexOutline } from "./indexing";
import { StatusMark } from "./StatusMark";
import { Explanation, FileDetails } from "./FileDetails";

export function FileExplorer({
  picked,
  setPicked,
  index,
  evidence,
  filter,
  checked,
}: {
  picked: string | undefined;
  setPicked: (path: string) => void;
  index: ReturnType<typeof indexOutline>;
  evidence: ReturnType<typeof evidenceIndex>;
  filter: Outcome;
  checked: boolean;
}) {
  const { signatures } = index;
  const [focused, setFocused] = useState<string>();
  const { files, outside } = useMemo(
    () => filterEvidence(index.files, index.outside, filter),
    [index, filter],
  );
  const data = useMemo(() => fileTree(files.keys()), [files]);
  let firstNode = data[0];
  while (firstNode?.children) firstNode = firstNode.children[0];
  const first = firstNode?.value;
  const path = picked && files.has(picked) ? picked : first;
  const file = path ? files.get(path) : undefined;
  const tree = useTree({
    initialExpandedState:
      filter !== Outcome.All
        ? getTreeExpandedState(data, "*")
        : Object.fromEntries(
            (path?.split("/").slice(0, -1) ?? []).map((_, index, parts) => [
              parts.slice(0, index + 1).join("/") + "/",
              true,
            ]),
          ),
    selectedState: path ? [path] : [],
    onSelectedStateChange: (selection) => {
      const next = selection[0];
      if (next && files.has(next)) setPicked(next);
    },
  });
  return (
    <Stack gap="md">
      {outside.length > 0 && (
        <Accordion
          variant="default"
          defaultValue={filter === Outcome.All ? null : "coverage"}
        >
          <Accordion.Item value="coverage">
            <Accordion.Control>
              Findings outside declared files ({outside.length})
            </Accordion.Control>
            <Accordion.Panel>
              <Stack gap="sm">
                {outside.map((note, index) => (
                  <Stack key={index} gap={2}>
                    <Group gap="xs">
                      <StatusMark facts={new EvidenceCounts().note(note)} />
                      <Text fw={500} size="sm">
                        {[note.coordinate.path, ...note.coordinate.owners].join(
                          " · ",
                        )}
                      </Text>
                    </Group>
                    <Explanation note={note} signatures={signatures} />
                  </Stack>
                ))}
              </Stack>
            </Accordion.Panel>
          </Accordion.Item>
        </Accordion>
      )}
      {!file && !outside.length ? (
        <Text size="sm" c="dimmed">
          {filter === Outcome.All
            ? "No files declared."
            : "No results for this filter."}
        </Text>
      ) : file ? (
        <Grid gap={{ base: "md", sm: "xl" }}>
          <Grid.Col span={{ base: 12, sm: 4 }}>
            <ScrollArea.Autosize
              mah={{ base: 220, sm: "65vh" }}
              type="auto"
              offsetScrollbars="present"
            >
              <Tree
                aria-label="Conformance files"
                onFocusCapture={(event) => {
                  const node = event.target as HTMLElement;
                  setFocused(
                    node.matches(":focus-visible")
                      ? node.dataset.value
                      : undefined,
                  );
                }}
                onBlurCapture={() => setFocused(undefined)}
                data={data}
                tree={tree}
                withLines
                onKeyDownCapture={(event) => {
                  if (event.key !== "Enter" && event.key !== " ") return;
                  const target = event.target as HTMLElement;
                  const value =
                    target.closest<HTMLElement>('[role="treeitem"]')?.dataset
                      .value;
                  if (!value) return;
                  if (files.has(value)) setPicked(value);
                  else if (event.key === "Enter") tree.toggleExpanded(value);
                  else return;
                  event.preventDefault();
                  event.stopPropagation();
                }}
                selectOnClick
                allowRangeSelection={false}
                renderNode={({ node, expanded, hasChildren, elementProps }) => {
                  const Icon = hasChildren
                    ? expanded
                      ? IconFolderOpen
                      : IconFolder
                    : IconFile;
                  const facts = checked
                    ? evidence.markers.get(node.value)
                    : undefined;
                  const row = (
                    <Group {...elementProps} gap={6} wrap="nowrap">
                      <Icon size={14} aria-hidden="true" />
                      <Text
                        size="sm"
                        truncate="end"
                        title={node.label?.toString()}
                      >
                        {node.label}
                      </Text>
                      {facts && <StatusMark facts={facts} />}
                    </Group>
                  );
                  return facts ? (
                    <Tooltip
                      label={facts.description}
                      {...(focused === node.value ? { opened: true } : {})}
                    >
                      {row}
                    </Tooltip>
                  ) : (
                    row
                  );
                }}
              />
            </ScrollArea.Autosize>
          </Grid.Col>
          <Grid.Col span={{ base: 12, sm: 8 }}>
            <FileDetails
              file={file}
              symbols={evidence.symbols}
              signatures={signatures}
              matched={filter === Outcome.Matched}
              checked={checked}
            />
          </Grid.Col>
        </Grid>
      ) : null}
    </Stack>
  );
}
