import { SessionKind, type BrowserShell } from "../src/client/BrowserContract";

export const shell: BrowserShell = {
  sirenRoot: "/siren/",
  sessionTarget: "/stories/session",
  loginTarget: "/stories/session/login",
  logoutTarget: "/stories/session/logout",
  summaryTarget: "/stories/inbox/summary",
  inboxTarget: "/stories/inbox",
  approvalsTarget: "/stories/approvals",
  pageLimit: 10,
  itemIdLimit: 255,
  csrfCookie: "storybook_csrf",
  csrfHeader: "X-Storybook-CSRF",
};

export const sessionDocument = {
  class: ["session"],
  properties: {
    session: {
      kind: SessionKind.Authenticated,
      user_id: "reviewer",
      username: "Reviewer",
      can_approve: true,
    },
  },
};

export const summaryDocument = {
  class: ["summary"],
  properties: { pending_count: 0, unread_count: 0 },
};
