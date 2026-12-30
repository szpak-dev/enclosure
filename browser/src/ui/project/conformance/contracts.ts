export type Identity = { namespace: string; key: string };
export type TypeRef = { declaration: Identity; arguments: TypeRef[] };
export type TypedName = {
  name: string;
  type: { kind: "asserted"; reference: TypeRef } | { kind: "not_asserted" };
};
export type Operation = {
  name: string;
  position: number;
  parameters: TypedName[];
  result:
    { kind: "value"; type: TypeRef } | { kind: "no_value" | "not_asserted" };
};
type Element = { unit_key: string; diagram_id: string; element_id: string };
type Owner = Element & { kind: "class" };
export type Reference =
  | Owner
  | (Element & { kind: "file" })
  | { kind: "property"; owner: Owner; name: string }
  | { kind: "method"; owner: Owner; position: number }
  | { kind: "coverage"; unit_key: string };
export type Assertion =
  | (Element & { kind: "file"; path: string })
  | (Owner & { name: string })
  | ({ kind: "property"; owner: Owner } & TypedName)
  | { kind: "method"; owner: Owner; operation: Operation };
export type Coordinate = {
  path: string;
  owners: string[];
  facet: string;
  member:
    | { kind: "DeclarationCoordinate" }
    | { kind: "NamedMemberCoordinate"; name: string }
    | { kind: "ParameterCoordinate"; operation: string; position: number };
};
type Fact =
  | { kind: "NameFact"; name: string }
  | { kind: "TypeFact"; reference: TypeRef }
  | { kind: "ParametersFact"; names: string[] }
  | { kind: "ResultFact"; has_value: boolean }
  | { kind: "ExistenceFact"; present: boolean };
export type Finding = {
  kind: "missing" | "mismatched" | "unexpected" | "unverified";
  assertion_reference: Reference;
  coordinate: Coordinate;
  detail?: string;
  reason?: string;
  differences: { coordinate: Coordinate; expected: Fact; observed: Fact }[];
};
export type Omission = {
  assertion_reference: Reference;
  coordinate: Coordinate;
  omission: { reason: string };
};
export type CheckResult = {
  checked_at: string;
  revision: string;
  manifest_digest: string;
  verified: Reference[];
  notices: Finding[];
  omissions: Omission[];
};
export type Outline = {
  publication_id?: string;
  manifest_digest?: string;
  types: { identity: Identity; name: string }[];
  assertions: {
    assertion: Assertion;
    coordinate: Coordinate;
    language?: string;
  }[];
};
export function readOutline(properties: object): Outline {
  const { publication_id, manifest_digest, assertions, types } =
    properties as Outline;
  return {
    ...(publication_id ? { publication_id } : {}),
    ...(manifest_digest ? { manifest_digest } : {}),
    types,
    assertions: assertions.map(({ assertion, coordinate, language }) =>
      language
        ? { assertion, coordinate, language }
        : { assertion, coordinate },
    ),
  };
}

export function readCheck(properties: object): CheckResult {
  const { notices, ...check } = properties as CheckResult;
  return {
    ...check,
    notices: notices.map(({ detail, reason, ...finding }) => ({
      ...finding,
      ...(detail ? { detail } : {}),
      ...(reason ? { reason } : {}),
    })),
  };
}

export function referenceKey(ref: Reference): string {
  switch (ref.kind) {
    case "coverage":
      return JSON.stringify([ref.kind, ref.unit_key]);
    case "file":
    case "class":
      return JSON.stringify([
        ref.kind,
        ref.unit_key,
        ref.diagram_id,
        ref.element_id,
      ]);
    case "property":
      return JSON.stringify([ref.kind, referenceKey(ref.owner), ref.name]);
    case "method":
      return JSON.stringify([ref.kind, referenceKey(ref.owner), ref.position]);
  }
}
