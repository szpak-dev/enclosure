import { Paper, Stack, Title } from "@mantine/core";
import type { Action, Entity, Target } from "@siren-js/client";
import { sirenRegistry } from "./SirenRegistry";
import { SirenActions } from "./SirenActions";
import { SirenCollection } from "./SirenCollection";
import { SirenProperties } from "./SirenProperties";
import { SirenRelatedResources } from "./SirenRelatedResources";
import { entityLabel } from "./SirenLabels";
import { navigableResources } from "./SirenNavigationModel";

export type SirenEntityProps = {
  entity: Entity;
  onFollow: (target: Target) => void;
  onLoad: (target: Target) => Promise<Entity>;
  onRefresh: () => void;
  onSubmit: (action: Action, values: Record<string, unknown>) => void;
  root: Entity;
};

export function SirenEntity({
  entity,
  onFollow,
  onLoad,
  onRefresh,
  onSubmit,
  root,
}: SirenEntityProps) {
  if (entity.class.includes("collection")) {
    const CollectionComponent = sirenRegistry.collections.resolve(entity);
    if (CollectionComponent) {
      return (
        <CollectionComponent
          entity={entity}
          onFollow={onFollow}
          onLoad={onLoad}
          onRefresh={onRefresh}
          onSubmit={onSubmit}
          root={root}
        />
      );
    }
    return (
      <SirenCollection
        entity={entity}
        onFollow={onFollow}
        onLoad={onLoad}
        onSubmit={onSubmit}
      />
    );
  }

  const EntityComponent = sirenRegistry.entities.resolve(entity);

  if (EntityComponent) {
    return (
      <EntityComponent
        entity={entity}
        onFollow={onFollow}
        onLoad={onLoad}
        onRefresh={onRefresh}
        onSubmit={onSubmit}
        root={root}
      />
    );
  }

  const label = entityLabel(entity);

  return (
    <Paper component="article" aria-label={label} p="md" shadow="xs">
      <Stack>
        <Title order={1}>{label}</Title>
        <SirenProperties
          entity={entity}
          exclude={Object.entries(entity.properties)
            .filter(
              ([name, value]) =>
                /(^|_)ids?$/i.test(name) ||
                (["name", "label", "title"].includes(name) && value === label),
            )
            .map(([name]) => name)}
        />
        {entity === root ? null : (
          <SirenRelatedResources
            onFollow={onFollow}
            resources={navigableResources(entity)}
          />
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
