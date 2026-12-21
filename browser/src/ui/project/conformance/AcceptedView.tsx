import { Anchor, Box, Stack, Text, Title } from "@mantine/core";
import { createContext, useContext } from "react";
import type { Action } from "@siren-js/client";
import { DiagramPreviewContent } from "../../diagram/DiagramPreviewContent";
import type { SirenEntityProps } from "../../siren/SirenEntity";
import type { Reference } from "./contracts";

export const acceptedDiagramAction = "get_accepted_diagram";
export const acceptedCoverageAction = "get_accepted_coverage";

export const AcceptedSources = createContext<{
  publication: string | null;
  diagram?: Action | undefined;
  coverage?: Action | undefined;
}>({ publication: null });

export function OriginLink({ reference }: { reference: Reference }) {
  const { publication, diagram, coverage } = useContext(AcceptedSources);
  const ref =
    reference.kind === "method" || reference.kind === "property"
      ? reference.owner
      : reference;
  const action = ref.kind === "coverage" ? coverage : diagram;
  if (!publication || !action) return null;
  const url = new URL(action.href.toString(), window.location.href);
  url.searchParams.set("publication_id", publication);
  url.searchParams.set("unit_key", ref.unit_key);
  if (ref.kind !== "coverage")
    url.searchParams.set("diagram_id", ref.diagram_id);
  const title =
    ref.kind === "coverage"
      ? "Open coverage unit"
      : ref.kind === "file"
        ? "Open TreeView"
        : "Open ClassDiagram";
  return (
    <Anchor
      size="xs"
      target="_blank"
      rel="noopener"
      title={title + " in a new tab"}
      href={`#${url.pathname}${url.search}`}
    >
      {title}
    </Anchor>
  );
}

export function AcceptedDiagram({ entity }: SirenEntityProps) {
  const view = entity.properties as {
    diagram_kind: string;
    diagram_id: string;
    diagram_revision: number;
    source: string;
  };
  const title =
    view.diagram_kind === "classDiagram" ? "ClassDiagram" : "TreeView";
  return (
    <Stack>
      <Title order={2}>
        {title} · revision {view.diagram_revision}
      </Title>
      <Box h="70vh">
        <DiagramPreviewContent
          status="ready"
          diagramId={view.diagram_id}
          revision={view.diagram_revision}
          source={view.source}
          title={title}
        />
      </Box>
    </Stack>
  );
}

export function AcceptedCoverage({ entity }: SirenEntityProps) {
  const view = entity.properties as {
    source_root: string;
    coverage: string;
    exclusions: { path: string; reason: string }[];
  };
  return (
    <Stack gap="xs">
      <Title order={2}>Coverage · {view.source_root}</Title>
      <Text>
        {view.coverage === "closed" ? "Closed inventory" : "Declared inventory"}
      </Text>
      {view.exclusions.map((item) => (
        <Text key={item.path}>
          {item.path} — {item.reason}
        </Text>
      ))}
    </Stack>
  );
}
