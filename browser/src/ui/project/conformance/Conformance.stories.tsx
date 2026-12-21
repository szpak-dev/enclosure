import { useState } from "react";
import { Button, Container } from "@mantine/core";
import type { Meta, StoryObj } from "@storybook/react-vite";
import type { Entity, Target } from "@siren-js/client";
import { expect, userEvent, waitFor, within } from "storybook/test";
import { sirenFixtures as fixture } from "../../../stories/SirenFixtures";
import { acceptedDiagramAction, acceptedCoverageAction } from "./AcceptedView";
import type { CheckResult, Coordinate, Outline, Reference } from "./contracts";
import { ProjectConformance } from "./ProjectConformance";

const source = "src/catalog.ts";
const emptyFile = "src/archive.ts";
const file = {
  kind: "file",
  unit_key: "domain",
  diagram_id: "tree",
  element_id: "catalog",
  path: source,
} as const;
const owner = {
  kind: "class",
  unit_key: "domain",
  diagram_id: "design",
  element_id: "catalog",
} as const;
const property = { kind: "property", owner, name: "title" } as const;
const coord: Coordinate = {
  path: source,
  owners: ["Catalog"],
  facet: "property_type",
  member: { kind: "NamedMemberCoordinate", name: "title" },
};
const identity = { namespace: "core", key: "String" };
const type = {
  kind: "asserted",
  reference: { declaration: identity, arguments: [] },
} as const;
const outline: Outline = {
  publication_id: "publication",
  manifest_digest: "accepted",
  types: [{ name: "String", identity }],
  assertions: [
    ...["VERSION", "tools/build.ts", "about.md"].map((path) => ({
      assertion: { ...file, element_id: path, path },
      language: null,
      coordinate: { ...coord, path, facet: "file" },
    })),
    {
      assertion: file,
      language: null,
      coordinate: { ...coord, facet: "file" },
    },
    {
      assertion: { ...file, element_id: "archive", path: emptyFile },
      language: null,
      coordinate: { ...coord, path: emptyFile, facet: "file" },
    },
    {
      assertion: { ...owner, name: "Catalog" },
      language: "typescript",
      coordinate: { ...coord, facet: "declaration_name" },
    },
    {
      assertion: {
        ...property,
        type: { ...type, reference: { ...type.reference, arguments: [] } },
      },
      language: "typescript",
      coordinate: coord,
    },
    {
      assertion: {
        kind: "method",
        owner,
        operation: {
          name: "refresh",
          position: 0,
          parameters: [
            {
              name: "entry",
              type: {
                kind: "asserted",
                reference: { declaration: identity, arguments: [] },
              },
            },
          ],
          result: { kind: "no_value" },
        },
      },
      language: "typescript",
      coordinate: { ...coord, facet: "operation_name" },
    },
  ],
};
const result: CheckResult = {
  checked_at: "2026-01-15T12:00:00Z",
  revision: "report",
  manifest_digest: "accepted",
  omissions: [],
  verified: [owner, file, { kind: "method", owner, position: 0 }],
  notices: [
    {
      kind: "unverified",
      assertion_reference: property,
      coordinate: coord,
      detail: "The source inventory has no type annotation for title.",
      reason: "type_not_observed",
      differences: [],
    },
  ],
};
const outlineAction = fixture.action(
  "get_project_conformance_outline",
  "Expected structure",
  "/outline",
  "GET",
  [],
);
const workspaceLink = fixture.link(
  "/bindings",
  ["collection"],
  "WorkspaceBinding",
);
const check = fixture.action(
  "check_workspace_conformance",
  "Check workspace",
  "/check",
  "GET",
  [],
);
const history = fixture.action(
  "read_architecture_health_findings",
  "Read previous findings",
  "/findings",
  "GET",
  [],
);
const locations = [
  { path: "/workspace", root: "/work/catalog" },
  { path: "/staging", root: "/work/staging/catalog" },
];
function workspaceOptions(active: string | null) {
  return locations.map(({ root, path }) =>
    fixture.embeddedEntity(
      ["workspace"],
      ["item"],
      "Workspace",
      { root, active: path === active },
      [fixture.link(path, ["item"], "WorkspaceBinding")],
    ),
  );
}
const document = (properties: object) =>
  fixture.entity(["resource"], "Resource", properties, [], [], []);
const savedChecks = new Map<string, CheckResult>();
function loader(
  design: Outline = outline,
  comparison: CheckResult = result,
  initialActive: string | null = "/workspace",
) {
  let active = initialActive;
  return async (target: Target): Promise<Entity> => {
    const href = typeof target === "string" ? target : target.href.toString();
    if (new URL(href, window.location.origin).pathname === "/findings")
      return document({});
    switch (href) {
      case "/outline":
        return document(design);
      case "/bindings":
        return fixture.entity(
          ["collection"],
          "Workspaces",
          {},
          [],
          workspaceOptions(active),
          [],
        );
      case "/staging":
      case "/workspace":
        return fixture.entity(
          ["workspace"],
          "Workspace",
          {},
          [],
          [],
          [
            href === "/staging"
              ? fixture.action(
                  check.name,
                  "Check workspace",
                  "/stage-check",
                  "GET",
                  [],
                )
              : check,
            fixture.action(
              "get_latest_workspace_check",
              "Last check",
              href === "/workspace" ? "/latest" : "/stage-latest",
              "GET",
              [],
            ),
            history,
          ],
        );
      case "/stage-latest":
      case "/latest":
        return document({ completed: savedChecks.get(href) ?? null });
      case "/stage-check":
      case "/check":
        active = href === "/check" ? "/workspace" : "/staging";
        savedChecks.set(
          href === "/check" ? "/latest" : "/stage-latest",
          comparison,
        );
        return document(comparison);
      default:
        throw new Error("Unknown fixture resource.");
    }
  };
}
const meta = {
  title: "Browser/Projects/Conformance",
  component: ProjectConformance,
  beforeEach() {
    savedChecks.clear();
  },
  decorators: [
    (Story) => (
      <Container fluid p="md">
        <Story />
      </Container>
    ),
  ],
  args: {
    outlineLink: outlineAction,
    workspaceLink,
    onLoad: loader(),
    diagramAction: fixture.action(
      acceptedDiagramAction,
      "Accepted diagram",
      "/archived-diagram",
      "GET",
      [],
    ),
    coverageAction: fixture.action(
      acceptedCoverageAction,
      "Coverage",
      "/accepted-coverage",
      "GET",
      [],
    ),
  },
} satisfies Meta<typeof ProjectConformance>;
export default meta;
type Story = StoryObj<typeof meta>;
export const Browse: Story = {
  play: async ({ canvasElement }) => {
    const canvas = within(canvasElement);
    await expect(
      await canvas.findByText("No symbols declared in this file."),
    ).toBeVisible();
    const tree = canvas.getByRole("tree");
    const rootItems = Array.from(tree.children).map((item) =>
      item.getAttribute("data-value"),
    );
    await expect(rootItems).toEqual(["src/", "tools/", "about.md", "VERSION"]);
    const selector = canvas.getByRole("combobox", { name: "Workspace" });
    const check = canvas.getByRole("button", { name: "Check workspace" });
    await expect(
      Math.abs(
        selector.getBoundingClientRect().top -
          check.getBoundingClientRect().top,
      ),
    ).toBeLessThan(3);
    await userEvent.click(canvas.getByText("catalog.ts"));
    const code = canvas.getByText("refresh").closest("code")!;
    await expect(code).toHaveTextContent("refresh(entry: String): void");
    await expect(canvas.queryByText(source)).not.toBeInTheDocument();
    await userEvent.click(
      canvas.getByRole("button", { name: "Check workspace" }),
    );
    await expect(await canvas.findByText("1 unverified")).toBeVisible();
    await userEvent.click(
      canvas.getByRole("button", { name: /title.*String.*Unverified/ }),
    );
    await waitFor(() =>
      expect(
        canvas.getByText(
          "The source inventory has no type annotation for title.",
        ),
      ).toBeVisible(),
    );
  },
};
export const Narrow: Story = {
  ...Browse,
  globals: { viewport: { value: "mobile1", isRotated: false } },
};
export const Keyboard: Story = {
  play: async ({ canvasElement }) => {
    const canvas = within(canvasElement);
    const target = await canvas.findByRole("treeitem", { name: "catalog.ts" });
    target.focus();
    await userEvent.keyboard("{Enter}");
    await expect(
      canvas.getByRole("heading", { name: "Catalog" }),
    ).toBeVisible();
  },
};
export const Empty: Story = {
  args: {
    onLoad: loader({
      publication_id: null,
      manifest_digest: null,
      types: [],
      assertions: [],
    }),
  },
  play: async ({ canvasElement }) => {
    await expect(
      await within(canvasElement).findByText(
        "No accepted architecture contract.",
      ),
    ).toBeVisible();
  },
};
export const Loading: Story = {
  args: { onLoad: () => new Promise<Entity>(() => {}) },
};
export const Unavailable: Story = {
  args: {
    onLoad: async () => {
      throw new Error("The project could not be loaded.");
    },
  },
};
export const ChangedDesign: Story = {
  args: { onLoad: loader(outline, { ...result, manifest_digest: "other" }) },
  play: async ({ canvasElement }) => {
    const canvas = within(canvasElement);
    await userEvent.click(
      await canvas.findByRole("button", { name: "Check workspace" }),
    );
    await expect(
      await canvas.findByText(
        /accepted design (has changed|changed during this check)/,
      ),
    ).toBeVisible();
    await expect(
      canvas.queryByText(/No findings|1 unverified/),
    ).not.toBeInTheDocument();
  },
};

const secondOwner = { ...owner, diagram_id: "second view" };
const repeated: Outline = {
  ...outline,
  assertions: [
    ...outline.assertions,
    {
      assertion: { ...secondOwner, name: "Catalog" },
      language: "typescript",
      coordinate: coord,
    },
    {
      assertion: {
        ...property,
        owner: secondOwner,
        type: { kind: "not_asserted" },
      },
      language: "typescript",
      coordinate: coord,
    },
  ],
};
const archivedFile = { ...file, element_id: "archive" };
const scope = { kind: "coverage", unit_key: "domain" } as const;
const op = { kind: "method", owner, position: 0 } as const;
function finding(
  kind: CheckResult["notices"][number]["kind"],
  reference: Reference,
  coordinate: Coordinate,
) {
  return {
    kind,
    assertion_reference: reference,
    coordinate,
    reason: null,
    detail: null,
    differences: [],
  };
}
const mixed: CheckResult = {
  ...result,
  verified: [file, owner, op, property, secondOwner],
  notices: [
    ...result.notices,
    finding("missing", archivedFile, {
      ...coord,
      path: emptyFile,
      facet: "file",
    }),
    finding("mismatched", { ...property, owner: secondOwner }, coord),
    finding("unexpected", scope, {
      ...coord,
      path: "tools/extra.ts",
      facet: "file",
      owners: [],
    }),
    finding("unexpected", scope, { ...coord, owners: ["Legacy"] }),
  ],
  omissions: [
    {
      assertion_reference: op,
      coordinate: coord,
      omission: { reason: "Return intentionally omitted." },
    },
  ],
};
async function selectOutcome(element: HTMLElement, label: string) {
  const view = within(element);
  await userEvent.click(
    view.getByRole("button", { name: /Filter conformance/ }),
  );
  await userEvent.click(
    await within(element.ownerDocument.body).findByRole("menuitem", {
      name: new RegExp("^" + label + "\\s*\\d+$"),
    }),
  );
}
async function runCheck(element: HTMLElement) {
  const view = within(element);
  await userEvent.click(
    await view.findByRole("button", { name: "Check workspace" }),
  );
  await view.findByRole("button", { name: "Check again" });
}
const mixedArgs = { onLoad: loader(repeated, mixed) };
export const FileFindings: Story = {
  args: mixedArgs,
  play: async ({ canvasElement }) => {
    const view = within(canvasElement);
    await expect(
      view.queryByRole("button", { name: /Filter conformance/ }),
    ).not.toBeInTheDocument();
    await runCheck(canvasElement);
    await selectOutcome(canvasElement, "Unmatched files");
    const tree = within(view.getByRole("tree", { name: "Conformance files" }));
    await expect(
      view.queryByText(/Findings outside declared files/),
    ).not.toBeInTheDocument();
    const extra = tree.getByRole("treeitem", {
      name: /^extra\.ts.*Undeclared file/i,
    });
    await expect(extra).toBeVisible();
    await expect(getComputedStyle(tree.getByText("extra.ts")).color).not.toBe(
      getComputedStyle(tree.getByText("archive.ts")).color,
    );
    extra.focus();
    await userEvent.keyboard("{Enter}");
    await expect(extra).toHaveAttribute("aria-selected", "true");
    await expect(
      view.getByRole("link", { name: "Open coverage unit" }),
    ).toHaveAttribute(
      "href",
      "#/accepted-coverage?publication_id=publication&unit_key=domain",
    );
    await expect(view.queryByText("catalog.ts")).not.toBeInTheDocument();
    await userEvent.click(tree.getByText("archive.ts"));
    await expect(
      view.getByRole("button", { name: /File Missing/i }),
    ).toHaveAttribute("aria-expanded", "true");
    await expect(
      await view.findByRole("link", { name: "Open TreeView" }),
    ).toHaveAttribute(
      "href",
      "#/archived-diagram?publication_id=publication&unit_key=domain&diagram_id=tree",
    );
    await expect(
      view.getByRole("link", { name: "Open TreeView" }),
    ).toHaveAttribute("target", "_blank");
    await userEvent.click(view.getByText("src"));
    await expect(
      within(view.getByText("src").parentElement!).getByRole("img", {
        name: /1 unmatched file, 2 unmatched symbols, 1 unverified, 1 omitted/,
      }),
    ).toBeVisible();
  },
};
export const SymbolFindings: Story = {
  args: mixedArgs,
  play: async ({ canvasElement }) => {
    const view = within(canvasElement);
    await runCheck(canvasElement);
    await selectOutcome(canvasElement, "Unmatched symbols");
    await expect(view.getByText("View 2")).toBeVisible();
    await expect(view.queryByText("View 1")).not.toBeInTheDocument();
    await expect(view.getByText("Legacy")).toBeVisible();
    await expect(
      view.getByRole("button", { name: /title.*Mismatched/ }),
    ).toHaveAttribute("aria-expanded", "true");
    await expect(
      await view.findByRole("link", { name: "Open ClassDiagram" }),
    ).toHaveAttribute(
      "href",
      "#/archived-diagram?publication_id=publication&unit_key=domain&diagram_id=second+view",
    );
  },
};
export const MixedEvidence: Story = {
  args: mixedArgs,
  play: async ({ canvasElement }) => {
    const view = within(canvasElement);
    await runCheck(canvasElement);
    await selectOutcome(canvasElement, "Matched");
    await expect(view.getByText("File matched")).toBeVisible();
    await expect(view.queryByText("title")).not.toBeInTheDocument();
    await expect(view.queryByText("refresh")).not.toBeInTheDocument();
    await expect(view.queryByText("VERSION")).not.toBeInTheDocument();
    await selectOutcome(canvasElement, "Unverified");
    await userEvent.click(
      view.getByRole("button", { name: /title.*Unverified/ }),
    );
    await waitFor(() =>
      expect(
        view.getByText(/source inventory has no type annotation/),
      ).toBeVisible(),
    );
    await selectOutcome(canvasElement, "Omitted");
    await userEvent.click(
      view.getByRole("button", { name: /refresh.*Omitted/ }),
    );
    await waitFor(() =>
      expect(view.getByText(/Return intentionally omitted/)).toBeVisible(),
    );
    await selectOutcome(canvasElement, "All");
    await expect(view.getByText("VERSION")).toBeVisible();
    await userEvent.click(view.getByRole("combobox", { name: "Workspace" }));
    await userEvent.click(
      await within(canvasElement.ownerDocument.body).findByRole("option", {
        name: "/work/staging/catalog",
      }),
    );
    await expect(
      view.queryByRole("button", { name: /Filter conformance/ }),
    ).not.toBeInTheDocument();
    await expect(view.queryByText(/4 failed/)).not.toBeInTheDocument();
    await userEvent.click(view.getByRole("combobox", { name: "Workspace" }));
    await userEvent.click(
      await within(canvasElement.ownerDocument.body).findByRole("option", {
        name: "/work/catalog · Active",
      }),
    );
    await expect(await view.findByText(/4 failed/)).toBeVisible();
    await expect(view.getByText(/Last checked/)).toBeVisible();
  },
};
export const NarrowFindings: Story = {
  ...SymbolFindings,
  globals: { viewport: { value: "mobile1", isRotated: false } },
};
export const EmptyFilterAndKeyboard: Story = {
  play: async ({ canvasElement }) => {
    const view = within(canvasElement);
    await runCheck(canvasElement);
    const button = view.getByRole("button", { name: /Filter conformance/ });
    button.focus();
    await userEvent.keyboard("{Enter}");
    const menu = within(canvasElement.ownerDocument.body);
    const item = await menu.findByRole("menuitem", {
      name: /^Unmatched files\s*0$/,
    });
    item.focus();
    await userEvent.keyboard("{Enter}");
    await expect(view.getByText("No results for this filter.")).toBeVisible();
    await selectOutcome(canvasElement, "All");
    await expect(view.getByRole("tree")).toBeVisible();
  },
};
export const CheckFailure: Story = {
  args: {
    onLoad: async (target) => {
      if (
        target === "/check" ||
        (typeof target !== "string" && target.href.toString() === "/check")
      )
        throw new Error("Workspace unavailable.");
      return loader()(target);
    },
  },
  play: async ({ canvasElement }) => {
    const view = within(canvasElement);
    await userEvent.click(
      await view.findByRole("button", { name: "Check workspace" }),
    );
    await expect(await view.findByText("Workspace unavailable.")).toBeVisible();
    await expect(
      view.queryByRole("button", { name: /Filter conformance/ }),
    ).not.toBeInTheDocument();
  },
};

export const OnlyOutsideDeclaredFiles: Story = {
  args: {
    onLoad: loader(
      { ...outline, assertions: [] },
      {
        ...result,
        verified: [],
        notices: [
          finding("unexpected", scope, {
            ...coord,
            path: "example/new.ts",
            owners: [],
            facet: "file",
          }),
          finding("unexpected", scope, {
            ...coord,
            path: "example/new.ts",
            owners: ["ExampleSymbol"],
            facet: "declaration_name",
          }),
          {
            ...finding("unverified", scope, {
              ...coord,
              path: "example",
              owners: [],
              facet: "file",
            }),
            reason: "incomplete_inventory",
            detail: "Traversal pruned a directory.",
          },
        ],
      },
    ),
  },
  play: async ({ canvasElement }) => {
    const view = within(canvasElement);
    await runCheck(canvasElement);
    const tree = within(view.getByRole("tree"));
    await expect(tree.getByText("new.ts")).toBeVisible();
    await expect(view.getByText("ExampleSymbol")).toBeVisible();
    await expect(
      tree.getByRole("img", {
        name: "1 unmatched file, 1 unmatched symbol, 1 unverified",
      }),
    ).toBeVisible();
    await userEvent.click(tree.getByText("example"));
    await expect(view.getByText("Traversal pruned a directory.")).toBeVisible();
    await selectOutcome(canvasElement, "Unmatched symbols");
    await expect(view.getByText("ExampleSymbol")).toBeVisible();
    await selectOutcome(canvasElement, "Unmatched files");
    await expect(view.getByText("new.ts")).toBeVisible();
    await expect(view.queryByText("ExampleSymbol")).not.toBeInTheDocument();
    await expect(
      view.queryByText("No results for this filter."),
    ).not.toBeInTheDocument();
  },
};
export const CleanCheck: Story = {
  args: {
    onLoad: loader(
      {
        ...outline,
        assertions: outline.assertions.filter(
          (item) => item.assertion === file,
        ),
      },
      { ...result, verified: [file], notices: [] },
    ),
  },
  play: async ({ canvasElement }) => {
    const view = within(canvasElement);
    await runCheck(canvasElement);
    await expect(view.getByText("No findings")).toBeVisible();
    await selectOutcome(canvasElement, "Matched");
    await expect(view.getByText("File matched")).toBeVisible();
    await expect(
      within(view.getByText("catalog.ts").parentElement!).getByRole("img", {
        name: "1 matched",
      }),
    ).toBeVisible();
  },
};

export const RestoredAfterSourceChange: Story = {
  args: {
    onLoad: async (target) => {
      const href = typeof target === "string" ? target : target.href.toString();
      if (href === "/latest") return document({ completed: result });
      if (new URL(href, window.location.origin).pathname === "/findings")
        throw new Error("Conformance source changed.");
      if (href === "/check")
        return document({ ...result, checked_at: "2026-01-16T13:00:00Z" });
      return loader()(target);
    },
  },
  play: async ({ canvasElement }) => {
    const view = within(canvasElement);
    await expect(await view.findByText("1 unverified")).toBeVisible();
    await expect(view.getByText(/Last checked/)).toHaveAttribute(
      "datetime",
      result.checked_at,
    );
    await expect(
      await view.findByText(/Conformance source changed/),
    ).toBeVisible();
    await userEvent.click(view.getByRole("button", { name: "Check again" }));
    await waitFor(() =>
      expect(
        view.queryByText(/Conformance source changed/),
      ).not.toBeInTheDocument(),
    );
    await expect(view.getByText(/Last checked/)).toHaveAttribute(
      "datetime",
      "2026-01-16T13:00:00Z",
    );
  },
};

export const StatusMarkers: Story = {
  args: mixedArgs,
  play: async ({ canvasElement }) => {
    const view = within(canvasElement);
    await runCheck(canvasElement);
    const folder = view
      .getByText("src")
      .closest('[role="treeitem"]') as HTMLElement;
    await userEvent.click(view.getByText("src"));
    folder.focus();
    await userEvent.keyboard("{ArrowDown}{ArrowUp}");
    const details =
      "1 unmatched file, 2 unmatched symbols, 1 unverified, 1 omitted";
    const tip = await within(canvasElement.ownerDocument.body).findByRole(
      "tooltip",
    );
    await expect(tip).toHaveTextContent(details);
    await expect(
      within(folder).getByRole("img", { name: details }),
    ).toBeVisible();
    await userEvent.click(view.getByText("src"));
    await userEvent.click(view.getByText("catalog.ts"));
    const symbols = within(view.getByLabelText("Expected symbols"));
    const failed = symbols.getByRole("button", { name: /title.*Mismatched/ });
    await expect(failed).toHaveAttribute("aria-expanded", "true");
    const markers = [
      within(failed).getByRole("img"),
      within(
        symbols.getByRole("button", { name: /title.*Unverified/ }),
      ).getByRole("img"),
      within(
        symbols.getByRole("button", { name: /refresh.*Omitted/ }),
      ).getByRole("img"),
    ];
    await expect(
      new Set(markers.map((item) => getComputedStyle(item).color)).size,
    ).toBe(3);
    const unchecked = view.getByText("VERSION").parentElement!;
    await expect(within(unchecked).queryByRole("img")).not.toBeInTheDocument();
  },
};

export const LastCheckedWorkspace: Story = {
  render: function Example(args) {
    const [onLoad] = useState(() => loader(outline, result, "/staging"));
    const [open, setOpen] = useState(true);
    return (
      <>
        <Button onClick={() => setOpen(!open)}>
          {open ? "Leave view" : "Return to view"}
        </Button>
        {open && <ProjectConformance {...args} onLoad={onLoad} />}
      </>
    );
  },
  play: async ({ canvasElement }) => {
    const view = within(canvasElement);
    const selector = () => view.getByRole("combobox", { name: "Workspace" });
    await expect(
      await view.findByRole("combobox", { name: "Workspace" }),
    ).toHaveValue("/work/staging/catalog · Active");
    await userEvent.click(selector());
    await userEvent.click(
      await within(canvasElement.ownerDocument.body).findByRole("option", {
        name: "/work/catalog",
      }),
    );
    await userEvent.click(view.getByRole("button", { name: "Leave view" }));
    await userEvent.click(view.getByRole("button", { name: "Return to view" }));
    await expect(
      await view.findByRole("combobox", { name: "Workspace" }),
    ).toHaveValue("/work/staging/catalog · Active");
    await userEvent.click(selector());
    await userEvent.click(
      await within(canvasElement.ownerDocument.body).findByRole("option", {
        name: "/work/catalog",
      }),
    );
    await runCheck(canvasElement);
    await waitFor(() =>
      expect(selector()).toHaveValue("/work/catalog · Active"),
    );
    await userEvent.click(selector());
    await expect(
      await within(canvasElement.ownerDocument.body).findByRole("option", {
        name: "/work/staging/catalog",
      }),
    ).toBeVisible();
  },
};
export const NoActiveWorkspace: Story = {
  render: function Example(args) {
    const [onLoad] = useState(() => loader(outline, result, null));
    return <ProjectConformance {...args} onLoad={onLoad} />;
  },
  play: async ({ canvasElement }) => {
    const view = within(canvasElement);
    await expect(
      await view.findByRole("combobox", { name: "Workspace" }),
    ).toHaveValue("");
    await expect(
      view.getByRole("button", { name: "Check workspace" }),
    ).toBeDisabled();
  },
};
