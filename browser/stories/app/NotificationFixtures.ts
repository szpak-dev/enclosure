import { http, HttpResponse } from "msw";
import { z } from "zod";
import {
  Destination,
  InboxFilter,
  InboxOperation,
  NoticeProvider,
  Receipt,
  RequestStatus,
  WorkKind,
  type Notice,
} from "../../src/client/BrowserContract";
import { shell } from "../SessionFixtures";
import { sessionHandlers } from "../SessionHandlers";
import { SIREN_HEADERS as headers } from "./AppStoryFixtures";

export class NotificationFixtures {
  readonly path = "/siren/records/example";
  readonly request: Notice["entry"] = {
    key: { source: NoticeProvider.Approvals, item_id: "example-request" },
    title: "Example review request",
    description: "Please review the changes to the example record.",
    created_at: "2026-12-30T12:00:00Z",
    work: {
      kind: WorkKind.Request,
      state: RequestStatus.Pending,
      expires_at: "2030-01-03T12:00:00Z",
    },
    destination: { kind: Destination.Inline },
  };
  readonly update: Notice["entry"] = {
    key: { source: NoticeProvider.Information, item_id: "example-update" },
    title: "Example record updated",
    description: "The example record has a new revision.",
    created_at: "2026-12-30T11:00:00Z",
    work: { kind: WorkKind.Information },
    destination: { kind: Destination.Link, href: "#" + this.path },
  };
  readonly read: Notice["receipt"] = {
    kind: Receipt.Read,
    read_at: "2026-12-30T13:00:00Z",
  };
  readonly unread: Notice["receipt"] = { kind: Receipt.Unread };
  readonly readPath = "/example/receipts/read";
  readonly unreadPath = "/example/receipts/unread";
  readonly allPath = "/example/receipts/all";
  notices: Notice[] = [];

  reset(): void {
    this.notices = [this.request, this.update].map((entry) => ({
      entry,
      receipt: this.unread,
    }));
  }

  get pending(): Notice[] {
    return this.notices.filter(
      ({ entry }) =>
        entry.work.kind === WorkKind.Request &&
        entry.work.state === RequestStatus.Pending,
    );
  }

  get unreadNotices(): Notice[] {
    return this.notices.filter(
      ({ receipt }) => receipt.kind === Receipt.Unread,
    );
  }

  summary(): Response {
    return HttpResponse.json(
      {
        class: ["summary"],
        properties: {
          pending_count: this.pending.length,
          unread_count: this.unreadNotices.length,
        },
      },
      { headers },
    );
  }

  page(items: Notice[]): Response {
    const fields = [
      { name: "source", type: "text" },
      { name: "item_id", type: "text" },
    ];
    return HttpResponse.json(
      {
        class: ["collection"],
        properties: { has_more: false, next_cursor: "" },
        entities: items.map((properties) => ({ rel: ["item"], properties })),
        actions: [
          { name: InboxOperation.Read, href: this.readPath, fields },
          { name: InboxOperation.Unread, href: this.unreadPath, fields },
          { name: InboxOperation.AllRead, href: this.allPath, fields: [] },
        ].map((action) => ({
          ...action,
          method: "POST",
          type: "application/json",
        })),
      },
      { headers },
    );
  }

  async mark(request: Request, receipt: Notice["receipt"]): Promise<Response> {
    const key = z
      .object({ source: z.enum(NoticeProvider), item_id: z.string() })
      .parse(await request.json());
    const notice = this.notices.find(
      ({ entry }) =>
        entry.key.source === key.source && entry.key.item_id === key.item_id,
    );
    if (!notice) return HttpResponse.json({}, { status: 404 });
    notice.receipt = receipt;
    return HttpResponse.json({ properties: notice }, { headers });
  }

  readonly handlers = [
    http.get(shell.summaryTarget, () => this.summary()),
    http.get(shell.inboxTarget, ({ request }) => {
      const filter = new URL(request.url).searchParams.get("filter");
      if (filter === InboxFilter.All) return this.page(this.notices);
      if (filter === InboxFilter.Pending) return this.page(this.pending);
      if (filter === InboxFilter.Unread) return this.page(this.unreadNotices);
      return HttpResponse.json({}, { status: 400 });
    }),
    http.post(this.readPath, ({ request }) => this.mark(request, this.read)),
    http.post(this.unreadPath, ({ request }) =>
      this.mark(request, this.unread),
    ),
    http.post(this.allPath, () => {
      for (const notice of this.notices) notice.receipt = this.read;
      return this.summary();
    }),
    ...sessionHandlers,
  ];
}
