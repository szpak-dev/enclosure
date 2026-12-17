import type { FileView, Notice, Row } from "./indexing";

export enum Outcome {
  All = "All",
  Matched = "Matched",
  Files = "Unmatched files",
  Symbols = "Unmatched symbols",
  Unverified = "Unverified",
  Omitted = "Omitted",
}

function outcome(note: Notice): Outcome {
  if ("omission" in note) return Outcome.Omitted;
  if (note.kind === "unverified") return Outcome.Unverified;
  const ref = note.assertion_reference;
  return ref.kind === "file" ||
    (ref.kind === "coverage" && note.coordinate.facet === "file")
    ? Outcome.Files
    : Outcome.Symbols;
}

export function evidenceIndex(files: Map<string, FileView>, outside: Notice[]) {
  const counts = new Map<Outcome, number>();
  const markers = new Map<string, Set<Outcome>>();
  function record(outcomes: Set<Outcome>, path?: string) {
    for (const value of [Outcome.All, ...outcomes])
      counts.set(value, (counts.get(value) ?? 0) + 1);
    if (!path) return;
    const nodes = [path];
    for (let i = path.indexOf("/"); i >= 0; i = path.indexOf("/", i + 1))
      nodes.push(path.slice(0, i + 1));
    for (const node of nodes) {
      const flags = markers.get(node) ?? new Set<Outcome>();
      for (const value of outcomes)
        if (value !== Outcome.Matched) flags.add(value);
      markers.set(node, flags);
    }
  }
  for (const file of files.values()) {
    for (const row of [
      ...file.requirements,
      ...file.declarations.flatMap((view) => [view, ...view.members]),
    ]) {
      record(
        new Set(
          row.notices.length
            ? row.notices.map(outcome)
            : row.verified
              ? [Outcome.Matched]
              : [],
        ),
        file.path,
      );
    }
    for (const note of file.coverage)
      record(new Set([outcome(note)]), file.path);
  }
  for (const note of outside)
    record(new Set([outcome(note)]), note.coordinate.path);
  return { counts, markers };
}

export function filterEvidence(
  files: Map<string, FileView>,
  outside: Notice[],
  filter: Outcome,
) {
  if (filter === Outcome.All) return { files, outside };
  function rowMatch<T extends Row>(row: T): T[] {
    if (filter === Outcome.Matched)
      return row.verified && !row.notices.length ? [row] : [];
    const notices = row.notices.filter((note) => outcome(note) === filter);
    return notices.length ? [{ ...row, notices }] : [];
  }
  const visible = new Map<string, FileView>();
  for (const file of files.values()) {
    const requirements = file.requirements.flatMap(rowMatch);
    const coverage = file.coverage.filter((note) => outcome(note) === filter);
    const declarations = file.declarations.flatMap((view) => {
      const members = view.members.flatMap(rowMatch);
      const [own] = rowMatch(view);
      return own || members.length
        ? [
            {
              ...view,
              notices: own?.notices ?? [],
              contextOnly: !own,
              members,
            },
          ]
        : [];
    });
    if (requirements.length || declarations.length || coverage.length)
      visible.set(file.path, { ...file, requirements, coverage, declarations });
  }
  return {
    files: visible,
    outside: outside.filter((note) => outcome(note) === filter),
  };
}
