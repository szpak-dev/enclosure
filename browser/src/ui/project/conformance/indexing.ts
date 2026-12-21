import { signatureText, type Signature } from "./languages/signature";
import {
  referenceKey,
  type CheckResult,
  type Finding,
  type Omission,
  type Outline,
} from "./contracts";
import { Signatures } from "./presentation";

export type Notice = Finding | Omission;
export type Row = {
  key: string;
  signature: Signature;
  verified: boolean;
  notices: Notice[];
};
export type ClassView = Row & {
  members: Row[];
  contextOnly?: boolean;
  occurrence?: number;
};
export type FileView = {
  path: string;
  kind: "declared" | "undeclared" | "directory";
  declarations: ClassView[];
  requirements: Row[];
  coverage: Notice[];
  hasSymbols: boolean;
};

class ConformancePaths {
  readonly files = new Map<string, FileView>();

  at(path: string, kind: FileView["kind"]) {
    const existing = this.files.get(path);
    if (existing) return existing;
    const file: FileView = {
      path,
      kind,
      declarations: [],
      requirements: [],
      coverage: [],
      hasSymbols: false,
    };
    this.files.set(path, file);
    return file;
  }

  addCoverage(note: Notice) {
    const directory =
      !("omission" in note) &&
      note.kind === "unverified" &&
      note.reason === "incomplete_inventory" &&
      note.coordinate.facet === "file";
    const { path } = note.coordinate;
    const entry = directory
      ? this.at(path + "/", "directory")
      : this.at(path, "undeclared");
    entry.coverage.push(note);
  }
}

function append<T>(map: Map<string, T[]>, key: string, value: T) {
  const group = map.get(key);
  if (group) group.push(value);
  else map.set(key, [value]);
}

export function indexOutline(outline: Outline, result?: CheckResult) {
  const signatures = new Signatures(outline.types);
  const notices = new Map<string, Notice[]>();
  const coverage: Notice[] = [];
  const verified = new Set(result?.verified.map(referenceKey));
  const paths = new ConformancePaths();
  const members = new Map<string, Row[]>();
  for (const note of [
    ...(result?.notices ?? []),
    ...(result?.omissions ?? []),
  ]) {
    const ref = note.assertion_reference;
    if (ref.kind === "coverage") coverage.push(note);
    else append(notices, referenceKey(ref), note);
  }
  for (const { assertion, coordinate, language } of outline.assertions) {
    const key = referenceKey(
      assertion.kind === "method"
        ? {
            kind: "method",
            owner: assertion.owner,
            position: assertion.operation.position,
          }
        : assertion,
    );
    const row = {
      key,
      signature: signatures.format(assertion, language),
      verified: verified.has(key),
      notices: notices.get(key) ?? [],
    };
    const file = paths.at(coordinate.path, "declared");
    switch (assertion.kind) {
      case "file":
        file.requirements.push(row);
        break;
      case "class":
        file.hasSymbols = true;
        file.declarations.push({
          ...row,
          signature: signatures.owners(coordinate.owners),
          members: [],
        });
        break;
      default:
        append(members, referenceKey(assertion.owner), row);
    }
  }
  for (const file of paths.files.values()) {
    const names = new Map<string, ClassView[]>();
    for (const view of file.declarations) {
      view.members = members.get(view.key) ?? [];
      append(names, signatureText(view.signature), view);
    }
    for (const group of names.values())
      if (group.length > 1)
        group.forEach((view, index) => {
          view.occurrence = index + 1;
        });
  }
  for (const note of coverage) paths.addCoverage(note);
  return { files: paths.files, signatures };
}

type FileNode = { label: string; value: string; children?: FileNode[] };
const alphabetical = new Intl.Collator("en", {
  numeric: true,
  sensitivity: "accent",
});
export function fileTree(files: Iterable<FileView>): FileNode[] {
  const roots: FileNode[] = [];
  const directories = new Map<string, FileNode[]>();
  for (const { path, kind } of files) {
    let children = roots;
    let prefix = "";
    const parts = path.split("/");
    for (const directory of parts.slice(0, -1)) {
      prefix += directory + "/";
      let branch = directories.get(prefix);
      if (!branch) {
        branch = [];
        children.push({ label: directory, value: prefix, children: branch });
        directories.set(prefix, branch);
      }
      children = branch;
    }
    if (kind !== "directory")
      children.push({ label: parts[parts.length - 1]!, value: path });
  }
  for (const siblings of [roots, ...directories.values()]) {
    siblings.sort(
      (a, b) =>
        Number(!!b.children) - Number(!!a.children) ||
        alphabetical.compare(a.label, b.label) ||
        a.label.localeCompare(b.label, "en"),
    );
  }
  return roots;
}
