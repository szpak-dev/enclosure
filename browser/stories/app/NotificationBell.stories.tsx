import { Box } from "@mantine/core";
import type { Target } from "@siren-js/client";
import type { Meta, StoryObj } from "@storybook/react-vite";
import { delay, http, HttpResponse } from "msw";
import { expect, fn, userEvent, waitFor, within } from "storybook/test";
import { NotificationBell } from "../../src/app/Inbox";
import { Destination } from "../../src/client/BrowserContract";
import { shell } from "../SessionFixtures";
import { withSession } from "../withSession";
import { NotificationFixtures } from "./NotificationFixtures";

const inbox = new NotificationFixtures();
const meta = {
  title: "Browser/Application/Notifications",
  component: NotificationBell,
  decorators: [
    withSession,
    (Story) => (
      <Box p="md">
        <Story />
      </Box>
    ),
  ],
  args: { follow: fn<(target: Target) => void>() },
  parameters: { msw: { handlers: inbox.handlers } },
  beforeEach: () => {
    inbox.reset();
  },
} satisfies Meta<typeof NotificationBell>;

export default meta;
type Story = StoryObj<typeof meta>;

class NotificationPreview {
  readonly page;
  constructor(readonly canvas: HTMLElement) {
    this.page = within(canvas.ownerDocument.body);
  }

  async open(name: string) {
    const bell = await within(this.canvas).findByRole("button", { name });
    await userEvent.click(bell);
    const dialog = await this.page.findByRole("dialog", {
      name: "Notifications",
    });
    await waitFor(() => expect(dialog).toBeVisible());
    return { bell, dialog, drawer: within(dialog) };
  }
}

const onePending = "Notifications, 1 pending request";
const nonePending = "Notifications, 0 pending requests";

export const UnavailableThenRetry: Story = {
  parameters: {
    msw: {
      handlers: [
        http.get(
          shell.summaryTarget,
          () => HttpResponse.json({}, { status: 503 }),
          { once: true },
        ),
        http.get(
          shell.inboxTarget,
          () =>
            inbox.page([
              {
                entry: {
                  ...inbox.request,
                  destination: {
                    kind: Destination.Link,
                    href: "#//example.org",
                  },
                },
                receipt: inbox.unread,
              },
            ]),
          { once: true },
        ),
        ...inbox.handlers,
      ],
    },
  },
  play: async ({ canvasElement, args }) => {
    const { drawer } = await new NotificationPreview(canvasElement).open(
      "Notifications unavailable",
    );
    await expect(await drawer.findByRole("alert")).toHaveTextContent(
      "Unable to load the inbox",
    );
    await expect(drawer.queryByRole("article")).not.toBeInTheDocument();
    await userEvent.click(drawer.getByRole("button", { name: "Retry" }));
    await expect(await drawer.findByRole("article")).toHaveTextContent(
      inbox.request.title,
    );
    await expect(await drawer.findByText(onePending)).toBeVisible();
    await expect(args.follow).not.toHaveBeenCalled();
  },
};

export const AccessRevokedWhileOpening: Story = {
  parameters: {
    msw: {
      handlers: [
        http.post(inbox.readPath, () => {
          inbox.notices = [];
          return HttpResponse.json({}, { status: 404 });
        }),
        ...inbox.handlers,
      ],
    },
  },
  play: async ({ canvasElement }) => {
    const view = new NotificationPreview(canvasElement);
    const { drawer } = await view.open(onePending);
    await userEvent.click(
      await drawer.findByRole("button", { name: "View message" }),
    );
    await waitFor(() =>
      expect(
        view.page.getByText("This notification is no longer available."),
      ).toBeVisible(),
    );
    await expect(
      await drawer.findByText("No notifications in this view."),
    ).toBeVisible();
    await expect(
      drawer.queryByText(inbox.request.description),
    ).not.toBeInTheDocument();
    await expect(await drawer.findByText(nonePending)).toBeVisible();
  },
};

export const Loading: Story = {
  parameters: {
    msw: {
      handlers: [
        http.get(shell.inboxTarget, async () => {
          await delay("infinite");
          return inbox.page([]);
        }),
        ...inbox.handlers,
      ],
    },
  },
  play: async ({ canvasElement }) => {
    const { drawer } = await new NotificationPreview(canvasElement).open(
      onePending,
    );
    await expect(
      await drawer.findByRole("status", { name: "Loading notifications" }),
    ).toBeVisible();
    await expect(
      drawer.queryByText("No notifications in this view."),
    ).not.toBeInTheDocument();
  },
};

export const EmptyPendingWithUnreadNotice: Story = {
  beforeEach: () => {
    inbox.notices = [{ entry: inbox.update, receipt: inbox.unread }];
  },
  play: async ({ canvasElement, args }) => {
    const { bell, drawer, dialog } = await new NotificationPreview(
      canvasElement,
    ).open(nonePending);
    await expect(
      within(canvasElement).queryByText("0"),
    ).not.toBeInTheDocument();
    await expect(
      await drawer.findByText("No notifications in this view."),
    ).toBeVisible();
    await userEvent.click(drawer.getByText("Unread"));
    await expect(await drawer.findByRole("article")).toHaveTextContent(
      inbox.update.title,
    );
    await userEvent.click(drawer.getByRole("button", { name: "Open" }));
    await waitFor(() => expect(args.follow).toHaveBeenCalledWith(inbox.path));
    await waitFor(() => expect(dialog).not.toBeInTheDocument());
    await expect(bell).toHaveAccessibleName(nonePending);
  },
};

export const KeyboardFocus: Story = {
  play: async ({ canvasElement }) => {
    const { bell, drawer, dialog } = await new NotificationPreview(
      canvasElement,
    ).open(onePending);
    const close = drawer.getByRole("button", { name: "Close notifications" });
    await waitFor(() => expect(close).toHaveFocus());
    const mark = await drawer.findByRole("button", { name: "Mark read" });
    await userEvent.tab({ shift: true });
    await expect(mark).toHaveFocus();
    await userEvent.tab();
    await expect(close).toHaveFocus();
    await userEvent.keyboard("{Escape}");
    await waitFor(() => expect(dialog).not.toBeInTheDocument());
    await waitFor(() => expect(bell).toHaveFocus());
  },
};

export const NarrowDarkInbox: Story = {
  globals: { viewport: { value: "mobile1", isRotated: false } },
  beforeEach: () => {
    const key = "enclosure-color-scheme";
    const original = window.localStorage.getItem(key);
    window.localStorage.setItem(key, "dark");
    return () => {
      if (original === null) window.localStorage.removeItem(key);
      else window.localStorage.setItem(key, original);
    };
  },
  play: async ({ canvasElement }) => {
    const { drawer, dialog } = await new NotificationPreview(
      canvasElement,
    ).open(onePending);
    await userEvent.click(drawer.getByText("All"));
    await expect(await drawer.findByText(inbox.update.title)).toBeVisible();
    await expect(drawer.getAllByRole("article")).toHaveLength(2);
    await expect(drawer.getByText(/^Expiry ·/)).toBeVisible();
    await expect(dialog.scrollWidth).toBeLessThanOrEqual(dialog.clientWidth);
    await waitFor(() =>
      expect(dialog.getBoundingClientRect().right).toBeLessThanOrEqual(
        window.innerWidth,
      ),
    );
  },
};

export const ReadAndUnreadWhilePending: Story = {
  play: async ({ canvasElement, args }) => {
    const { drawer } = await new NotificationPreview(canvasElement).open(
      onePending,
    );
    await expect(within(canvasElement).getByText("1")).toBeVisible();
    await userEvent.click(
      await drawer.findByRole("button", { name: "View message" }),
    );
    await expect(await drawer.findByRole("alert")).toHaveTextContent(
      inbox.request.description,
    );
    await expect(await drawer.findByText(/^Read ·/)).toBeVisible();
    await expect(args.follow).not.toHaveBeenCalled();
    await userEvent.click(
      drawer.getByRole("button", { name: "Close message" }),
    );
    await userEvent.click(drawer.getByRole("button", { name: "Mark unread" }));
    await expect(
      await drawer.findByRole("button", { name: "Mark read" }),
    ).toBeEnabled();
    await userEvent.click(
      drawer.getByRole("button", { name: "Mark all read" }),
    );
    await expect(
      await drawer.findByRole("button", { name: "Mark unread" }),
    ).toBeEnabled();
    await userEvent.click(drawer.getByText("Unread"));
    await expect(
      await drawer.findByText("No notifications in this view."),
    ).toBeVisible();
    await expect(drawer.getByText(onePending)).toBeVisible();
  },
};
