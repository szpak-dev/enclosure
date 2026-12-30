import { Accordion, Group, Stack, Text, Title } from "@mantine/core";
import type { FileView, Notice, Row } from "./indexing";
import { SignatureCode } from "./SignatureCode";
import { EvidenceCounts } from "./outcomes";
import { StatusMark } from "./StatusMark";
import { OriginLink } from "./AcceptedView";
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
      <Stack gap={2}>
        <Text size="sm">
          {subject} — {note.omission.reason}
        </Text>
        <OriginLink reference={note.assertion_reference} />
      </Stack>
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
      <OriginLink reference={note.assertion_reference} />
    </Stack>
  );
}

function failedFirst<T>(items: T[], isFailed: (item: T) => boolean) {
  const failed: T[] = [];
  const rest: T[] = [];
  for (const item of items) (isFailed(item) ? failed : rest).push(item);
  return [...failed, ...rest];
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
  const facts = new EvidenceCounts().row(row);
  const mark = checked && <StatusMark facts={facts} />;
  const signature = (
    <Text component="span" size="sm">
      <SignatureCode tokens={row.signature} />
    </Text>
  );
  if (!row.notices.length)
    return (
      <Group gap="sm" py={4}>
        {mark}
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
    <Accordion
      key={String(facts.failed)}
      {...(facts.failed ? { defaultValue: "finding" } : {})}
      variant="default"
      chevronSize={14}
    >
      <Accordion.Item value="finding">
        <Accordion.Control px={0}>
          <Group gap="sm">
            {mark}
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
  matched,
  symbols,
  signatures,
  checked,
}: {
  file: FileView;
  matched: boolean;
  symbols: Map<string, EvidenceCounts>;
  signatures: Signatures;
  checked: boolean;
}) {
  const declarations = checked
    ? failedFirst(file.declarations, (view) => symbols.get(view.key)!.failed)
    : file.declarations;
  return (
    <Stack gap="md" aria-label="Expected symbols">
      {matched && file.requirements.length > 0 && (
        <Text size="sm">File matched</Text>
      )}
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
          <Group align="flex-start" gap="xs">
            <StatusMark facts={new EvidenceCounts().note(note)} />
            <Explanation note={note} signatures={signatures} />
          </Group>
        </Stack>
      ))}
      {declarations.map((view) => {
        const facts = symbols.get(view.key)!;
        const members = checked
          ? failedFirst(
              view.members,
              (member) => new EvidenceCounts().row(member).failed,
            )
          : view.members;
        return (
          <Stack gap={2} key={view.key}>
            <Group gap="sm">
              {checked && <StatusMark facts={facts} />}
              <Title order={2} size="h5">
                <SignatureCode tokens={view.signature} />
              </Title>
              {view.occurrence && (
                <Text size="xs" c="dimmed">
                  View {view.occurrence}
                </Text>
              )}
            </Group>
            {(view.notices.length > 0 ||
              (checked && !view.verified && !view.contextOnly)) && (
              <SymbolRow
                row={{ ...view, signature: ["Declaration"] }}
                checked={checked}
                signatures={signatures}
              />
            )}
            {members.map((member) => (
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
      {!file.hasSymbols && file.requirements.length > 0 && (
        <Text c="dimmed" size="sm">
          No symbols declared in this file.
        </Text>
      )}
    </Stack>
  );
}
