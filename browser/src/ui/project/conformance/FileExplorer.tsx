import {
  Accordion,
  Stack,
  Grid,
  Group,
  ScrollArea,
  Text,
  Tree,
  useTree,
} from "@mantine/core";
import {
  IconAlertCircle,
  IconFolder,
  IconFolderOpen,
  IconFile,
} from "@tabler/icons-react";
import { useMemo, useState } from "react";
import type { CheckResult, Outline } from "./contracts";
import { fileTree, indexOutline } from "./indexing";
import { Explanation, FileDetails } from "./FileDetails";

export function FileExplorer({
  outline,
  result,
}: {
  outline: Outline;
  result?: CheckResult | undefined;
}) {
  const { files, signatures, outside } = useMemo(
    () => indexOutline(outline, result),
    [outline, result],
  );
  const data = useMemo(() => fileTree(files.keys()), [files]);
  let firstNode = data[0];
  while (firstNode?.children) firstNode = firstNode.children[0];
  const first = firstNode?.value;
  const [picked, setPicked] = useState(first);
  const path = picked && files.has(picked) ? picked : first;
  const file = path ? files.get(path) : undefined;
  const tree = useTree({
    initialExpandedState: Object.fromEntries(
      (first?.split("/").slice(0, -1) ?? []).map((_, index, parts) => [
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
        <Accordion variant="default">
          <Accordion.Item value="coverage">
            <Accordion.Control>
              Findings outside declared files ({outside.length})
            </Accordion.Control>
            <Accordion.Panel>
              <Stack gap="sm">
                {outside.map((note, index) => (
                  <Stack key={index} gap={2}>
                    <Text fw={500} size="sm">
                      {[note.coordinate.path, ...note.coordinate.owners].join(
                        " · ",
                      )}
                    </Text>
                    <Explanation note={note} signatures={signatures} />
                  </Stack>
                ))}
              </Stack>
            </Accordion.Panel>
          </Accordion.Item>
        </Accordion>
      )}
      {!file ? (
        <Text size="sm" c="dimmed">
          No files declared.
        </Text>
      ) : (
        <Grid gap={{ base: "md", sm: "xl" }}>
          <Grid.Col span={{ base: 12, sm: 4 }}>
            <ScrollArea.Autosize
              mah={{ base: 220, sm: "65vh" }}
              type="auto"
              offsetScrollbars="present"
            >
              <Tree
                aria-label="Conformance files"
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
                  const entry = files.get(node.value);
                  const flagged =
                    entry &&
                    (entry.coverage.length > 0 ||
                      entry.requirements.some((row) => row.notices.length) ||
                      entry.declarations.some(
                        (view) =>
                          view.notices.length ||
                          view.members.some((row) => row.notices.length),
                      ));
                  return (
                    <Group {...elementProps} gap={6} wrap="nowrap">
                      <Icon size={14} aria-hidden="true" />
                      <Text
                        size="sm"
                        truncate="end"
                        title={node.label?.toString()}
                      >
                        {node.label}
                      </Text>
                      {flagged && (
                        <IconAlertCircle
                          size={14}
                          aria-label="Has findings or omissions"
                          role="img"
                        />
                      )}
                    </Group>
                  );
                }}
              />
            </ScrollArea.Autosize>
          </Grid.Col>
          <Grid.Col span={{ base: 12, sm: 8 }}>
            <FileDetails
              file={file}
              signatures={signatures}
              checked={!!result}
            />
          </Grid.Col>
        </Grid>
      )}
    </Stack>
  );
}
