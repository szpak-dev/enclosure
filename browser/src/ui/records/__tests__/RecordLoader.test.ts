import { RecordSource, AmbiguousRecordEdit } from "../RecordSource";
import { describe, expect, it } from "vitest";
import { sirenFixtures as fixtures } from "../../../../stories/SirenFixtures";
import { recordContract as contract } from "../RecordContract";
import { RecordLoader } from "../RecordLoader";

class ExampleDocuments {
  page(
    content: string,
    offset: number,
    total: number,
    next: string = "",
    revision: string = "example-revision",
  ) {
    return fixtures.entity(
      ["command-result"],
      "Example source",
      {
        record_id: "example-record",
        revision,
        content,
        offset,
        total_characters: total,
        has_more: next !== "",
        next_offset: offset + Array.from(content).length,
      },
      next ? [fixtures.link(next, ["next"], "Next page")] : [],
      [],
      [],
    );
  }
}
const documents = new ExampleDocuments();
const identity = { record_id: "example-record" };

describe("revision-pinned record documents", () => {
  it("reassembles Unicode source using server character offsets", async () => {
    const pages = [
      documents.page("🌍", 0, 3, "/example-next"),
      documents.page("é!", 1, 3),
    ];
    const loader = new RecordLoader(async () => {
      const page = pages.shift();
      if (!page) throw new Error("Unexpected example request");
      return page;
    });
    await expect(
      loader.text("/example-start", "example-revision", identity),
    ).resolves.toBe("🌍é!");
  });

  it.each([
    ["changed revision", documents.page("abc", 0, 3, "", "example-other")],
    ["missing first characters", documents.page("abc", 1, 4)],
    ["truncated final page", documents.page("ab", 0, 3)],
    ["empty continuation", documents.page("", 0, 3, "/example-next")],
  ])("rejects %s before a complete source can be saved", async (_, page) => {
    const loader = new RecordLoader(async () => page);
    await expect(
      loader.text("/example-start", "example-revision", identity),
    ).rejects.toThrow();
  });

  it("rejects a continuation loop instead of loading indefinitely", async () => {
    const loader = new RecordLoader(async () =>
      documents.page("a", 0, 2, "/example-start"),
    );
    await expect(
      loader.text("/example-start", "example-revision", identity),
    ).rejects.toThrow("repeated continuation");
  });

  it("rejects content belonging to a different resource", async () => {
    const loader = new RecordLoader(async () => documents.page("abc", 0, 3));
    await expect(
      loader.text("/example-start", "example-revision", {
        record_id: "example-other",
      }),
    ).rejects.toThrow("changed or returned an incomplete page");
  });
});

describe("preserving record content", () => {
  it.each([
    '{"remove":1,"keep":1.0,"flag":false,"empty":null}',
    '{"keep":1.0,"remove":1,"flag":false,"empty":null}',
    '{"keep":1.0,"flag":false,"empty":null,"remove":1}',
  ])(
    "removes one property without rewriting other JSON values in %s",
    (text) => {
      const source = new RecordSource(text);
      const after = source.read().content;
      delete after.remove;
      const updated = new RecordSource(source.editedField(after, ["remove"]));
      expect(updated.read().content).toEqual(after);
      expect(updated.text(["keep"])).toBe("1.0");
      expect(updated.text(["empty"])).toBe("null");
    },
  );

  it("preserves the parent when removing its only property", () => {
    const source = new RecordSource('{"nested":{"remove":1}}');
    const changed = source.editedField({ nested: {} }, ["nested", "remove"]);
    expect(JSON.parse(changed)).toEqual({ nested: {} });
  });

  it("preserves numeric spelling when inserting, moving and removing array items", () => {
    const source = new RecordSource(
      '{"items":[{"key":"a","other":1.0},{"key":"b","other":2.00}]}',
    );
    const changed = source.editedField(
      { items: [{ key: "b", other: 2 }, { key: "a", other: 1 }, { key: "c" }] },
      ["items"],
    );
    const moved = new RecordSource(changed);
    expect(moved.text(["items", 0, "other"])).toBe("2.00");
    expect(moved.text(["items", 1, "other"])).toBe("1.0");
    const reduced = moved.editedField({ items: [{ key: "a", other: 1 }] }, [
      "items",
    ]);
    expect(new RecordSource(reduced).text(["items", 0, "other"])).toBe("1.0");
  });
  it("refuses ambiguous row removals and injected defaults without changing source", () => {
    const source = new RecordSource('{"items":[{"n":1.0},{"n":1}]}');
    expect(() => source.editedField({ items: [{ n: 1 }] }, ["items"])).toThrow(
      AmbiguousRecordEdit,
    );
    const another = new RecordSource('{"items":[{"n":1.0}]}');
    expect(() =>
      another.editedField({ items: [{ n: 1, extra: "default" }, {}] }, [
        "items",
      ]),
    ).toThrow(AmbiguousRecordEdit);
    expect(another.text(["items", 0, "n"])).toBe("1.0");
  });
  it("presents the exact digits of a number outside editor precision", () => {
    const source = new RecordSource('{"original":9007199254740993}');
    expect(source.display().original).toBe("9007199254740993");
    expect(source.formatted()).toContain("9007199254740993");
  });
  it.each(["9007199254740993", "0.1234567890123456789", "1e-500"])(
    "rejects lossy JSON number %s",
    (number) => {
      expect(() => contract.parseContent('{"example":' + number + "}")).toThrow(
        "cannot be saved exactly",
      );
    },
  );
  it("preserves numeric spelling on a whole-object addition and declines ambiguous replacements", () => {
    const source = new RecordSource('{"bag":{"n":1.0}}');
    const changed = new RecordSource(
      source.editedField({ bag: { n: 1, label: "New" } }, ["bag"]),
    );
    expect(changed.text(["bag", "n"])).toBe("1.0");
    expect(changed.text(["bag", "label"])).toBe('"New"');
    expect(() => source.editedField({ bag: { renamed: 1 } }, ["bag"])).toThrow(
      AmbiguousRecordEdit,
    );
    expect(source.text(["bag", "n"])).toBe("1.0");
  });
  it("keeps nested siblings absent from generated fields", () => {
    const source = {
      example: {
        name: "Example",
        nested: contract.parseContent(
          '{"items":[false,null,0,"9007199254740993"]}',
        ).items,
      },
      other: "Example",
    };
    const changed = new RecordSource(JSON.stringify(source)).editedField(
      { example: { name: "Example changed" } },
      ["example", "name"],
    );
    expect(JSON.parse(changed)).toEqual({
      ...source,
      example: { ...source.example, name: "Example changed" },
    });
    expect(source.example.name).toBe("Example");
  });
  it("uses literal property names and changes only the selected array item", () => {
    const source = new RecordSource(
      '{"example::name":"old","items":[{"name":"old","other":1.0},{"name":"second"}]}',
    );
    const changed = source.editedField(
      {
        items: [
          { name: "new", extra: "default" },
          { name: "second", extra: "default" },
        ],
      },
      ["items", 0, "name"],
    );
    const final = new RecordSource(changed).editedField(
      { "example::name": "new" },
      ["example::name"],
    );
    expect(JSON.parse(final)).toEqual({
      "example::name": "new",
      items: [{ name: "new", other: 1 }, { name: "second" }],
    });
    expect(JSON.stringify(new RecordSource(final).read().payload)).toContain(
      '"other":1.0',
    );
  });
  it("rejects duplicate keys including escaped equivalents", () => {
    expect(() =>
      contract.parseContent('{"example":1,"examp\\u006ce":2}'),
    ).toThrow("Duplicate JSON key");
  });
  it("reads exact saved content even when the editor cannot represent it", () => {
    const source = new RecordSource(
      '{"detail":{"content":{"example":9007199254740993}}}',
    );
    expect(source.text(["detail", "content"])).toBe(
      '{"example":9007199254740993}',
    );
  });
});
