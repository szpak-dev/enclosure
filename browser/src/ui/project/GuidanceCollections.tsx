import { Alert, List, NavLink, Skeleton, Stack } from "@mantine/core";
import type { Entity, SubEntity, Target } from "@siren-js/client";
import { useEffect, useState } from "react";
import { ResourcePage, Section } from "../resource/ResourcePrimitives";
import type { SirenEntityProps } from "../siren/SirenEntity";
import { SirenContinuation } from "../siren/SirenContinuation";
import { ProjectActions } from "./ProjectActions";
import { projectPresentation } from "./ProjectPresentation";

type RecordResolution =
  | { kind: "loading" }
  | { kind: "resolved"; title: string }
  | { kind: "failed" };

type RecordReferenceProps = {
  item: SubEntity;
  onFollow: (target: Target) => void;
  onLoad: (target: Target) => Promise<Entity>;
  recordId: string;
  description: string;
};

function RecordReference({
  item,
  onFollow,
  onLoad,
  recordId,
  description,
}: RecordReferenceProps) {
  const [resolution, setResolution] = useState<RecordResolution>({
    kind: "loading",
  });
  const target = projectPresentation.recordTarget(item, recordId);

  useEffect(() => {
    let active = true;
    if (target.kind === "absent") {
      setResolution({ kind: "failed" });
      return () => {
        active = false;
      };
    }
    setResolution({ kind: "loading" });
    void onLoad(target.target).then(
      (record) => {
        if (active)
          setResolution({
            kind: "resolved",
            title: projectPresentation.title(record, "Guidance record"),
          });
      },
      () => {
        if (active) setResolution({ kind: "failed" });
      },
    );
    return () => {
      active = false;
    };
  }, [onLoad, recordId, target.kind === "present" ? target.target : recordId]);

  if (resolution.kind === "loading")
    return (
      <Skeleton
        aria-label="Loading guidance record"
        height={32}
        role="status"
        width={220}
      />
    );
  if (resolution.kind === "failed" || target.kind === "absent")
    return (
      <NavLink
        label="Record title unavailable"
        description={description}
        component="div"
      />
    );
  return (
    <NavLink
      component="button"
      type="button"
      label={resolution.title}
      description={description}
      onClick={() => onFollow(target.target)}
    />
  );
}

export function GuidanceScopeCollection({
  entity,
  onFollow,
  onLoad,
  onRefresh,
}: SirenEntityProps) {
  const actionValues = {
    record_ids: entity.entities.map((item) =>
      projectPresentation.text(
        projectPresentation.itemProperties(item),
        "record_id",
      ),
    ),
  };
  return (
    <ResourcePage
      description="Ordered optional guidance eligible for routing to this project."
      title="Guidance scopes"
    >
      <ProjectActions
        actions={entity.actions}
        dangerNames={[]}
        omitNames={["find_guidance_scopes"]}
        onRefresh={onRefresh}
        primaryName="replace_guidance_scopes"
        values={actionValues}
      />
      <Section title="Eligible records">
        {entity.entities.length ? (
          <List
            listStyleType="none"
            spacing="xs"
            styles={{
              itemWrapper: { width: "100%" },
              itemLabel: { width: "100%" },
            }}
          >
            {entity.entities.map((item) => {
              const properties = projectPresentation.itemProperties(item);
              const recordId = projectPresentation.text(
                properties,
                "record_id",
              );
              return (
                <List.Item key={recordId}>
                  <RecordReference
                    item={item}
                    recordId={recordId}
                    onFollow={onFollow}
                    onLoad={onLoad}
                    description={
                      "Guidance position " +
                      projectPresentation.text(properties, "position")
                    }
                  />
                </List.Item>
              );
            })}
          </List>
        ) : (
          <Alert title="No optional guidance">
            This project does not advertise optional guidance scopes.
          </Alert>
        )}
        <SirenContinuation entity={entity} onFollow={onFollow} />
      </Section>
    </ResourcePage>
  );
}

export function GuidanceRelationshipCollection({
  entity,
  onFollow,
  onLoad,
  onRefresh,
}: SirenEntityProps) {
  const actionValues = {
    relationships: entity.entities.map((item) => {
      const properties = projectPresentation.itemProperties(item);
      return {
        kind: projectPresentation.text(properties, "kind"),
        source_record_id: projectPresentation.text(
          properties,
          "source_record_id",
        ),
        target_record_id: projectPresentation.text(
          properties,
          "target_record_id",
        ),
      };
    }),
  };
  return (
    <ResourcePage
      description="Typed relationships between authoritative guidance records."
      title="Guidance relationships"
    >
      <ProjectActions
        actions={entity.actions}
        dangerNames={[]}
        omitNames={["find_guidance_relationships"]}
        onRefresh={onRefresh}
        primaryName="replace_guidance_relationships"
        values={actionValues}
      />
      <Section title="Relationship graph">
        {entity.entities.length ? (
          <List
            listStyleType="none"
            spacing="xs"
            styles={{
              itemWrapper: { width: "100%" },
              itemLabel: { width: "100%" },
            }}
          >
            {entity.entities.map((item) => {
              const properties = projectPresentation.itemProperties(item);
              const kind = projectPresentation.label(
                projectPresentation.text(properties, "kind"),
              );
              return (
                <List.Item key={projectPresentation.text(properties, "id")}>
                  <Stack gap={0}>
                    <RecordReference
                      item={item}
                      onLoad={onLoad}
                      onFollow={onFollow}
                      recordId={projectPresentation.text(
                        properties,
                        "source_record_id",
                      )}
                      description={kind + " · Source"}
                    />
                    <RecordReference
                      item={item}
                      onLoad={onLoad}
                      onFollow={onFollow}
                      recordId={projectPresentation.text(
                        properties,
                        "target_record_id",
                      )}
                      description={kind + " · Target"}
                    />
                  </Stack>
                </List.Item>
              );
            })}
          </List>
        ) : (
          <Alert title="No relationships">
            This project does not advertise guidance relationships.
          </Alert>
        )}
        <SirenContinuation entity={entity} onFollow={onFollow} />
      </Section>
    </ResourcePage>
  );
}
