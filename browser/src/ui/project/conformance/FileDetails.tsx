import { Accordion, Group, Stack, Text, Title } from "@mantine/core";
import type { FileView, Notice, Row } from "./indexing";
import { SignatureCode } from "./SignatureCode";
import { signatureText } from "./languages/signature";
import { facet, label, type Signatures } from "./presentation";

export function Explanation({
  note,
  signatures,
}: {
  note: Notice;
  signatures: Signatures;
}) {
  const subject = facet(note.coordinate);
  if ("omission" in note)
    return (
      <Text size="sm">
        {subject} — {note.omission.reason}
      </Text>
    );
  return (
    <Stack gap={2}>
      <Text size="sm" fw={500}>
        {subject}
        {note.reason ? ` · ${label(note.reason)}` : ""}
      </Text>
      {note.detail && <Text size="sm">{note.detail}</Text>}
      {note.kind === "missing" && (
        <Text size="sm">Absent from the source inventory.</Text>
      )}
      {note.kind === "unexpected" && (
        <Text size="sm">Present outside the accepted inventory.</Text>
      )}
      {note.differences.map((difference, index) => (
        <Stack key={index} gap={0}>
          <Text size="sm">
            Expected{" "}
            <SignatureCode tokens={signatures.fact(difference.expected)} />
          </Text>
          <Text size="sm">
            Observed{" "}
            <SignatureCode tokens={signatures.fact(difference.observed)} />
          </Text>
        </Stack>
      ))}
    </Stack>
  );
}

function SymbolRow({
  row,
  checked,
  signatures,
}: {
  row: Row;
  checked: boolean;
  signatures: Signatures;
}) {
  const signature = (
    <Text component="span" size="sm">
      <SignatureCode tokens={row.signature} />
    </Text>
  );
  if (!row.notices.length)
    return (
      <Group gap="sm" py={4}>
        {signature}
        {checked && !row.verified && (
          <Text size="xs" c="dimmed">
            Unchecked
          </Text>
        )}
      </Group>
    );
  const statuses = [
    ...new Set(
      row.notices.map((note) =>
        "omission" in note ? "Omitted" : label(note.kind),
      ),
    ),
  ];
  return (
    <Accordion variant="default" chevronSize={14}>
      <Accordion.Item value="finding">
        <Accordion.Control px={0}>
          <Group gap="sm">
            {signature}
            <Text size="xs">{statuses.join(" · ")}</Text>
          </Group>
        </Accordion.Control>
        <Accordion.Panel px={0}>
          <Stack gap="xs">
            {row.notices.map((note, index) => (
              <Explanation key={index} note={note} signatures={signatures} />
            ))}
          </Stack>
        </Accordion.Panel>
      </Accordion.Item>
    </Accordion>
  );
}

export function FileDetails({
  file,
  signatures,
  checked,
}: {
  file: FileView;
  signatures: Signatures;
  checked: boolean;
}) {
  const counts = new Map<string, number>();
  for (const view of file.declarations) {
    const name = signatureText(view.signature);
    counts.set(name, (counts.get(name) ?? 0) + 1);
  }
  const views = new Map<string, number>();
  return (
    <Stack gap="md" aria-label="Expected symbols">
      {file.requirements
        .filter((row) => row.notices.length || (checked && !row.verified))
        .map((row) => (
          <SymbolRow
            key={row.key}
            row={{ ...row, signature: ["File"] }}
            checked={checked}
            signatures={signatures}
          />
        ))}
      {file.coverage.map((note, index) => (
        <Stack gap={2} key={index}>
          {note.coordinate.owners.length > 0 && (
            <Text ff="monospace" size="sm">
              <SignatureCode
                tokens={signatures.owners(note.coordinate.owners)}
              />
            </Text>
          )}
          <Explanation note={note} signatures={signatures} />
        </Stack>
      ))}
      {file.declarations.map((view) => {
        const name = signatureText(view.signature);
        const occurrence = (views.get(name) ?? 0) + 1;
        views.set(name, occurrence);
        const repeated = (counts.get(name) ?? 0) > 1;
        return (
          <Stack gap={2} key={view.key}>
            <Group gap="sm">
              <Title order={2} size="h5">
                <SignatureCode tokens={view.signature} />
              </Title>
              {repeated && (
                <Text size="xs" c="dimmed">
                  View {occurrence}
                </Text>
              )}
            </Group>
            {(view.notices.length > 0 || (checked && !view.verified)) && (
              <SymbolRow
                row={{ ...view, signature: ["Declaration"] }}
                checked={checked}
                signatures={signatures}
              />
            )}
            {view.members.map((member) => (
              <SymbolRow
                key={member.key}
                row={member}
                checked={checked}
                signatures={signatures}
              />
            ))}
          </Stack>
        );
      })}
      {!file.declarations.length && file.requirements.length > 0 && (
        <Text c="dimmed" size="sm">
          No symbols declared in this file.
        </Text>
      )}
    </Stack>
  );
}
