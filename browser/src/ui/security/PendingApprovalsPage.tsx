import { Alert, Badge, Button, Group, Paper, Stack, Text } from "@mantine/core";
import { EmbeddedLink } from "@siren-js/client";
import { IconArrowRight, IconRefresh } from "@tabler/icons-react";
import type { ReactElement } from "react";
import {
  BrowserContract,
  Relation,
  type PendingApproval,
} from "../../client/BrowserContract";
import { useAccount } from "../../app/providers/SessionProvider";
import { ResourcePage } from "../resource/ResourcePrimitives";
import type { SirenEntityProps } from "../siren/SirenEntity";

export function PendingApprovalsPage({
  entity,
  onFollow,
  onRefresh,
}: SirenEntityProps): ReactElement {
  const account = useAccount();
  if (!account.canApprove)
    return (
      <Alert color="orange">
        Reviewer access is required to see pending approvals.
      </Alert>
    );
  const contract = new BrowserContract();
  const page = contract.approvalPage.safeParse(entity.properties);
  const next = entity.links.find((link) => link.rel.includes(Relation.Next));
  const invalid = (
    <Alert color="red" title="Unable to display pending approvals">
      <Button variant="light" onClick={onRefresh}>
        Retry
      </Button>
    </Alert>
  );
  if (!page.success || (page.data.has_more && !next)) return invalid;
  const requests: PendingApproval[] = [];
  for (const item of entity.entities) {
    if (item instanceof EmbeddedLink) return invalid;
    const request = contract.pendingApproval.safeParse(item.properties);
    if (!request.success) return invalid;
    requests.push(request.data);
  }
  return (
    <ResourcePage title="Pending approvals">
      <Stack gap="md" maw={960}>
        <Group justify="space-between">
          <Text c="dimmed" size="sm">
            Requests assigned to you, ordered by earliest expiry.
          </Text>
          <Button
            variant="subtle"
            size="sm"
            leftSection={<IconRefresh size={16} />}
            onClick={onRefresh}
          >
            Refresh
          </Button>
        </Group>
        {requests.length === 0 && (
          <Paper withBorder p="xl" radius="md">
            <Text ta="center" c="dimmed" role="status">
              {page.data.first_page
                ? "No approvals are waiting for your review."
                : "No pending approvals remain on this page."}
            </Text>
          </Paper>
        )}
        {requests.map((request) => (
          <Paper
            component="article"
            key={request.id}
            withBorder
            radius="md"
            p="lg"
          >
            <Stack gap="sm" style={{ overflowWrap: "anywhere" }}>
              <Group justify="space-between">
                <Text fw={600}>{request.operation_id}</Text>
                <Badge
                  variant="light"
                  color="orange"
                  c="var(--mantine-color-text)"
                  tt="none"
                >
                  Expires {new Date(request.expires_at).toLocaleString()}
                </Badge>
              </Group>
              <Text size="sm">{request.target}</Text>
              <Group justify="space-between">
                <Text c="dimmed" size="sm">
                  Requested by {request.actor_id} ({request.actor_kind}) on{" "}
                  {new Date(request.requested_at).toLocaleString()}
                </Text>
                <Button
                  component="a"
                  href={request.browser}
                  aria-label={`Review ${request.operation_id} on ${request.target}`}
                  rightSection={<IconArrowRight size={16} />}
                >
                  Review
                </Button>
              </Group>
            </Stack>
          </Paper>
        ))}
        {!page.data.first_page && (
          <Button variant="subtle" onClick={() => onFollow(account.approvals)}>
            Back to first page
          </Button>
        )}
        {page.data.has_more && next && (
          <Button variant="default" onClick={() => onFollow(next)}>
            Next approvals
          </Button>
        )}
      </Stack>
    </ResourcePage>
  );
}
