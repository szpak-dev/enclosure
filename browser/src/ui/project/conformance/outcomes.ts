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

const severity = [
  Outcome.Files,
  Outcome.Symbols,
  Outcome.Unverified,
  Outcome.Omitted,
] as const;

export class EvidenceCounts {
  readonly counts = new Map<Outcome, number>();
  unchecked = 0;

  private increment(mode: Outcome, amount = 1) {
    this.counts.set(mode, (this.counts.get(mode) ?? 0) + amount);
  }

  row(row: Row) {
    this.increment(Outcome.All);
    if (row.notices.length) {
      for (const mode of new Set(row.notices.map(outcome)))
        this.increment(mode);
    } else if (row.verified) this.increment(Outcome.Matched);
    else this.unchecked++;
    return this;
  }

  note(note: Notice) {
    this.increment(Outcome.All);
    this.increment(outcome(note));
    return this;
  }

  include(other: EvidenceCounts) {
    for (const [mode, amount] of other.counts) this.increment(mode, amount);
    this.unchecked += other.unchecked;
  }

  get status() {
    return (
      severity.find((mode) => this.counts.has(mode)) ??
      (this.unchecked === 0 && this.counts.has(Outcome.Matched)
        ? Outcome.Matched
        : undefined)
    );
  }

  get description() {
    const labels = {
      [Outcome.Files]: ["unmatched file", "unmatched files"],
      [Outcome.Symbols]: ["unmatched symbol", "unmatched symbols"],
      [Outcome.Unverified]: ["unverified", "unverified"],
      [Outcome.Omitted]: ["omitted", "omitted"],
    };
    const details = [];
    for (const mode of severity) {
      const n = this.counts.get(mode);
      if (n) details.push(`${n} ${labels[mode][n === 1 ? 0 : 1]}`);
    }
    if (this.unchecked) details.push(`${this.unchecked} unchecked`);
    return (
      details.join(", ") || `${this.counts.get(Outcome.Matched) ?? 0} matched`
    );
  }

  get failed() {
    return this.counts.has(Outcome.Files) || this.counts.has(Outcome.Symbols);
  }
}

export function evidenceIndex(files: Map<string, FileView>, outside: Notice[]) {
  const total = new EvidenceCounts();
  const markers = new Map<string, EvidenceCounts>();
  const symbols = new Map<string, EvidenceCounts>();
  function attach(path: string, facts: EvidenceCounts) {
    const previous = markers.get(path);
    if (previous) previous.include(facts);
    else {
      const counts = new EvidenceCounts();
      counts.include(facts);
      markers.set(path, counts);
    }
  }
  function place(path: string, facts: EvidenceCounts) {
    total.include(facts);
    attach(path, facts);
    for (let i = path.indexOf("/"); i >= 0; i = path.indexOf("/", i + 1))
      attach(path.slice(0, i + 1), facts);
  }
  for (const file of files.values()) {
    const facts = new EvidenceCounts();
    for (const row of file.requirements) facts.row(row);
    for (const view of file.declarations) {
      const declaration = new EvidenceCounts().row(view);
      for (const member of view.members) declaration.row(member);
      symbols.set(view.key, declaration);
      facts.include(declaration);
    }
    for (const note of file.coverage) facts.note(note);
    place(file.path, facts);
  }
  for (const note of outside) {
    const facts = new EvidenceCounts().note(note);
    place(note.coordinate.path, facts);
    // A scope finding can name the directory itself.
    markers.get(note.coordinate.path + "/")?.include(facts);
  }
  return { counts: total.counts, markers, symbols };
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
