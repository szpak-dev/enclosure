import { Container } from "@mantine/core";
import type { Meta, StoryObj } from "@storybook/react-vite";
import type { Entity, Target } from "@siren-js/client";
import { expect, userEvent, waitFor, within } from "storybook/test";
import { sirenFixtures as fixture } from "../../../stories/SirenFixtures";
import type { CheckResult, Coordinate, Outline } from "./contracts";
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
const workspace = fixture.embeddedEntity(
  ["workspace"],
  ["item"],
  "Workspace",
  { root: "/work/catalog" },
  [fixture.link("/workspace", ["item"], "WorkspaceBinding")],
);
const staging = fixture.embeddedEntity(
  ["workspace"],
  ["item"],
  "Workspace",
  { root: "/work/staging/catalog" },
  [fixture.link("/staging", ["item"], "WorkspaceBinding")],
);
const document = (properties: object) =>
  fixture.entity(["resource"], "Resource", properties, [], [], []);
function loader(design: Outline = outline, comparison: CheckResult = result) {
  return async (target: Target): Promise<Entity> => {
    const href = typeof target === "string" ? target : target.href.toString();
    switch (href) {
      case "/outline":
        return document(design);
      case "/bindings":
        return fixture.entity(
          ["collection"],
          "Workspaces",
          {},
          [],
          [workspace, staging],
          [],
        );
      case "/staging":
      case "/workspace":
        return fixture.entity(["workspace"], "Workspace", {}, [], [], [check]);
      case "/check":
        return document(comparison);
      default:
        throw new Error("Unknown fixture resource.");
    }
  };
}
const meta = {
  title: "Browser/Projects/Conformance",
  component: ProjectConformance,
  decorators: [
    (Story) => (
      <Container fluid p="md">
        <Story />
      </Container>
    ),
  ],
  args: { outlineLink: outlineAction, workspaceLink, onLoad: loader() },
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
    onLoad: loader({ manifest_digest: null, types: [], assertions: [] }),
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
      await canvas.findByText(/accepted design changed during this check/),
    ).toBeVisible();
    await expect(
      canvas.queryByText(/No findings|1 unverified/),
    ).not.toBeInTheDocument();
  },
};
