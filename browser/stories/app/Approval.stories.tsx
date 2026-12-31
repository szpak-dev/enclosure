import type { Meta, StoryObj } from "@storybook/react-vite";
import { http, HttpResponse } from "msw";
import { expect, userEvent, waitFor, within } from "storybook/test";
import { App } from "../../src/app/App";
import { ApprovalState } from "../../src/client/BrowserContract";
import { SessionProvider } from "../../src/app/providers/SessionProvider";
import { SIREN_HEADERS as headers } from "./AppStoryFixtures";
import { ApprovalFixtures } from "./ApprovalFixtures";

const approvals = new ApprovalFixtures();
const meta = {
  title: "Browser/Application/Approvals",
  component: App,
  decorators: [
    (Story) => (
      <SessionProvider shell={approvals.shell}>
        <Story />
      </SessionProvider>
    ),
  ],
  args: { rootTarget: approvals.shell.sirenRoot },
  parameters: { msw: { handlers: approvals.handlers } },
  beforeEach: () => {
    const original = window.location.href;
    approvals.reset();
    return () => window.history.replaceState({}, "", original);
  },
} satisfies Meta<typeof App>;

export default meta;
type Story = StoryObj<typeof meta>;

export const UnsafeReviewLinkThenRetry: Story = {
  parameters: {
    msw: {
      handlers: [
        http.get(
          approvals.shell.approvalsTarget,
          () =>
            approvals.queue(
              [
                approvals.operation,
                { ...approvals.guidance, browser: "#//example.org" },
              ],
              "only",
            ),
          { once: true },
        ),
        ...approvals.handlers,
      ],
    },
  },
  play: async ({ canvasElement }) => {
    const canvas = within(canvasElement);
    await expect(
      await canvas.findByText("Unable to display pending approvals"),
    ).toBeVisible();
    await expect(
      canvas.queryByRole("link", { name: /^Review / }),
    ).not.toBeInTheDocument();
    await userEvent.click(canvas.getByRole("button", { name: "Retry" }));
    await expect(
      await canvas.findByRole("link", { name: /Review record.update/ }),
    ).toHaveAttribute("href", approvals.guidance.browser);
    await expect(canvas.getAllByRole("article")).toHaveLength(2);
  },
};

export const MismatchedScopeThenRetry: Story = {
  globals: { viewport: { value: "mobile1", isRotated: false } },
  beforeEach: () =>
    window.history.replaceState({}, "", approvals.guidance.browser),
  parameters: {
    msw: {
      handlers: [
        http.get(
          approvals.guidancePath,
          () => approvals.review("b".repeat(64)),
          { once: true },
        ),
        ...approvals.handlers,
      ],
    },
  },
  play: async ({ canvasElement }) => {
    const canvas = within(canvasElement);
    await expect(
      await canvas.findByText("Unable to display this review"),
    ).toBeVisible();
    await expect(
      canvas.queryByRole("button", { name: /Approve|Reject/ }),
    ).not.toBeInTheDocument();
    await userEvent.click(canvas.getByRole("button", { name: "Retry" }));
    await expect(
      await canvas.findByRole("button", { name: /Approve these changes/ }),
    ).toBeEnabled();
    await expect(
      canvas.getByRole("link", { name: "Example workspace" }),
    ).toHaveAttribute("href", "#/siren/projects/example-project");
    const changes = canvas.getByText("Example policy now requires a reviewer.");
    await expect(changes).toBeVisible();
    await expect(changes.scrollWidth).toBeLessThanOrEqual(changes.clientWidth);
  },
};

export const ConcurrentRejection: Story = {
  beforeEach: () =>
    window.history.replaceState({}, "", approvals.operation.browser),
  parameters: {
    msw: {
      handlers: [
        http.post(approvals.approvalPath, () => {
          approvals.operationState = ApprovalState.Rejected;
          return HttpResponse.json(
            {
              class: ["error"],
              title: "Conflict",
              properties: { detail: "Example request already resolved." },
            },
            { headers, status: 409 },
          );
        }),
        ...approvals.handlers,
      ],
    },
  },
  play: async ({ canvasElement }) => {
    const canvas = within(canvasElement);
    await expect(
      await canvas.findByRole("button", {
        name: "Notifications, 2 pending requests",
      }),
    ).toBeVisible();
    await userEvent.click(
      await canvas.findByRole("button", { name: "Approve once" }),
    );
    const page = within(canvasElement.ownerDocument.body);
    await waitFor(() =>
      expect(page.getByText(/^Decision was not confirmed/)).toBeVisible(),
    );
    await expect(await canvas.findByText("rejected")).toBeVisible();
    await expect(
      canvas.queryByRole("button", { name: /Approve|Reject/ }),
    ).not.toBeInTheDocument();
    await expect(
      await canvas.findByRole("button", {
        name: "Notifications, 1 pending request",
      }),
    ).toBeVisible();
  },
};

export const LastPageEmptiesOnRefresh: Story = {
  beforeEach: () => window.history.replaceState({}, "", "#"),
  parameters: {
    msw: {
      handlers: [
        http.get(approvals.shell.approvalsTarget, ({ request }) => {
          const url = new URL(request.url);
          if (!url.search)
            return approvals.queue([approvals.operation], "first");
          if (url.pathname + url.search !== approvals.next)
            return HttpResponse.json({}, { status: 404 });
          return approvals.queue(
            approvals.guidanceState === ApprovalState.Pending
              ? [approvals.guidance]
              : [],
            "last",
          );
        }),
        ...approvals.handlers,
      ],
    },
  },
  play: async ({ canvasElement }) => {
    const canvas = within(canvasElement);
    await userEvent.click(
      await canvas.findByRole("button", { name: "Security" }),
    );
    await userEvent.click(
      await canvas.findByRole("link", { name: "Pending Approvals" }),
    );
    await userEvent.click(
      await canvas.findByRole("button", { name: "Next approvals" }),
    );
    await expect(
      await canvas.findByText(approvals.guidance.target),
    ).toBeVisible();
    await expect(
      canvas.queryByRole("button", { name: "Next approvals" }),
    ).not.toBeInTheDocument();
    approvals.guidanceState = ApprovalState.Expired;
    await userEvent.click(canvas.getByRole("button", { name: "Refresh" }));
    await expect(
      await canvas.findByText("No pending approvals remain on this page."),
    ).toBeVisible();
    await userEvent.click(
      canvas.getByRole("button", { name: "Back to first page" }),
    );
    await expect(
      await canvas.findByText(approvals.operation.target),
    ).toBeVisible();
    await expect(
      canvas.queryByRole("button", { name: "Back to first page" }),
    ).not.toBeInTheDocument();
  },
};

export const NarrowQueue: Story = {
  globals: { viewport: { value: "mobile1", isRotated: false } },
  play: async ({ canvasElement }) => {
    const canvas = within(canvasElement);
    const review = await canvas.findByRole("link", {
      name: /Review delete_diagram_set/,
    });
    await expect(review).toHaveAttribute("href", approvals.operation.browser);
    for (const row of canvas.getAllByRole("article")) {
      await expect(row.scrollWidth).toBeLessThanOrEqual(row.clientWidth);
    }
    canvas.getByRole("button", { name: "Refresh" }).focus();
    await userEvent.tab();
    await expect(review).toHaveFocus();
  },
};

export const RejectGuidance: Story = {
  beforeEach: () =>
    window.history.replaceState({}, "", approvals.guidance.browser),
  play: async ({ canvasElement }) => {
    const canvas = within(canvasElement);
    await expect(
      await canvas.findByRole("heading", { name: "Review guidance" }),
    ).toBeVisible();
    await expect(canvas.getByText("Human approval required")).toBeVisible();
    await userEvent.click(canvas.getByRole("button", { name: "Reject" }));
    await expect(await canvas.findByText("rejected")).toBeVisible();
    await expect(
      canvas.queryByText("Human approval required"),
    ).not.toBeInTheDocument();
    await expect(
      canvas.queryByRole("button", { name: /Approve|Reject/ }),
    ).not.toBeInTheDocument();
  },
};

export const ApproveOnce: Story = {
  globals: { viewport: { value: "mobile1", isRotated: false } },
  play: async ({ canvasElement }) => {
    const canvas = within(canvasElement);
    const page = within(canvasElement.ownerDocument.body);
    await expect(
      await canvas.findByRole("link", { name: /Review delete_diagram_set/ }),
    ).toHaveAttribute("href", approvals.operation.browser);
    window.location.hash = approvals.operation.browser;
    await expect(
      await canvas.findByRole("heading", { name: "Review operation" }),
    ).toBeVisible();
    await expect(
      canvas.getByText("Requested by example-service (service)"),
    ).toBeVisible();
    await expect(canvas.getByText(approvals.operation.target)).toBeVisible();
    const digest = canvas.getByText(approvals.digest);
    await expect(digest).toBeVisible();
    await expect(digest.scrollWidth).toBeLessThanOrEqual(digest.clientWidth);
    await expect(canvas.getByText(/^Expires /)).toBeVisible();
    await expect(
      canvas.getByRole("button", { name: "Notifications, 2 pending requests" }),
    ).toBeVisible();
    await userEvent.click(
      await canvas.findByRole("button", { name: "Approve once" }),
    );
    await waitFor(() =>
      expect(
        page.getByText("Approved. The original requester may now retry."),
      ).toBeVisible(),
    );
    await expect(await canvas.findByText("approved")).toBeVisible();
    await expect(
      canvas.queryByRole("button", { name: /Approve|Reject/ }),
    ).not.toBeInTheDocument();
    await expect(
      await canvas.findByRole("button", {
        name: "Notifications, 1 pending request",
      }),
    ).toBeVisible();
  },
};
