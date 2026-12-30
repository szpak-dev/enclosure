import {
  applyEdits,
  findNodeAtLocation,
  format,
  modify,
  parseTree,
  type JSONPath,
  type Node,
  type ParseError,
} from "jsonc-parser";
import type { JsonObject, JsonValue } from "./RecordContract";

type RecordValue<T extends JsonValue = JsonValue> = { content: T; payload: T };

export class AmbiguousArrayEdit extends Error {}

export class RecordSource {
  private readonly root: Node;
  private readonly formatting = { insertSpaces: true, tabSize: 2 };
  constructor(private readonly source: string) {
    const errors: ParseError[] = [];
    const root = parseTree(source, errors, { disallowComments: true });
    if (!root || errors.length || root.type !== "object")
      throw new SyntaxError("Enter a valid JSON object.");
    this.root = root;
  }

  formatted(): string {
    return applyEdits(
      this.source,
      format(this.source, undefined, this.formatting),
    );
  }

  text(path: JSONPath): string {
    const node = findNodeAtLocation(this.root, path);
    if (!node) throw new Error("Missing saved record content.");
    return this.source.slice(node.offset, node.offset + node.length);
  }

  display(): JsonObject {
    return this.object(this.root, true).content;
  }

  editedField(after: JsonObject, path: JSONPath): string {
    if (!path.length) throw new Error("Use JSON to edit this field safely.");
    let value: JsonValue | undefined = after;
    for (const key of path) {
      if (!value || typeof value !== "object" || !Object.hasOwn(value, key)) {
        value = undefined;
        break;
      }
      value = Array.isArray(value) ? value[Number(key)] : value[key];
    }
    const previous = findNodeAtLocation(this.root, path);
    if (previous?.type === "array" && Array.isArray(value)) {
      const originals = previous.children ?? [];
      const tokens = new Map<string, string[]>();
      for (const item of originals) {
        const key = JSON.stringify(this.value(item, false).content);
        const source = this.source.slice(
          item.offset,
          item.offset + item.length,
        );
        const group = tokens.get(key) ?? [];
        if (group.length && group[0] !== source) throw new AmbiguousArrayEdit();
        group.push(source);
        tokens.set(key, group);
      }
      let matched = 0;
      const items = Array.from(value, (item) => {
        const key = JSON.stringify(item ?? null);
        const saved = tokens.get(key)?.pop();
        if (saved === undefined) return key;
        matched++;
        return saved;
      });
      if (matched < Math.min(value.length, originals.length))
        throw new AmbiguousArrayEdit();
      const next =
        this.source.slice(0, previous.offset) +
        "[" +
        items.join(",") +
        "]" +
        this.source.slice(previous.offset + previous.length);
      return new RecordSource(next).formatted();
    }
    return applyEdits(
      this.source,
      modify(this.source, path, value, { formattingOptions: this.formatting }),
    );
  }

  read(): RecordValue<JsonObject> {
    return this.object(this.root, false);
  }

  private object(node: Node, display: boolean): RecordValue<JsonObject> {
    const entries = new Map<string, RecordValue>();
    for (const property of node.children ?? []) {
      const [key, value] = property.children ?? [];
      if (typeof key?.value !== "string" || !value)
        throw new SyntaxError("Invalid property.");
      if (entries.has(key.value))
        throw new Error("Duplicate JSON key “" + key.value + "”.");
      entries.set(key.value, this.value(value, display));
    }
    return {
      content: Object.fromEntries(
        [...entries].map(([key, v]) => [key, v.content]),
      ),
      payload: Object.fromEntries(
        [...entries].map(([key, v]) => [key, v.payload]),
      ),
    };
  }

  private value(node: Node, display: boolean): RecordValue {
    if (node.type === "object") return this.object(node, display);
    if (node.type === "array") {
      const items = (node.children ?? []).map((item) =>
        this.value(item, display),
      );
      return {
        content: items.map((item) => item.content),
        payload: items.map((item) => item.payload),
      };
    }
    if (node.type !== "number")
      return { content: node.value, payload: node.value };
    const token = this.source.slice(node.offset, node.offset + node.length);
    if (display) return { content: token, payload: token };
    const number = Number(token);
    if (
      !Number.isFinite(number) ||
      Object.is(number, -0) ||
      (Number.isInteger(number) && !Number.isSafeInteger(number)) ||
      this.decimal(token) !== this.decimal(String(number))
    ) {
      throw new Error(
        "A number cannot be saved exactly in this editor. The original source is unchanged.",
      );
    }
    if (token !== String(number)) {
      const json: JSON & { rawJSON?: (source: string) => JsonObject } = JSON;
      if (!json.rawJSON)
        throw new Error(
          "This browser cannot preserve the original numeric format.",
        );
      return { content: number, payload: json.rawJSON(token) };
    }
    return { content: number, payload: number };
  }
  private decimal(value: string): string {
    const [digits = "", exponent = "0"] = value.toLowerCase().split("e");
    const [whole = "", fraction = ""] = digits.split(".");
    const raw = (whole + fraction).replace(/^-?0*/, "");
    if (!raw) return "0";
    const significant = raw.replace(/0+$/, "");
    return (
      significant +
      "e" +
      (Number(exponent) - fraction.length + raw.length - significant.length)
    );
  }
}
