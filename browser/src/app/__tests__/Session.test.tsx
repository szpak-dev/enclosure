import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
} from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, expect, it, vi } from "vitest";
import {
  sessionDocument,
  shell,
  summaryDocument,
} from "../../../stories/SessionFixtures";
import { SIREN_HEADERS } from "../../../stories/app/AppStoryFixtures";
import { SessionKind } from "../../client/BrowserContract";
import { NotificationBell } from "../Inbox";
import { AppProviders } from "../providers/AppProviders";
import { SessionProvider } from "../providers/SessionProvider";

const server = setupServer();
beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
afterAll(() => server.close());
afterEach(() => {
  cleanup();
  server.resetHandlers();
  vi.useRealTimers();
  vi.restoreAllMocks();
  document.cookie = `${shell.csrfCookie}=; Max-Age=0; Path=/`;
});

it("polls only the summary at 30 seconds, pauses when hidden and stops on session expiry", async () => {
  vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
  const visibility = vi
    .spyOn(document, "visibilityState", "get")
    .mockReturnValue("visible");
  let signedIn = true;
  let summaries = 0;
  let sessions = 0;
  server.use(
    http.get("*" + shell.sessionTarget, () => {
      sessions++;
      document.cookie = `${shell.csrfCookie}=preview; Path=/; SameSite=Strict`;
      const session = signedIn
        ? sessionDocument.properties.session
        : { kind: SessionKind.Anonymous };
      return HttpResponse.json(
        { ...sessionDocument, properties: { session } },
        { headers: SIREN_HEADERS },
      );
    }),
    http.get("*" + shell.summaryTarget, () => {
      summaries++;
      if (!signedIn) return new HttpResponse(null, { status: 401 });
      return HttpResponse.json(
        {
          ...summaryDocument,
          properties: { pending_count: summaries, unread_count: 0 },
        },
        { headers: SIREN_HEADERS },
      );
    }),
  );
  render(
    <AppProviders>
      <SessionProvider shell={shell}>
        <NotificationBell follow={vi.fn()} />
      </SessionProvider>
    </AppProviders>,
  );
  const bell = await screen.findByRole("button", {
    name: /Notifications, 1 pending/,
  });
  await act(async () => {
    await vi.advanceTimersByTimeAsync(29999);
  });
  expect(summaries).toBe(1);
  await act(async () => {
    await vi.advanceTimersByTimeAsync(1);
  });
  await screen.findByRole("button", { name: /Notifications, 2 pending/ });
  expect(sessions).toBe(1);
  visibility.mockReturnValue("hidden");
  fireEvent(window, new Event("visibilitychange"));
  await act(async () => {
    await vi.advanceTimersByTimeAsync(60000);
  });
  expect(summaries).toBe(2);
  visibility.mockReturnValue("visible");
  fireEvent(window, new Event("visibilitychange"));
  await screen.findByRole("button", { name: /Notifications, 3 pending/ });
  signedIn = false;
  await act(async () => {
    await vi.advanceTimersByTimeAsync(30000);
  });
  await screen.findByRole("textbox", { name: "Username" });
  expect(bell).not.toBeInTheDocument();
  await act(async () => {
    await vi.advanceTimersByTimeAsync(60000);
  });
  expect(summaries).toBe(4);
});
