import type { ReactNode } from "react";
import { AppShell, Burger, Group, Text } from "@mantine/core";
import { ColorSchemeControl } from "./ColorSchemeControl";

export type AppHeaderProps = {
  controls: ReactNode;
  navigationOpened: boolean;
  onToggleNavigation: () => void;
};

export function AppHeader({
  controls,
  navigationOpened,
  onToggleNavigation,
}: AppHeaderProps) {
  return (
    <AppShell.Header>
      <Group h="100%" justify="space-between" px="md">
        <Group>
          <Burger
            aria-expanded={navigationOpened}
            aria-label="Toggle navigation"
            hiddenFrom="sm"
            onClick={onToggleNavigation}
            opened={navigationOpened}
            size="sm"
          />
          <Text fw={700}>Enclosure</Text>
        </Group>
        <Group gap="xs" wrap="nowrap">
          <ColorSchemeControl />
          {controls}
        </Group>
      </Group>
    </AppShell.Header>
  );
}
