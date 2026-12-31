import { PreviewPage, type PreviewProps } from "./RecordsPreviewTypes";
import { Alert, Button, Stack } from "@mantine/core";
import type { Action, Entity, Target } from "@siren-js/client";
import { Component, type ReactNode } from "react";
import { ExampleAccount } from "../../app/ExampleAccount";
import { SirenClient } from "../../client/SirenClient";
import { SirenActionExecutionProvider } from "../siren/SirenActionExecution";
import { SirenPage } from "../siren/SirenPage";
import { recordContract as contract } from "./RecordContract";
import { RecordEditor } from "./RecordEditor";

import { RecordsPreviewData } from "./RecordsPreviewData";

type PreviewSession = {
  entity: Entity;
  loading: boolean;
  error: string;
  editor: boolean;
};
export class RecordsPreview extends Component<PreviewProps, PreviewSession> {
  private readonly data = new RecordsPreviewData(this.props.scenario);
  private readonly client = new SirenClient();
  state: PreviewSession = {
    entity: this.data.initial(this.props.initial),
    loading: false,
    error: "",
    editor:
      this.props.initial === PreviewPage.Editor ||
      this.props.initial === PreviewPage.New,
  };
  private target: Target = contract.required(
    contract.target(this.state.entity),
    "Missing example target.",
  );
  private async follow(target: Target): Promise<void> {
    this.target = target;
    this.setState({ loading: true, error: "" });
    try {
      this.setState({ entity: await this.client.get(target), loading: false });
    } catch (reason) {
      this.setState({ error: contract.message(reason), loading: false });
    }
  }
  render(): ReactNode {
    const content = (
      <SirenActionExecutionProvider
        execute={(action, values) => this.client.execute(action, values)}
      >
        <Stack component="main" p="md">
          {this.state.error ? (
            <Alert color="red" title="Unable to load resource">
              <Stack>
                {this.state.error}
                <Button onClick={() => void this.follow(this.target)}>
                  Retry
                </Button>
              </Stack>
            </Alert>
          ) : (
            <SirenPage
              entity={this.state.entity}
              root={this.data.root()}
              isLoading={this.state.loading}
              onLoad={(target) => this.client.get(target)}
              onFollow={(target) => void this.follow(target)}
              onRefresh={() => void this.follow(this.target)}
              onSubmit={(action: Action, values: Record<string, unknown>) => {
                void this.client.execute(action, values).then((result) => {
                  if (result.kind === "entity")
                    this.setState({ entity: result.entity });
                });
              }}
            />
          )}
          {this.state.editor ? (
            <RecordEditor
              action={
                this.props.initial === PreviewPage.New
                  ? this.data.create
                  : this.data.update
              }
              source={
                this.props.initial === PreviewPage.New
                  ? { kind: "unavailable" }
                  : contract.target(this.data.record())
              }
              root={this.data.root()}
              onLoad={(target) => this.client.get(target)}
              onClose={() => this.setState({ editor: false })}
              onSaved={(entity) => this.setState({ entity, editor: false })}
            />
          ) : (
            <></>
          )}
        </Stack>
      </SirenActionExecutionProvider>
    );
    return this.props.initial === PreviewPage.Review ? (
      <ExampleAccount>{content}</ExampleAccount>
    ) : (
      content
    );
  }
}
