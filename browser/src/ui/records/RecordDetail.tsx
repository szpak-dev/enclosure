import { Alert, Button, Group, List, Text } from "@mantine/core";
import type { Entity } from "@siren-js/client";
import { Component, type ReactNode } from "react";
import { ResourcePage, Section } from "../resource/ResourcePrimitives";
import type { SirenEntityProps } from "../siren/SirenEntity";
import { recordContract as contract, type Available } from "./RecordContract";
import { RecordLink, RecordBoundary, RecordContent } from "./RecordPrimitives";
import { RecordHistory } from "./RecordHistory";
import { RecordEditor } from "./RecordEditor";

type DetailState = { editing: boolean; saved: Available<Entity> };

export class RecordDetailView extends Component<SirenEntityProps, DetailState> {
  state: DetailState = { editing: false, saved: { kind: "unavailable" } };
  componentDidUpdate(previous: SirenEntityProps): void {
    if (previous.entity !== this.props.entity)
      this.setState({ editing: false, saved: { kind: "unavailable" } });
  }

  render(): ReactNode {
    const entity =
      this.state.saved.kind === "available"
        ? this.state.saved.value
        : this.props.entity;
    const record = contract.detail(entity);
    const edit = contract.action(entity, "update_record");
    const target = contract.target(entity);
    const resourceAction = contract.action(entity, "read_record_resource");
    return (
      <ResourcePage title={record.title} description={record.category.title}>
        <Group justify="flex-end">
          {edit.kind === "available" && target.kind === "available" ? (
            <Button onClick={() => this.setState({ editing: true })}>
              Edit record
            </Button>
          ) : (
            <></>
          )}
        </Group>
        {this.state.saved.kind === "available" ? (
          <Alert
            color="teal.9"
            variant="filled"
            autoContrast
            role="status"
            title="Record saved"
          >
            Your changes have been saved.
          </Alert>
        ) : (
          <></>
        )}
        {record.tags.length > 0 && (
          <Text size="sm">
            {record.tags.map((tag) => tag.name).join(" · ")}
          </Text>
        )}
        <Section title="Content">
          <RecordContent value={record.content} />
        </Section>
        <Section title={`Resources (${record.resourceCount})`}>
          {record.resources.length ? (
            <List
              listStyleType="none"
              spacing="xs"
              styles={{
                itemWrapper: { width: "100%" },
                itemLabel: { width: "100%" },
              }}
            >
              {record.resources.map((resource) => (
                <List.Item key={resource.path}>
                  <RecordLink
                    label={resource.path}
                    description={resource.language}
                    target={
                      resourceAction.kind === "available"
                        ? {
                            kind: "available",
                            value: contract.query(resourceAction.value, {
                              path: resource.path,
                              expected_revision: resource.revision,
                              offset: 0,
                              limit: 10000,
                            }),
                          }
                        : resourceAction
                    }
                    onFollow={this.props.onFollow}
                  />
                </List.Item>
              ))}
            </List>
          ) : (
            <Text c="dimmed">No resources attached.</Text>
          )}
        </Section>
        <RecordHistory
          {...this.props}
          key={record.id + ":" + record.revision}
          entity={entity}
          revision={record.revision}
        />
        {this.state.editing &&
        edit.kind === "available" &&
        target.kind === "available" ? (
          <RecordEditor
            action={edit.value}
            source={target}
            root={this.props.root}
            onLoad={this.props.onLoad}
            onClose={() => this.setState({ editing: false })}
            onSaved={(saved) => {
              this.setState({
                editing: false,
                saved: { kind: "available", value: saved },
              });
              this.props.onRefresh();
            }}
          />
        ) : (
          <></>
        )}
      </ResourcePage>
    );
  }
}

export function RecordDetail(props: SirenEntityProps): ReactNode {
  return (
    <RecordBoundary entity={props.entity} onRefresh={props.onRefresh}>
      <RecordDetailView {...props} />
    </RecordBoundary>
  );
}
