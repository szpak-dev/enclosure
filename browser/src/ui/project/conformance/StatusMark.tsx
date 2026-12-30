import { Box, useComputedColorScheme } from "@mantine/core";
import {
  IconCheck,
  IconHelpCircle,
  IconMinus,
  IconX,
} from "@tabler/icons-react";
import { EvidenceCounts, Outcome } from "./outcomes";

const marks = {
  [Outcome.Files]: { icon: IconX, color: "red" },
  [Outcome.Symbols]: { icon: IconX, color: "red" },
  [Outcome.Unverified]: { icon: IconHelpCircle, color: "yellow" },
  [Outcome.Omitted]: { icon: IconMinus, color: "gray" },
  [Outcome.Matched]: { icon: IconCheck, color: "green" },
};

export function StatusMark({ facts }: { facts: EvidenceCounts }) {
  const scheme = useComputedColorScheme();
  const status = facts.status;
  if (!status) return <></>;
  const { icon: Icon, color } = marks[status];
  return (
    <Box
      component="span"
      c={`${color}.${scheme === "dark" ? 4 : 9}`}
      display="inline-flex"
      role="img"
      aria-label={facts.description}
      title={facts.description}
    >
      <Icon size={14} aria-hidden="true" />
    </Box>
  );
}
