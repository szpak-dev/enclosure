import { Alert, Paper, Skeleton, Stack, Tabs } from "@mantine/core";
import type { Link } from "@siren-js/client";
import { useEffect, useState } from "react";
import {
  PropertyTable,
  ResourceCards,
  ResourcePage,
  Section,
} from "../resource/ResourcePrimitives";
import type { SirenEntityProps } from "../siren/SirenEntity";
import {
  acceptedDiagramAction,
  acceptedCoverageAction,
} from "./conformance/AcceptedView";
import { ProjectConformance } from "./conformance/ProjectConformance";
import { ProjectActions } from "./ProjectActions";
import { projectPresentation } from "./ProjectPresentation";

export function ProjectEntity({
  entity,
  onFollow,
  onLoad,
  onRefresh,
}: SirenEntityProps) {
  const links = entity.links.filter((link) => !link.rel.includes("self"));
  const runtime: Link[] = [];
  const governance: Link[] = [];
  const diagramAction = entity.actions.find(
    (action) => action.name === acceptedDiagramAction,
  );
  const coverageAction = entity.actions.find(
    (action) => action.name === acceptedCoverageAction,
  );
  const outlineLink = entity.actions.find(
    (action) => action.name === "get_project_conformance_outline",
  );
  links.forEach((link) => {
    if (link.title === "WorkspaceBinding") runtime.push(link);
    else governance.push(link);
  });
  const title = projectPresentation.title(entity, "Project");
  const configurationLink = governance.find(
    (link) => link.title === "ProjectArchitectureConfiguration",
  );
  type UpdateValues =
    | { kind: "loading" }
    | { kind: "unavailable" }
    | { kind: "ready"; values: object };
  const [updateValues, setUpdateValues] = useState<UpdateValues>(
    configurationLink ? { kind: "loading" } : { kind: "unavailable" },
  );

  useEffect(() => {
    let active = true;
    if (!configurationLink) {
      setUpdateValues({ kind: "unavailable" });
      return () => {
        active = false;
      };
    }
    setUpdateValues({ kind: "loading" });
    void onLoad(configurationLink)
      .then(async (collection) => {
        const item = collection.entities[0];
        if (!item) {
          if (active) setUpdateValues({ kind: "unavailable" });
          return;
        }
        const target = projectPresentation.itemTarget(item);
        if (target.kind === "absent") {
          if (active) setUpdateValues({ kind: "unavailable" });
          return;
        }
        const configuration = await onLoad(target.target);
        if (active)
          setUpdateValues({
            kind: "ready",
            values: Object.assign({}, entity.properties, {
              boundaries_yaml: projectPresentation.text(
                configuration.properties,
                "boundaries_yaml",
              ),
              shape_yaml: projectPresentation.text(
                configuration.properties,
                "shape_yaml",
              ),
              stack: {
                language: projectPresentation.inputText(
                  entity.properties,
                  "language_id",
                ),
                language_version: projectPresentation.inputText(
                  entity.properties,
                  "language_version",
                ),
                package_manager: projectPresentation.inputText(
                  entity.properties,
                  "package_manager_id",
                ),
              },
            }),
          });
      })
      .catch(() => {
        if (active) setUpdateValues({ kind: "unavailable" });
      });
    return () => {
      active = false;
    };
  }, [configurationLink, entity.properties, onLoad]);

  const actions =
    updateValues.kind === "ready"
      ? entity.actions
      : entity.actions.filter((action) => action.name !== "update_project");

  const overview = (
    <Stack gap="xl">
      <ProjectActions
        actions={actions}
        dangerNames={[]}
        omitNames={[
          "get_project",
          "get_project_conformance_outline",
          acceptedDiagramAction,
          acceptedCoverageAction,
        ]}
        onRefresh={onRefresh}
        primaryName="update_project"
        values={
          updateValues.kind === "ready"
            ? updateValues.values
            : entity.properties
        }
      />
      {updateValues.kind === "loading" && (
        <Skeleton
          aria-label="Loading project configuration"
          height={36}
          role="status"
          width={280}
        />
      )}
      {updateValues.kind === "unavailable" && (
        <Alert title="Update unavailable" variant="default">
          The advertised architecture configuration could not be loaded, so the
          update form is withheld to protect the existing configuration.
        </Alert>
      )}
      <Section title="Project metadata">
        <Paper p="md" radius="md" withBorder>
          <PropertyTable
            caption="Project metadata"
            label={(name) => projectPresentation.label(name)}
            properties={entity.properties}
            text={(properties, name) =>
              projectPresentation.text(properties, name)
            }
            visible={["language_id", "language_version", "package_manager_id"]}
          />
        </Paper>
      </Section>
      <Stack gap="xl">
        <Section title="Runtime">
          <ResourceCards
            label={(link) => projectPresentation.linkLabel(link)}
            links={runtime}
            onFollow={onFollow}
          />
        </Section>
        <Section title="Governance">
          <ResourceCards
            label={(link) => projectPresentation.linkLabel(link)}
            links={governance}
            onFollow={onFollow}
          />
        </Section>
      </Stack>
    </Stack>
  );
  return (
    <ResourcePage title={title}>
      {outlineLink ? (
        <Tabs defaultValue="overview" keepMounted={false}>
          <Tabs.List>
            <Tabs.Tab value="overview">Overview</Tabs.Tab>
            <Tabs.Tab value="conformance">Conformance</Tabs.Tab>
          </Tabs.List>
          <Tabs.Panel value="overview" pt="md">
            {overview}
          </Tabs.Panel>
          <Tabs.Panel value="conformance" pt="md">
            <ProjectConformance
              outlineLink={outlineLink}
              {...(diagramAction ? { diagramAction } : {})}
              {...(coverageAction ? { coverageAction } : {})}
              {...(runtime[0] ? { workspaceLink: runtime[0] } : {})}
              onLoad={onLoad}
            />
          </Tabs.Panel>
        </Tabs>
      ) : (
        overview
      )}
    </ResourcePage>
  );
}
