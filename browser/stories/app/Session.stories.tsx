import type { Meta, StoryObj } from "@storybook/react-vite";
import { delay, http, HttpResponse } from "msw";
import { expect, userEvent, within } from "storybook/test";
import { App } from "../../src/app/App";
import { ResourceClass, SessionKind } from "../../src/client/BrowserContract";
import { sessionDocument, shell, summaryDocument } from "../SessionFixtures";
import { withSession } from "../withSession";
import { rootHandler, SIREN_HEADERS } from "./AppStoryFixtures";

class SessionPreview {
  signedIn = false;
  reviewer = true;
  unavailable = false;

  reset(): void {
    this.signedIn = false;
    this.reviewer = true;
    this.unavailable = false;
    window.history.replaceState({}, "", "/");
    document.cookie = `${shell.csrfCookie}=; Max-Age=0; Path=/`;
  }

  readonly handlers = [
    rootHandler,
    http.get(shell.sessionTarget, () => {
      if (this.unavailable) return new HttpResponse(null, { status: 503 });
      document.cookie = `${shell.csrfCookie}=preview; Path=/; SameSite=Strict`;
      const session = this.signedIn
        ? { ...sessionDocument.properties.session, can_approve: this.reviewer }
        : { kind: SessionKind.Anonymous };
      return HttpResponse.json(
        { ...sessionDocument, properties: { session } },
        { headers: SIREN_HEADERS },
      );
    }),
    http.post(shell.loginTarget, async ({ request }) => {
      const credentials = await request.json();
      if (
        request.headers.get(shell.csrfHeader) !== "preview" ||
        typeof credentials !== "object" ||
        !credentials ||
        !("username" in credentials) ||
        credentials.username !== "reviewer" ||
        !("password" in credentials) ||
        credentials.password !== "example"
      )
        return new HttpResponse(null, { status: 401 });
      this.signedIn = true;
      return HttpResponse.json(sessionDocument, { headers: SIREN_HEADERS });
    }),
    http.post(shell.logoutTarget, () => {
      this.signedIn = false;
      return new HttpResponse(null, { status: 204 });
    }),
    http.get(shell.summaryTarget, () =>
      this.signedIn
        ? HttpResponse.json(summaryDocument, { headers: SIREN_HEADERS })
        : new HttpResponse(null, { status: 401 }),
    ),
    http.get(shell.approvalsTarget, () => {
      if (!this.reviewer) return new HttpResponse(null, { status: 403 });
      return HttpResponse.json(
        {
          class: ["collection", ResourceClass.PendingApproval],
          properties: {
            first_page: true,
            end_cursor: "first",
            has_more: false,
          },
          entities: [],
          links: [],
          actions: [],
        },
        { headers: SIREN_HEADERS },
      );
    }),
  ];

  focus(): void {
    window.dispatchEvent(new Event("visibilitychange"));
  }
}

const session = new SessionPreview();
const meta = {
  title: "Browser/Application/Session",
  component: App,
  decorators: [withSession],
  args: { rootTarget: shell.sirenRoot },
  parameters: { msw: { handlers: session.handlers } },
  beforeEach: () => {
    session.reset();
    return () => session.reset();
  },
} satisfies Meta<typeof App>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Restoring: Story = {
  parameters: {
    msw: {
      handlers: [
        http.get(shell.sessionTarget, async () => {
          await delay("infinite");
          return HttpResponse.json(sessionDocument, { headers: SIREN_HEADERS });
        }),
      ],
    },
  },
  play: async ({ canvasElement }) => {
    const canvas = within(canvasElement);
    await expect(
      await canvas.findByRole("status", { name: "Restoring session" }),
    ).toBeVisible();
    await expect(
      canvas.queryByRole("button", { name: /Account for/ }),
    ).not.toBeInTheDocument();
  },
};

export const InvalidCredentials: Story = {
  play: async ({ canvasElement }) => {
    const canvas = within(canvasElement);
    const username = await canvas.findByRole("textbox", { name: "Username" });
    const password = canvas.getByLabelText(/^Password/);
    await userEvent.type(username, "reviewer");
    await userEvent.type(password, "incorrect{Enter}");
    await expect(await canvas.findByRole("alert")).toHaveTextContent(
      "Sign-in failed",
    );
    await expect(password).toHaveValue("");
    await expect(
      canvas.queryByRole("button", { name: /Notifications/ }),
    ).not.toBeInTheDocument();
  },
};

export const RestoreFailure: Story = {
  beforeEach: () => {
    session.unavailable = true;
  },
  play: async ({ canvasElement }) => {
    const canvas = within(canvasElement);
    await expect(
      await canvas.findByText("Unable to restore the session"),
    ).toBeVisible();
    session.unavailable = false;
    await userEvent.click(canvas.getByRole("button", { name: "Retry" }));
    await expect(
      await canvas.findByRole("textbox", { name: "Username" }),
    ).toBeVisible();
  },
};

export const ExpiredSession: Story = {
  beforeEach: () => {
    session.signedIn = true;
  },
  play: async ({ canvasElement }) => {
    const canvas = within(canvasElement);
    const bell = await canvas.findByRole("button", {
      name: /Notifications, 0/,
    });
    session.signedIn = false;
    session.focus();
    await expect(
      await canvas.findByRole("textbox", { name: "Username" }),
    ).toBeVisible();
    await expect(bell).not.toBeInTheDocument();
    await expect(
      canvas.queryByRole("button", { name: /Account for/ }),
    ).not.toBeInTheDocument();
  },
};

export const RestoredReviewerAccess: Story = {
  beforeEach: () => {
    session.signedIn = true;
    window.history.replaceState({}, "", "/#" + shell.approvalsTarget);
  },
  play: async ({ canvasElement }) => {
    const canvas = within(canvasElement);
    const queue = "No approvals are waiting for your review.";
    await expect(await canvas.findByText(queue)).toBeVisible();
    session.reviewer = false;
    session.focus();
    await expect(
      await canvas.findByText("Unable to load resource"),
    ).toBeVisible();
    await expect(canvas.queryByText(queue)).not.toBeInTheDocument();
    session.reviewer = true;
    session.focus();
    await expect(await canvas.findByText(queue)).toBeVisible();
  },
};

export const SignInAndOut: Story = {
  beforeEach: () => {
    window.history.replaceState({}, "", "/#" + shell.approvalsTarget);
  },
  play: async ({ canvasElement }) => {
    const canvas = within(canvasElement);
    const page = within(canvasElement.ownerDocument.body);
    const username = await canvas.findByRole("textbox", { name: "Username" });
    await userEvent.type(username, "reviewer");
    await userEvent.tab();
    await expect(canvas.getByLabelText(/^Password/)).toHaveFocus();
    await userEvent.keyboard("example{Enter}");
    await expect(
      await canvas.findByText("No approvals are waiting for your review."),
    ).toBeVisible();
    await userEvent.click(
      canvas.getByRole("button", { name: "Account for Reviewer" }),
    );
    await userEvent.click(
      await page.findByRole("menuitem", { name: "Sign out" }),
    );
    await expect(
      await canvas.findByRole("textbox", { name: "Username" }),
    ).toBeVisible();
    await expect(window.location.hash).toBe("");
  },
};

export const SignedOut: Story = {
  play: async ({ canvasElement }) => {
    const canvas = within(canvasElement);
    const username = await canvas.findByRole("textbox", { name: "Username" });
    await expect(username).toBeRequired();
    await expect(username).toBeInvalid();
    await expect(canvas.getByLabelText(/^Password/)).toBeRequired();
  },
};
