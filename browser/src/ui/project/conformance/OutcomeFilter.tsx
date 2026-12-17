import { ActionIcon, Menu, Text } from "@mantine/core";
import { IconCheck, IconFilter } from "@tabler/icons-react";
import { Outcome } from "./outcomes";

export function OutcomeFilter({
  value,
  counts,
  onChange,
}: {
  value: Outcome;
  counts: Map<Outcome, number>;
  onChange: (value: Outcome) => void;
}) {
  return (
    <Menu position="bottom-end" withInitialFocusPlaceholder={false}>
      <Menu.Target>
        <ActionIcon
          size="sm"
          variant={value === Outcome.All ? "default" : "light"}
          title="Filter conformance"
          aria-label={`Filter conformance · ${value}`}
        >
          <IconFilter size={14} />
        </ActionIcon>
      </Menu.Target>
      <Menu.Dropdown>
        {Object.values(Outcome).map((mode) => (
          <Menu.Item
            key={mode}
            onClick={() => onChange(mode)}
            leftSection={mode === value && <IconCheck size={14} />}
            rightSection={
              <Text size="xs" c="dimmed">
                {counts.get(mode) ?? 0}
              </Text>
            }
          >
            {mode}
          </Menu.Item>
        ))}
      </Menu.Dropdown>
    </Menu>
  );
}
