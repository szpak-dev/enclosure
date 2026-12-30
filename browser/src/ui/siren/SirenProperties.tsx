import { Box, Code, SimpleGrid, Text } from "@mantine/core";
import type { Entity } from "@siren-js/client";
import { SirenValue, type SirenPropertyValue } from "./SirenValue";

const YAML_PROPERTIES = [
  ["shape_yaml", "Shape YAML"],
  ["boundaries_yaml", "Boundaries YAML"],
] as const;

export type SirenPropertiesProps = {
  entity: Entity;
  exclude?: string[];
};

export function SirenProperties({
  entity,
  exclude = [],
}: SirenPropertiesProps) {
  const entries = Object.entries(entity.properties).filter(
    (entry): entry is [string, SirenPropertyValue] =>
      !exclude.includes(entry[0]) &&
      (typeof entry[1] === "string" ||
        typeof entry[1] === "number" ||
        typeof entry[1] === "boolean" ||
        (typeof entry[1] === "object" && !!entry[1])),
  );
  const yamlNames = new Set<string>(YAML_PROPERTIES.map(([name]) => name));
  const properties = entries.filter(([name]) => !yamlNames.has(name));
  const yaml = new Map(entries);

  return (
    <SimpleGrid cols={{ base: 1, sm: 2 }} component="dl" spacing="lg">
      {properties.map(([name, value]) => (
        <div key={name}>
          <Text component="dt" fw={600}>
            {name}
          </Text>
          <Box component="dd">
            <SirenValue value={value} />
          </Box>
        </div>
      ))}
      {YAML_PROPERTIES.flatMap(([name, label]) => {
        const value = yaml.get(name);
        return typeof value === "string"
          ? [
              <div key={name}>
                <Text component="dt" fw={600}>
                  {label}
                </Text>
                <Box component="dd" m={0}>
                  <Code
                    aria-label={`${label} configuration`}
                    block
                    style={{ maxHeight: "32rem", overflow: "auto" }}
                  >
                    {value}
                  </Code>
                </Box>
              </div>,
            ]
          : [];
      })}
    </SimpleGrid>
  );
}
