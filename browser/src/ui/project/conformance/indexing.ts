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
  declarations: ClassView[];
  requirements: Row[];
  coverage: Notice[];
  hasSymbols: boolean;
};

function append<T>(map: Map<string, T[]>, key: string, value: T) {
  const group = map.get(key);
  if (group) group.push(value);
  else map.set(key, [value]);
}

export function indexOutline(outline: Outline, result?: CheckResult) {
  const signatures = new Signatures(outline.types);
  const notices = new Map<string, Notice[]>();
  const coverage: Notice[] = [];
  const outside: Notice[] = [];
  const verified = new Set(result?.verified.map(referenceKey));
  const files = new Map<string, FileView>();
  const members = new Map<string, Row[]>();
  const fileAt = (path: string) => {
    const file = files.get(path) ?? {
      path,
      declarations: [],
      requirements: [],
      coverage: [],
      hasSymbols: false,
    };
    files.set(path, file);
    return file;
  };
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
    const file = fileAt(coordinate.path);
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
  for (const file of files.values()) {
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
  for (const note of coverage) {
    const file = files.get(note.coordinate.path);
    if (file) file.coverage.push(note);
    else outside.push(note);
  }
  return { files, signatures, outside };
}

type FileNode = { label: string; value: string; children?: FileNode[] };
const alphabetical = new Intl.Collator("en", {
  numeric: true,
  sensitivity: "accent",
});
export function fileTree(paths: Iterable<string>): FileNode[] {
  const roots: FileNode[] = [];
  const directories = new Map<string, FileNode[]>();
  for (const path of paths) {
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
