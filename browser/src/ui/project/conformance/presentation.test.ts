import { describe, expect, it } from "vitest";
import type { Assertion, TypeRef } from "./contracts";
import { signatureText } from "./languages/signature";
import { Signatures } from "./presentation";

const item: TypeRef = {
  declaration: { namespace: "store", key: "stock-item" },
  arguments: [],
};
const signatures = new Signatures([
  { identity: item.declaration, name: "Item" },
]);
const operation: Assertion = {
  kind: "method",
  owner: {
    kind: "class",
    unit_key: "stock",
    diagram_id: "catalog",
    element_id: "entry",
  },
  operation: {
    name: "add",
    position: 0,
    parameters: [{ name: "item", type: { kind: "asserted", reference: item } }],
    result: { kind: "no_value" },
  },
};
describe("Expected signatures", () => {
  it.each([
    ["java", "void add(Item item)"],
    ["php", "function add(Item $item): void"],
    ["python", "def add(item: Item) -> None"],
    ["ruby", "def add: (Item item) -> void"],
    ["typescript", "add(item: Item): void"],
    ["unregistered", "add(item: Item): Void"],
  ])("formats the pinned model name in %s", (language, expected) => {
    expect(signatureText(signatures.format(operation, language))).toBe(
      expected,
    );
  });
});
