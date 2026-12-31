import {
  Alert,
  Badge,
  Button,
  Code,
  Group,
  Paper,
  Stack,
  Text,
  Title,
} from "@mantine/core";
import { notifications } from "@mantine/notifications";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import type { ReactElement, ReactNode } from "react";
import {
  ApprovalState,
  BrowserContract,
  type ReviewDecision,
  Decision,
  MutationNetwork,
  QueryScope,
  Relation,
} from "../../client/BrowserContract";
import { useAccount } from "../../app/providers/SessionProvider";
import { useSirenActionExecution } from "../siren/SirenActionExecution";
import type { SirenEntityProps } from "../siren/SirenEntity";
import { ResourcePage } from "../resource/ResourcePrimitives";

export function ApprovalRequestPage(props: SirenEntityProps): ReactElement {
  return (
    <ResourcePage title="Review operation">
      <DecisionPanel page={props} guidance={false}>
        {() => (
          <Text>
            Approval allows the original requester to retry this exact operation
            once before it expires.
          </Text>
        )}
      </DecisionPanel>
    </ResourcePage>
  );
}

type DecisionProps = {
  page: SirenEntityProps;
  guidance: boolean;
  children: (state: ApprovalState) => ReactNode;
};

export function DecisionPanel(props: DecisionProps): ReactElement {
  const contract = new BrowserContract();
  const schema = props.guidance ? contract.guidance : contract.inspection;
  const result = schema.safeParse(props.page.entity.properties);
  if (!result.success)
    return (
      <Alert color="red" role="alert" title="Unable to display this review">
        <Button variant="light" onClick={props.page.onRefresh}>
          Retry
        </Button>
      </Alert>
    );
  return <ReviewDetails {...props} data={result.data} contract={contract} />;
}

function ReviewDetails({
  page,
  guidance,
  children,
  data,
  contract,
}: DecisionProps & {
  data: ReviewDecision;
  contract: BrowserContract;
}): ReactElement {
  const { request } = data;
  const execution = useSirenActionExecution();
  const account = useAccount();
  const queries = useQueryClient();
  const confirmation = guidance ? Decision.Confirm : Decision.Approve;
  const enabled =
    request.state === ApprovalState.Pending &&
    account.canApprove &&
    data.can_decide &&
    execution.kind === "available";
  const linked = page.entity.links.find((link) =>
    link.rel.includes(Relation.Item),
  );
  const change = useMutation({
    networkMode: MutationNetwork.Immediate,
    retry: false,
    mutationFn: async (decision: Decision) => {
      if (execution.kind !== "available")
        throw new Error("Review actions are unavailable.");
      const owner =
        decision === Decision.Reject && guidance && linked
          ? await page.onLoad(linked)
          : page.entity;
      if (decision === Decision.Reject && guidance) {
        const inspection = contract.inspection.parse(owner.properties);
        if (
          inspection.request.state !== ApprovalState.Pending ||
          inspection.request.id !== request.id ||
          inspection.request.payload_digest !== data.scope_digest
        )
          throw new Error("The linked request does not match this review.");
      }
      const action = contract.action(owner, decision);
      const payload =
        decision === Decision.Confirm
          ? { scope_digest: data.scope_digest }
          : {};
      await execution.execute(action, payload);
      return decision;
    },
    onSuccess: (decision) => {
      if (!account.client.active) return;
      notifications.show({
        closeButtonProps: { "aria-label": "Dismiss notification" },
        color: "teal",
        message:
          decision === Decision.Reject
            ? "Request rejected."
            : "Approved. The original requester may now retry.",
      });
    },
    onError: () => {
      if (!account.client.active) return;
      notifications.show({
        closeButtonProps: { "aria-label": "Dismiss notification" },
        color: "red",
        message:
          "Decision was not confirmed. Review the current request before trying again.",
      });
    },
    onSettled: () => {
      if (!account.client.active) return;
      void queries.invalidateQueries({ queryKey: [QueryScope.Inbox] });
    },
  });
  return (
    <Stack maw={860} style={{ overflowWrap: "anywhere" }}>
      <Paper withBorder p="md" radius="md">
        <Stack gap="sm">
          <Group justify="space-between">
            <Title order={2} size="h4">
              Request details
            </Title>
            <Badge variant="light">{request.state}</Badge>
          </Group>
          <Text size="sm">
            Requested by {request.actor_id} ({request.actor_kind})
          </Text>
          <Text fw={600}>{request.operation_id}</Text>
          <Text size="sm">{request.target}</Text>
          <Text c="dimmed" size="sm">
            Expires {new Date(request.expires_at).toLocaleString()}
          </Text>
          <Text size="xs" fw={600}>
            Payload digest
          </Text>
          <Code block style={{ whiteSpace: "pre-wrap" }}>
            {request.payload_digest}
          </Code>
        </Stack>
      </Paper>
      {children(request.state)}
      {enabled ? (
        <Group>
          {page.entity.actions.some(
            (action) => action.name === confirmation,
          ) && (
            <Button
              h="auto"
              py="xs"
              styles={{ label: { whiteSpace: "normal", lineHeight: 1.4 } }}
              loading={change.isPending}
              onClick={() =>
                change.mutate(confirmation, { onSettled: page.onRefresh })
              }
            >
              {guidance
                ? "Approve these changes for the listed projects"
                : "Approve once"}
            </Button>
          )}
          {(guidance
            ? Boolean(linked)
            : page.entity.actions.some(
                (action) => action.name === Decision.Reject,
              )) && (
            <Button
              color="red"
              variant="light"
              disabled={change.isPending}
              onClick={() =>
                change.mutate(Decision.Reject, { onSettled: page.onRefresh })
              }
            >
              Reject
            </Button>
          )}
        </Group>
      ) : (
        <Alert>
          There is no decision available for this request. Return to the
          original task to check its status.
        </Alert>
      )}
    </Stack>
  );
}
