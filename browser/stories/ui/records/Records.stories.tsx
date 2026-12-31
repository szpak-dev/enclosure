import { sessionHandlers } from "../../SessionHandlers";
import { withSession } from "../../withSession";
import { PreviewPage, PreviewState } from "./RecordsPreviewTypes";
import type { Meta, StoryObj } from "@storybook/react-vite";
import { expect, userEvent, waitFor, within } from "storybook/test";

import { RecordsPreview } from "./RecordsPreview";
import { RecordsPreviewData } from "./RecordsPreviewData";

class NestedRecords extends RecordsPreviewData {
  override readonly schema = {
    type: "object",
    properties: {
      "example::name": { type: "string", title: "Example label" },
      items: {
        type: "array",
        items: {
          type: "object",
          properties: {
            name: { type: "string", title: "Example name" },
            extra: { type: "string", default: "Example default" },
          },
        },
      },
    },
  };
  override readonly content = {
    "example::name": "Example label",
    items: [
      { name: "Example first", hidden: "Example preserved" },
      { name: "Example second", hidden: "Example retained" },
    ],
  };
}
const nested = new NestedRecords(PreviewState.Normal);
const normal = new RecordsPreviewData(PreviewState.Normal);
const meta = {
  title: "Browser/Records",
  component: RecordsPreview,
  args: { initial: PreviewPage.Records, scenario: PreviewState.Normal },
  parameters: { msw: { handlers: normal.handlers() } },
  beforeEach: () => normal.reset(),
} satisfies Meta<typeof RecordsPreview>;
export default meta;
type Story = StoryObj<typeof meta>;

export const Records: Story = {
  play: async ({ canvasElement }) => {
    const canvas = within(canvasElement);
    await userEvent.type(
      canvas.getByRole("textbox", { name: /Describe/ }),
      "example decisions",
    );
    await userEvent.click(canvas.getByRole("button", { name: "Search" }));
    await expect(await canvas.findByText(/Results for/)).toBeVisible();
    await userEvent.click(canvas.getByRole("button", { name: /Clear/ }));
    await expect(canvas.getByRole("textbox", { name: /Describe/ })).toHaveValue(
      "",
    );
    await userEvent.click(
      canvas.getByRole("link", { name: /Example decisions/ }),
    );
    await expect(
      await canvas.findByRole("heading", { name: "Example decisions" }),
    ).toBeVisible();
  },
};
export const EmptyRecords: Story = {
  play: async ({ canvasElement }) => {
    await expect(
      within(canvasElement).getByText("No records yet"),
    ).toBeVisible();
  },
  args: { scenario: PreviewState.Empty },
  parameters: {
    msw: { handlers: new RecordsPreviewData(PreviewState.Empty).handlers() },
  },
};
export const RecordDetails: Story = {
  args: { initial: PreviewPage.Record },
  play: async ({ canvasElement }) => {
    const canvas = within(canvasElement);
    await expect(
      await canvas.findByText(
        "A shared place for project decisions and supporting material.",
      ),
    ).toBeVisible();
    await userEvent.click(canvas.getByRole("radio", { name: "JSON" }));
    await expect(canvas.getByText(/"summary":/)).toBeVisible();
    await userEvent.click(canvas.getByRole("radio", { name: "Reading" }));
    await userEvent.click(
      canvas.getByRole("link", { name: /examples\/notes.md/ }),
    );
    await expect(await canvas.findByText(/Example notes/)).toBeVisible();
  },
};
export const CreateRecord: Story = {
  args: { initial: PreviewPage.New },
  play: async ({ canvasElement }) => {
    const body = within(canvasElement.ownerDocument.body);
    await userEvent.type(
      await body.findByRole("textbox", { name: "Title" }),
      "Example new record",
    );
    await userEvent.click(body.getByRole("combobox", { name: "Category" }));
    await userEvent.click(
      await body.findByRole("option", { name: "Decisions" }),
    );
    await userEvent.click(body.getByRole("combobox", { name: "Tags" }));
    await userEvent.click(
      await body.findByRole("option", { name: "example-reviewed" }),
    );
    await userEvent.keyboard("{Escape}");
    await userEvent.type(
      await body.findByRole("textbox", { name: /Summary/ }),
      "Example content",
    );
    await userEvent.click(body.getByRole("button", { name: "Create record" }));
    await waitFor(() =>
      expect(normal.writes).toHaveBeenCalledWith(
        expect.objectContaining({
          title: "Example new record",
          category_id: "example-decisions",
          tag_ids: ["example-reviewed"],
          resources: [],
          content: { summary: "Example content" },
        }),
      ),
    );
    await expect(
      await body.findByRole("heading", { name: "Example new record" }),
    ).toBeVisible();
  },
};
export const EditRecord: Story = {
  args: { initial: PreviewPage.Editor },
  play: async ({ canvasElement }) => {
    const body = within(canvasElement.ownerDocument.body);
    const title = await body.findByRole("textbox", {
      name: "Title",
    });
    await waitFor(() =>
      expect(
        body.getByRole("button", { name: "Review changes" }),
      ).toBeEnabled(),
    );
    await userEvent.clear(title);
    await userEvent.click(body.getByRole("button", { name: "Review changes" }));
    await waitFor(() => expect(title).toHaveFocus());
    await expect(normal.writes).not.toHaveBeenCalled();
    await userEvent.type(title, "Example revised record");
    await userEvent.click(body.getByRole("button", { name: "Cancel" }));
    await waitFor(() =>
      expect(
        body.getByRole("dialog", { name: "Discard unsaved changes?" }),
      ).toBeVisible(),
    );
    await userEvent.click(body.getByRole("button", { name: "Keep editing" }));
    await userEvent.click(body.getByRole("button", { name: "Review changes" }));
    await expect(
      await body.findByText("Example proposed change"),
    ).toBeVisible();
    await expect(normal.writes).not.toHaveBeenCalled();
    await userEvent.click(
      await body.findByRole("button", { name: "Save changes" }),
    );
    await waitFor(() =>
      expect(normal.writes).toHaveBeenCalledWith(
        expect.objectContaining({
          title: "Example revised record",
          expected_revision: 1,
          receipt: "example-receipt",
          category_id: "example-notes",
          tag_ids: ["example-reference", "example-reviewed"],
          content: normal.content,
          resources: [
            {
              path: "examples/notes.md",
              language: "markdown",
              content: normal.source,
            },
          ],
        }),
      ),
    );
    await expect(
      await body.findByRole("heading", { name: "Example revised record" }),
    ).toBeVisible();
  },
};
export const NestedFieldEdits: Story = {
  args: { initial: PreviewPage.Editor },
  parameters: { msw: { handlers: nested.handlers() } },
  beforeEach: () => nested.reset(),
  play: async ({ canvasElement }) => {
    const body = within(canvasElement.ownerDocument.body);
    await userEvent.type(
      await body.findByDisplayValue("Example first"),
      " edited",
    );
    await userEvent.type(
      await body.findByDisplayValue("Example label"),
      " edited",
    );
    const drawer = within(body.getByRole("dialog", { name: "Edit record" }));
    await userEvent.click(drawer.getByRole("radio", { name: "JSON" }));
    const expected = {
      "example::name": "Example label edited",
      items: [
        { name: "Example first edited", hidden: "Example preserved" },
        { name: "Example second", hidden: "Example retained" },
      ],
    };
    await expect(
      body.getByRole("textbox", { name: "Content JSON" }),
    ).toHaveValue(JSON.stringify(expected, (_, item) => item, 2));
    await userEvent.click(body.getByRole("button", { name: "Review changes" }));
    await userEvent.click(
      await body.findByRole("button", { name: "Save changes" }),
    );
    await waitFor(() =>
      expect(nested.writes).toHaveBeenCalledWith(
        expect.objectContaining({ content: expected }),
      ),
    );
  },
};

export const HistoricalSchema: Story = {
  play: async ({ canvasElement }) => {
    const body = within(canvasElement.ownerDocument.body);
    await expect(
      await body.findByText("JSON editing for this schema version"),
    ).toBeVisible();
    await expect(
      body.getByRole("textbox", { name: "Content JSON" }),
    ).toHaveValue(JSON.stringify(normal.content, (_, item) => item, 2));
    await expect(
      body.queryByRole("radio", { name: "Fields" }),
    ).not.toBeInTheDocument();
  },
  args: { initial: PreviewPage.Editor, scenario: PreviewState.Historical },
  parameters: {
    msw: {
      handlers: new RecordsPreviewData(PreviewState.Historical).handlers(),
    },
  },
};
export const PreparingEditor: Story = {
  play: async ({ canvasElement }) => {
    const body = within(canvasElement.ownerDocument.body);
    await expect(
      await body.findByRole("status", { name: "Preparing editor" }),
    ).toBeVisible();
    await expect(
      body.queryByRole("button", { name: "Review changes" }),
    ).not.toBeInTheDocument();
  },
  args: { initial: PreviewPage.Editor, scenario: PreviewState.Loading },
  parameters: {
    msw: { handlers: new RecordsPreviewData(PreviewState.Loading).handlers() },
  },
};
const loadFailureData = new RecordsPreviewData(PreviewState.LoadFailure);
export const ResourceLoadFailure: Story = {
  beforeEach: () => loadFailureData.reset(),
  play: async ({ canvasElement }) => {
    const body = within(canvasElement.ownerDocument.body);
    await expect(await body.findByText("Editor unavailable")).toBeVisible();
    await expect(
      body.queryByRole("button", { name: "Review changes" }),
    ).not.toBeInTheDocument();
    loadFailureData.recover();
    await userEvent.click(
      body.getByRole("button", { name: "Reload and retry" }),
    );
    await waitFor(() =>
      expect(
        body.getByRole("button", { name: "Review changes" }),
      ).toBeEnabled(),
    );
  },
  args: { initial: PreviewPage.Editor, scenario: PreviewState.LoadFailure },
  parameters: {
    msw: { handlers: loadFailureData.handlers() },
  },
};
export const StaleResources: Story = {
  play: async ({ canvasElement }) => {
    const body = within(canvasElement.ownerDocument.body);
    await expect(
      await body.findByText(/Resource content changed/),
    ).toBeVisible();
    await expect(
      body.queryByRole("button", { name: "Review changes" }),
    ).not.toBeInTheDocument();
  },
  args: { initial: PreviewPage.Editor, scenario: PreviewState.Stale },
  parameters: {
    msw: { handlers: new RecordsPreviewData(PreviewState.Stale).handlers() },
  },
};
export const Categories: Story = {
  args: { initial: PreviewPage.Categories },
  play: async ({ canvasElement }) => {
    const canvas = within(canvasElement);
    await userEvent.click(canvas.getByRole("link", { name: "Next page" }));
    await expect(
      await canvas.findByRole("link", { name: /Decisions/ }),
    ).toBeVisible();
    await userEvent.click(canvas.getByRole("link", { name: /Decisions/ }));
    await expect(
      await canvas.findByRole("heading", { name: "Decisions" }),
    ).toBeVisible();
  },
};
export const CategoryDetails: Story = {
  args: { initial: PreviewPage.Category },
  play: async ({ canvasElement }) => {
    const body = within(canvasElement.ownerDocument.body);
    await userEvent.click(
      await body.findByRole("button", { name: "More actions" }),
    );
    await userEvent.click(
      await body.findByRole("menuitem", { name: "Edit schema" }),
    );
    const dialog = await body.findByRole("dialog", { name: "Edit schema" });
    await userEvent.click(
      within(dialog).getByRole("button", { name: "Edit schema" }),
    );
    await expect(
      await within(dialog).findByText("Schema v3 saved"),
    ).toBeVisible();
    await expect(
      within(dialog).getByText(
        "Existing records keep their assigned schema version.",
      ),
    ).toBeVisible();
    await expect(normal.writes).toHaveBeenCalledWith({
      content_schema: normal.schema,
    });
  },
};
const protectedSchema = new RecordsPreviewData(PreviewState.Approval);
export const SchemaApproval: Story = {
  args: { initial: PreviewPage.Category, scenario: PreviewState.Approval },
  parameters: { msw: { handlers: protectedSchema.handlers() } },
  play: async ({ canvasElement }) => {
    const body = within(canvasElement.ownerDocument.body);
    await userEvent.click(
      await body.findByRole("button", { name: "More actions" }),
    );
    await userEvent.click(
      await body.findByRole("menuitem", { name: "Edit schema" }),
    );
    const dialog = within(
      await body.findByRole("dialog", { name: "Edit schema" }),
    );
    await userEvent.click(dialog.getByRole("button", { name: "Edit schema" }));
    await expect(
      await dialog.findByRole("link", { name: "Open review in a new tab" }),
    ).toHaveAttribute("href", protectedSchema.reviewTarget);
    await expect(dialog.queryByText("Schema v3 saved")).toBeNull();
  },
};
export const Tags: Story = {
  args: { initial: PreviewPage.Tags },
  play: async ({ canvasElement }) => {
    const canvas = within(canvasElement);
    await userEvent.click(
      canvas.getByRole("link", { name: "example-reference" }),
    );
    await expect(
      await canvas.findByRole("button", { name: "Rename tag" }),
    ).toBeVisible();
  },
};
export const TagDeletionApproval: Story = {
  args: { initial: PreviewPage.Tag, scenario: PreviewState.Approval },
  parameters: {
    msw: { handlers: new RecordsPreviewData(PreviewState.Approval).handlers() },
  },
  play: async ({ canvasElement }) => {
    const body = within(canvasElement.ownerDocument.body);
    await userEvent.click(body.getByRole("button", { name: "Delete tag" }));
    await userEvent.click(
      await body.findByRole("button", { name: "Continue" }),
    );
    const drawer = await body.findByRole("dialog", { name: "Delete tag" });
    await userEvent.click(
      within(drawer).getByRole("button", { name: "Delete tag" }),
    );
    await expect(
      await within(drawer).findByText("One-time approval required"),
    ).toBeVisible();
    await expect(
      within(drawer).getByRole("link", { name: "Open review in a new tab" }),
    ).toBeVisible();
  },
};
export const TagDetails: Story = {
  args: { initial: PreviewPage.Tag },
  play: async ({ canvasElement }) => {
    const body = within(canvasElement.ownerDocument.body);
    await userEvent.click(body.getByRole("button", { name: "Rename tag" }));
    const dialog = await body.findByRole("dialog", { name: "Rename tag" });
    const field = within(dialog).getByRole("textbox", { name: "Name" });
    await userEvent.clear(field);
    await userEvent.type(field, "example-renamed");
    await userEvent.click(
      within(dialog).getByRole("button", { name: "Rename tag" }),
    );
    await expect(
      await within(dialog).findByText("example-renamed"),
    ).toBeVisible();
    await expect(normal.writes).toHaveBeenCalledWith({
      name: "example-renamed",
    });
  },
};
export const Resources: Story = {
  args: { initial: PreviewPage.Resources },
  play: async ({ canvasElement }) => {
    const canvas = within(canvasElement);
    await expect(canvas.getByText("examples/notes.md")).toBeVisible();
    await userEvent.click(
      canvas.getByRole("link", { name: /examples\/notes.md/ }),
    );
    await expect(await canvas.findByText(/Example notes/)).toBeVisible();
  },
};
export const SourcePages: Story = {
  args: { initial: PreviewPage.Source },
  play: async ({ canvasElement }) => {
    const canvas = within(canvasElement);
    await expect(canvas.getByText(/Characters 0–35/)).toBeVisible();
    await userEvent.click(canvas.getByRole("link", { name: /Next/ }));
    await expect(await canvas.findByText(/Characters 35–70/)).toBeVisible();
    await userEvent.click(canvas.getByRole("link", { name: /Next/ }));
    await expect(await canvas.findByText(/Characters 70–/)).toBeVisible();
    await expect(
      canvas.queryByRole("link", { name: /Next/ }),
    ).not.toBeInTheDocument();
  },
};
export const ProtectedRecord: Story = {
  play: async ({ canvasElement }) => {
    const body = within(canvasElement.ownerDocument.body);
    await userEvent.click(
      body.getByRole("button", { name: "Review deletion" }),
    );
    await userEvent.click(
      await body.findByRole("button", {
        name: "Permanently delete record and history",
      }),
    );
    await expect(
      await body.findByText(/in use and cannot be deleted/),
    ).toBeVisible();
    await expect(
      body.getByRole("heading", { name: "Example decisions", hidden: true }),
    ).toBeInTheDocument();
  },
  args: { initial: PreviewPage.Record, scenario: PreviewState.Protected },
  parameters: {
    msw: {
      handlers: new RecordsPreviewData(PreviewState.Protected).handlers(),
    },
  },
};
export const ApprovalRequired: Story = {
  play: async ({ canvasElement }) => {
    const body = within(canvasElement.ownerDocument.body);
    await userEvent.click(
      body.getByRole("button", { name: "Review deletion" }),
    );
    await userEvent.click(
      await body.findByRole("button", {
        name: "Permanently delete record and history",
      }),
    );
    await expect(
      await body.findByText("One-time approval required", { exact: true }),
    ).toBeVisible();
    await expect(
      body.getByRole("heading", { name: "Example decisions", hidden: true }),
    ).toBeInTheDocument();
  },
  args: { initial: PreviewPage.Record, scenario: PreviewState.Approval },
  parameters: {
    msw: { handlers: new RecordsPreviewData(PreviewState.Approval).handlers() },
  },
};

const retryData = new RecordsPreviewData(PreviewState.SaveFailure);
export const SaveFailure: Story = {
  args: { initial: PreviewPage.Editor, scenario: PreviewState.SaveFailure },
  parameters: { msw: { handlers: retryData.handlers() } },
  beforeEach: () => retryData.reset(),
  play: async ({ canvasElement }) => {
    const body = within(canvasElement.ownerDocument.body);
    const title = await body.findByRole("textbox", {
      name: "Title",
    });
    await waitFor(() =>
      expect(
        body.getByRole("button", { name: "Review changes" }),
      ).toBeEnabled(),
    );
    await userEvent.clear(title);
    await userEvent.type(title, "Example preserved draft");
    await userEvent.click(body.getByRole("button", { name: "Review changes" }));
    await userEvent.click(
      await body.findByRole("button", { name: "Save changes" }),
    );
    await expect(
      await body.findByText(/Example temporary failure/),
    ).toBeVisible();
    await expect(title).toHaveValue("Example preserved draft");
    await userEvent.click(body.getByRole("button", { name: "Save changes" }));
    await expect(
      await body.findByRole("heading", { name: "Example preserved draft" }),
    ).toBeVisible();
    await expect(retryData.writes).toHaveBeenCalledTimes(2);
    await expect(retryData.writes.mock.calls[0]).toEqual(
      retryData.writes.mock.calls[1],
    );
  },
};

const deleteData = new RecordsPreviewData(PreviewState.DeleteSuccess);
export const DeleteRecord: Story = {
  args: { initial: PreviewPage.Record, scenario: PreviewState.DeleteSuccess },
  parameters: { msw: { handlers: deleteData.handlers() } },
  beforeEach: () => deleteData.reset(),
  play: async ({ canvasElement }) => {
    const body = within(canvasElement.ownerDocument.body);
    await userEvent.click(
      body.getByRole("button", { name: "Review deletion" }),
    );
    await userEvent.click(
      await body.findByRole("button", {
        name: "Permanently delete record and history",
      }),
    );
    await expect(
      await within(canvasElement).findByText("No records yet"),
    ).toBeVisible();
  },
};

export const EmptySearch: Story = {
  args: { scenario: PreviewState.SearchEmpty },
  parameters: {
    msw: {
      handlers: new RecordsPreviewData(PreviewState.SearchEmpty).handlers(),
    },
  },
  play: async ({ canvasElement }) => {
    const canvas = within(canvasElement);
    await userEvent.type(
      canvas.getByRole("textbox", { name: /Describe/ }),
      "example missing record",
    );
    await userEvent.click(canvas.getByRole("button", { name: "Search" }));
    await expect(await canvas.findByText("No matching records")).toBeVisible();
    await userEvent.click(canvas.getByRole("button", { name: /Clear/ }));
    await expect(
      canvas.getByRole("link", { name: /Example decisions/ }),
    ).toBeVisible();
  },
};
const searchFailureData = new RecordsPreviewData(PreviewState.SearchFailure);
export const SearchFailure: Story = {
  args: { scenario: PreviewState.SearchFailure },
  parameters: { msw: { handlers: searchFailureData.handlers() } },
  beforeEach: () => searchFailureData.reset(),
  play: async ({ canvasElement }) => {
    const canvas = within(canvasElement);
    const query = canvas.getByRole("textbox", { name: /Describe/ });
    await userEvent.type(query, "example decisions");
    await userEvent.click(canvas.getByRole("button", { name: "Search" }));
    await expect(
      await canvas.findByText(/Example search service unavailable/),
    ).toBeVisible();
    await expect(query).toHaveValue("example decisions");
    searchFailureData.recover();
    await userEvent.click(canvas.getByRole("button", { name: "Retry search" }));
    await expect(await canvas.findByText(/Results for/)).toBeVisible();
    await expect(
      canvas.getByRole("link", { name: /Example decisions/ }),
    ).toBeVisible();
  },
};

export const ConcurrentEdit: Story = {
  args: { initial: PreviewPage.Editor, scenario: PreviewState.Conflict },
  parameters: {
    msw: { handlers: new RecordsPreviewData(PreviewState.Conflict).handlers() },
  },
  play: async ({ canvasElement }) => {
    const body = within(canvasElement.ownerDocument.body);
    const title = await body.findByRole("textbox", { name: "Title" });
    await userEvent.clear(title);
    await userEvent.type(title, "Example unsaved title");
    await userEvent.click(body.getByRole("button", { name: "Review changes" }));
    await userEvent.click(
      await body.findByRole("button", { name: "Compare latest save" }),
    );
    await expect(await body.findByText("Example decisions")).toBeVisible();
    await expect(title).toHaveValue("Example unsaved title");
    await expect(
      body.getByRole("button", { name: "Review changes" }),
    ).toBeDisabled();
  },
};

export const SignedInReview: Story = {
  args: { initial: PreviewPage.Review },
  decorators: [withSession],
  parameters: { msw: { handlers: [...sessionHandlers, ...normal.handlers()] } },
  play: async ({ canvasElement }) => {
    const canvas = within(canvasElement);
    const removed = await canvas.findByRole("link", {
      name: "Remove Example decision",
    });
    const added = canvas.getByRole("link", { name: "Add Example decision" });
    await expect(removed.getAttribute("href")).not.toEqual(
      added.getAttribute("href"),
    );
    const projects = canvas.getAllByRole("link", { name: "Example project" });
    await expect(
      new Set(projects.map((link) => link.getAttribute("href"))).size,
    ).toBe(2);
    await expect(
      canvas.getByRole("link", { name: "Current · Example contract · 1" }),
    ).toHaveAttribute("href", "#contract-second");
    await expect(
      canvas.getByRole("link", { name: "Proposed · Example contract · 1" }),
    ).toHaveAttribute("href", "#contract-first");
    await expect(canvas.getByText("first/service")).toBeVisible();
    await expect(canvas.getByText("second/service")).toBeVisible();
    await expect(
      canvas.getByText(/Proposed reference 1.*Proposed reference 2/),
    ).toBeVisible();
    await expect(
      canvas.getByRole("button", {
        name: "Download current and proposed references",
      }),
    ).toBeEnabled();
    await userEvent.click(
      canvas.getByRole("button", { name: /Approve these changes/ }),
    );
    const body = within(canvasElement.ownerDocument.body);
    await waitFor(() =>
      expect(
        body.getByText(/Approved. The original requester may now retry/),
      ).toBeVisible(),
    );
    await userEvent.click(
      body.getByRole("button", { name: "Dismiss notification" }),
    );
    await expect(normal.writes).toHaveBeenCalledWith({
      scope_digest: normal.revision,
    });
  },
};
export const InspectAndRestore: Story = {
  args: { initial: PreviewPage.Record },
  play: async ({ canvasElement }) => {
    const canvas = within(canvasElement);
    await userEvent.click(
      canvas.getByRole("button", { name: "Version history" }),
    );
    await userEvent.click(
      await canvas.findByRole("link", { name: /Example earlier/ }),
    );
    await expect(await canvas.findByText(/Earlier content/)).toBeVisible();
    await expect(canvas.getByText("Earlier notes")).toBeVisible();
    await userEvent.click(
      canvas.getByRole("button", { name: "Review restore" }),
    );
    await expect(
      await canvas.findByText("Example proposed change"),
    ).toBeVisible();
    await expect(normal.writes).not.toHaveBeenCalled();
    await userEvent.click(
      canvas.getByRole("button", { name: "Restore as a new save" }),
    );
    await waitFor(() =>
      expect(normal.writes).toHaveBeenCalledWith({
        expected_revision: 1,
        receipt: "example-receipt",
      }),
    );
  },
};
const exact = new RecordsPreviewData(PreviewState.Exact);
export const ExactRecordDetail: Story = {
  args: { initial: PreviewPage.Record, scenario: PreviewState.Exact },
  parameters: { msw: { handlers: exact.handlers() } },
  play: async ({ canvasElement }) => {
    const canvas = within(canvasElement);
    await expect(await canvas.findByText("9007199254740993")).toBeVisible();
    await userEvent.click(canvas.getByRole("radio", { name: "JSON" }));
    await expect(canvas.getByText(/"count": 9007199254740993/)).toBeVisible();
  },
};
