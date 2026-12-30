import { Alert, Button, Paper, Stack, Text, Title } from "@mantine/core";
import type { Entity, Link } from "@siren-js/client";
import { useCallback, useEffect, useState } from "react";
import { SirenActions } from "../siren/SirenActions";
import type { SirenEntityProps } from "../siren/SirenEntity";
import { DiagramCollection } from "./DiagramCollection";
import {
  type DiagramCollectionProperties,
  isOrderedDiagramCollection,
} from "./DiagramOrderingControls";

type DiagramSetProperties = Entity["properties"] & {
  description: string;
  title: string;
};

export type DiagramGalleryProps = SirenEntityProps & {
  collectionTarget: Link;
};

export function DiagramGallery({
  collectionTarget,
  entity,
  onFollow,
  onLoad,
  onSubmit,
}: DiagramGalleryProps) {
  const [state, setState] = useState<
    | { kind: "loading" }
    | { kind: "ready"; collection: Entity<DiagramCollectionProperties> }
    | { kind: "failed"; message: string }
  >({ kind: "loading" });
  const properties = entity.properties as DiagramSetProperties;

  const loadCollection = useCallback(async () => {
    setState({ kind: "loading" });
    try {
      const loaded = await onLoad(collectionTarget);
      if (!isOrderedDiagramCollection(loaded))
        throw new Error("Diagram collection ordering is unavailable.");
      setState({ kind: "ready", collection: loaded });
    } catch (reason) {
      setState({
        kind: "failed",
        message:
          reason instanceof Error ? reason.message : "Diagram loading failed.",
      });
    }
  }, [collectionTarget, onLoad]);

  useEffect(() => {
    void loadCollection();
  }, [loadCollection]);

  return (
    <Paper component="article" aria-label={properties.title} p="md" shadow="xs">
      <Stack>
        <div>
          <Title order={1}>{properties.title}</Title>
          {properties.description && (
            <Text c="dimmed">{properties.description}</Text>
          )}
        </div>

        {state.kind === "failed" && (
          <Alert color="red" role="alert" title="Unable to load diagrams">
            <Stack gap="xs">
              {state.message}
              <Button
                onClick={() => void loadCollection()}
                size="xs"
                variant="light"
              >
                Retry
              </Button>
            </Stack>
          </Alert>
        )}

        {state.kind === "loading" ? (
          <Text role="status">Loading diagrams…</Text>
        ) : state.kind === "ready" ? (
          <DiagramCollection
            collection={state.collection}
            onFollow={onFollow}
            onLoad={onLoad}
          />
        ) : (
          <></>
        )}

        <SirenActions
          actions={entity.actions}
          onSubmit={onSubmit}
          values={entity.properties}
        />
      </Stack>
    </Paper>
  );
}
