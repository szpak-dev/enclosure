import {
  Accordion,
  ActionIcon,
  Alert,
  Box,
  NavLink,
  Button,
  Code,
  Group,
  List,
  SegmentedControl,
  Stack,
  Text,
  Tooltip,
} from "@mantine/core";
import { IconPencil } from "@tabler/icons-react";
import type { Action, Entity, SubEntity, Target } from "@siren-js/client";
import { Component, type ReactNode } from "react";
import {
  recordContract as contract,
  type JsonValue,
  type Available,
} from "./RecordContract";

export class RecordBoundary extends Component<
  { children: ReactNode; entity: Entity; onRefresh: () => void },
  { failure: string }
> {
  state = { failure: "" };
  componentDidCatch(error: Error): void {
    this.setState({ failure: error.message });
  }
  componentDidUpdate(
    previous: Readonly<{
      children: ReactNode;
      entity: Entity;
      onRefresh: () => void;
    }>,
  ): void {
    if (previous.entity !== this.props.entity && this.state.failure)
      this.setState({ failure: "" });
  }
  render(): ReactNode {
    return this.state.failure ? (
      <Alert color="red" role="alert" title="Records view unavailable">
        <Stack>
          {this.state.failure}
          <Button onClick={this.props.onRefresh}>Reload</Button>
        </Stack>
      </Alert>
    ) : (
      this.props.children
    );
  }
}

export function RecordLink({
  target,
  label,
  description,
  onFollow,
}: {
  target: Available<Target>;
  label: string;
  description: ReactNode;
  onFollow: (target: Target) => void;
}): ReactNode {
  if (target.kind === "unavailable")
    return (
      <NavLink
        component="div"
        label={label}
        description="Navigation unavailable"
      />
    );
  return (
    <NavLink
      component="a"
      href={`#${contract.href(target.value)}`}
      label={label}
      description={description}
      onClick={(event) => {
        event.preventDefault();
        onFollow(target.value);
      }}
    />
  );
}

export function RecordRows({
  items,
  onFollow,
  onEdit,
}: {
  items: readonly SubEntity[];
  onFollow: (target: Target) => void;
  onEdit: (action: Action, target: Target) => void;
}): ReactNode {
  return (
    <List
      listStyleType="none"
      spacing="xs"
      styles={{ itemWrapper: { width: "100%" }, itemLabel: { width: "100%" } }}
    >
      {items.map((item) => {
        const record = contract.summary(contract.properties(item));
        const target = contract.target(item);
        const edit = contract.action(item, "update_record");
        return (
          <List.Item key={record.id}>
            <Group gap="xs" justify="space-between" wrap="nowrap" w="100%">
              <Box flex={1} miw={0}>
                <RecordLink
                  target={target}
                  label={record.title}
                  description={record.category.title}
                  onFollow={onFollow}
                />
              </Box>
              {edit.kind === "available" && target.kind === "available" ? (
                <Tooltip label="Edit record">
                  <ActionIcon
                    variant="subtle"
                    aria-label={`Edit ${record.title}`}
                    onClick={() => onEdit(edit.value, target.value)}
                  >
                    <IconPencil size={20} />
                  </ActionIcon>
                </Tooltip>
              ) : (
                <></>
              )}
            </Group>
          </List.Item>
        );
      })}
    </List>
  );
}

export function RecordValue({ value }: { value: JsonValue }): ReactNode {
  if (typeof value === "object" && !value)
    return <Code>{JSON.stringify(value)}</Code>;
  if (typeof value === "string")
    return (
      <Text style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>
        {value.length ? value : "(empty text)"}
      </Text>
    );
  if (typeof value === "number" || typeof value === "boolean")
    return <Text>{String(value)}</Text>;
  if (Array.isArray(value))
    return value.length ? (
      <List spacing="xs">
        {value.map((item, index) => (
          <List.Item key={index}>
            <RecordValue value={item} />
          </List.Item>
        ))}
      </List>
    ) : (
      <Text c="dimmed">Empty list</Text>
    );
  const entries = Object.entries(value);
  return entries.length ? (
    <Stack gap="md">
      {entries.map(([name, item]) =>
        typeof item === "object" && item ? (
          <Accordion key={name} variant="contained">
            <Accordion.Item value={name}>
              <Accordion.Control>{name}</Accordion.Control>
              <Accordion.Panel>
                <RecordValue value={item} />
              </Accordion.Panel>
            </Accordion.Item>
          </Accordion>
        ) : (
          <Stack gap={4} key={name}>
            <Text fw={600}>{name}</Text>
            <RecordValue value={item} />
          </Stack>
        ),
      )}
    </Stack>
  ) : (
    <Text c="dimmed">Empty object</Text>
  );
}

export class RecordContent extends Component<
  { value: JsonValue; source?: string },
  { mode: string }
> {
  state = { mode: "reading" };
  render(): ReactNode {
    return (
      <Stack>
        <SegmentedControl
          aria-label="Content presentation"
          value={this.state.mode}
          onChange={(mode) => this.setState({ mode })}
          data={[
            { label: "Reading", value: "reading" },
            { label: "JSON", value: "json" },
          ]}
        />
        {this.state.mode === "reading" ? (
          <RecordValue value={this.props.value} />
        ) : (
          <Code block>
            {this.props.source ??
              JSON.stringify(this.props.value, (_, item) => item, 2)}
          </Code>
        )}
      </Stack>
    );
  }
}
