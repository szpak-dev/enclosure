import { expect, it } from "vitest";
import type { CheckResult, Coordinate, Outline } from "./contracts";
import { indexOutline } from "./indexing";

it("keeps repeated class views independent and keeps coverage-only locations outside the file tree", () => {
  const coordinate: Coordinate = {
    path: "src/stock.rb",
    owners: ["Stock"],
    facet: "property_type",
    member: { kind: "NamedMemberCoordinate", name: "price" },
  };
  const first = {
    kind: "class",
    unit_key: "domain",
    diagram_id: "sales",
    element_id: "stock",
  } as const;
  const second = { ...first, diagram_id: "ledger" };
  const price = { kind: "property", owner: first, name: "price" } as const;
  const outline: Outline = {
    publication_id: "publication",
    manifest_digest: "design",
    types: [],
    assertions: [
      {
        coordinate,
        language: "ruby",
        assertion: { ...price, type: { kind: "not_asserted" } },
      },
      { coordinate, language: "ruby", assertion: { ...first, name: "Stock" } },
      { coordinate, language: "ruby", assertion: { ...second, name: "Stock" } },
      {
        coordinate,
        language: "ruby",
        assertion: { ...price, owner: second, type: { kind: "not_asserted" } },
      },
      {
        coordinate,
        language: null,
        assertion: {
          kind: "file",
          unit_key: "domain",
          diagram_id: "tree",
          element_id: "file",
          path: coordinate.path,
        },
      },
    ],
  };
  const result: CheckResult = {
    checked_at: "2026-01-15T12:00:00Z",
    revision: "report",
    manifest_digest: "design",
    verified: [],
    omissions: [
      {
        assertion_reference: price,
        coordinate,
        omission: { reason: "Type intentionally unspecified." },
      },
    ],
    notices: [
      {
        assertion_reference: { kind: "coverage", unit_key: "domain" },
        coordinate: { ...coordinate, path: "src", facet: "file", owners: [] },
        kind: "unverified",
        reason: "incomplete_inventory",
        detail: "Traversal pruned a directory.",
        differences: [],
      },
    ],
  };
  const { files, outside } = indexOutline(outline, result);
  expect([...files.keys()]).toEqual(["src/stock.rb"]);
  expect(
    files
      .get(coordinate.path)
      ?.declarations.map((view) => view.members[0]?.notices.length),
  ).toEqual([1, 0]);
  expect(outside).toEqual(result.notices);
});
