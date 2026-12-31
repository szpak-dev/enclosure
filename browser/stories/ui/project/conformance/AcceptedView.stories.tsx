import type { Meta, StoryObj } from "@storybook/react-vite";
import { expect, fn, within } from "storybook/test";
import { sirenFixtures as fixture } from "../../../SirenFixtures";
import { SirenEntity } from "../../../../src/ui/siren/SirenEntity";
import { registerProjectRenderers } from "../../../../src/ui/project/registerProjectRenderers";

registerProjectRenderers();
const entity = (properties: object) =>
  fixture.entity(["command-result"], "Accepted view", properties, [], [], []);
const root = entity({});
const meta = {
  title: "Browser/Projects/Conformance/Accepted source",
  component: SirenEntity,
  args: {
    entity: root,
    root,
    onLoad: fn(),
    onRefresh: fn(),
    onSubmit: fn(),
    onFollow: fn(),
  },
} satisfies Meta<typeof SirenEntity>;
export default meta;
type Story = StoryObj<typeof meta>;

function diagram(kind: string, title: string, source: string): Story {
  return {
    args: {
      entity: entity({
        diagram_kind: kind,
        diagram_revision: 3,
        diagram_id: "archived",
        source,
      }),
    },
    play: async ({ canvasElement }) => {
      const view = within(canvasElement);
      await expect(
        view.getByRole("heading", { name: title + " · revision 3" }),
      ).toBeVisible();
      const image = await view.findByRole(
        "img",
        { name: title + " Mermaid preview" },
        { timeout: 15000 },
      );
      await expect(image.querySelector("svg")).not.toBeNull();
      await expect(view.queryByText("archived")).not.toBeInTheDocument();
    },
  };
}
export const TreeView: Story = diagram(
  "treeView-beta",
  "TreeView",
  "treeView-beta\nroot/\n  child.ts",
);
export const ClassDiagram: Story = diagram(
  "classDiagram",
  "ClassDiagram",
  "classDiagram\n  class Catalog",
);
export const CoverageUnit: Story = {
  args: {
    entity: entity({
      source_root: "services",
      coverage: "closed",
      exclusions: [{ path: "generated", reason: "Produced during build." }],
    }),
  },
  play: async ({ canvasElement }) => {
    const view = within(canvasElement);
    await expect(
      view.getByRole("heading", { name: "Coverage · services" }),
    ).toBeVisible();
    await expect(view.getByText("Closed inventory")).toBeVisible();
    await expect(
      view.getByText(/generated — Produced during build/),
    ).toBeVisible();
  },
};
export const DeclaredCoverage: Story = {
  args: {
    entity: entity({ source_root: ".", coverage: "declared", exclusions: [] }),
  },
  play: async ({ canvasElement }) => {
    await expect(
      within(canvasElement).getByText("Declared inventory"),
    ).toBeVisible();
  },
};
