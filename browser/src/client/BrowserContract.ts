import { z } from "zod";
import type { Action, Entity } from "@siren-js/client";

export enum SessionOperation {
  Current = "get_session",
  Login = "login",
  Logout = "logout",
}
export enum InboxOperation {
  Summary = "get_notification_summary",
  Find = "find_notifications",
  Detail = "get_notification",
  Read = "mark_notification_read",
  Unread = "mark_notification_unread",
  AllRead = "mark_all_notifications_read",
}
export enum Decision {
  Approve = "approve_operation",
  Reject = "reject_operation",
  Confirm = "approve_guidance_review",
}
export enum SessionKind {
  Anonymous = "anonymous",
  Authenticated = "authenticated",
}
export enum WorkKind {
  Information = "information",
  Request = "request",
}
export enum Destination {
  Inline = "inline",
  Link = "link",
}
export enum Receipt {
  Read = "read",
  Unread = "unread",
}
export enum RequestStatus {
  Pending = "pending",
  Closed = "closed",
}
export enum InboxFilter {
  Pending = "pending",
  Unread = "unread",
  All = "all",
}
export enum ResourceClass {
  Approval = "approval-request",
  Guidance = "guidance-review",
}
export enum BrowserHeader {
  Session = "X-Session-User",
  Accept = "Accept",
  ContentType = "Content-Type",
}
export enum HttpStatus {
  Unauthorized = 401,
  NoContent = 204,
}
export enum MediaType {
  Json = "application/json",
}
export enum InboxParameter {
  Filter = "filter",
  Limit = "limit",
}
export enum QueryScope {
  Session = "session",
  Inbox = "inbox",
  Summary = "summary",
  Page = "page",
}
export enum Refresh {
  Summary = 30000,
}
export enum Relation {
  Item = "item",
  Next = "next",
}
export enum ClientKind {
  Public = "public",
  Session = "session",
}
export enum HttpMethod {
  Post = "POST",
}
export const browserShell = z.object({
  sirenRoot: z.string().min(1),
  sessionTarget: z.string().min(1),
  loginTarget: z.string().min(1),
  logoutTarget: z.string().min(1),
  summaryTarget: z.string().min(1),
  inboxTarget: z.string().min(1),
  pageLimit: z.coerce.number().int().positive(),
  csrfCookie: z.string().min(1),
  csrfHeader: z.string().min(1),
});
export type BrowserShell = z.infer<typeof browserShell>;

export class BrowserContract {
  readonly session = z.object({
    session: z.discriminatedUnion("kind", [
      z.object({ kind: z.literal(SessionKind.Anonymous) }),
      z.object({
        kind: z.literal(SessionKind.Authenticated),
        user_id: z.string(),
        username: z.string(),
        can_approve: z.boolean(),
      }),
    ]),
  });
  readonly summary = z.object({
    pending_count: z.int().nonnegative(),
    unread_count: z.int().nonnegative(),
  });
  readonly item = z.object({
    entry: z.object({
      key: z.object({ source: z.string(), item_id: z.string() }),
      title: z.string(),
      description: z.string(),
      created_at: z.iso.datetime({ offset: true }),
      work: z.discriminatedUnion("kind", [
        z.object({ kind: z.literal(WorkKind.Information) }),
        z.object({
          kind: z.literal(WorkKind.Request),
          state: z.enum(RequestStatus),
          expires_at: z.iso.datetime({ offset: true }),
        }),
      ]),
      destination: z.discriminatedUnion("kind", [
        z.object({ kind: z.literal(Destination.Inline) }),
        z.object({
          kind: z.literal(Destination.Link),
          href: z
            .string()
            .refine(
              (value) =>
                value.startsWith("#/") &&
                !value.startsWith("#//") &&
                !value.includes("\\"),
            ),
        }),
      ]),
    }),
    receipt: z.discriminatedUnion("kind", [
      z.object({ kind: z.literal(Receipt.Unread) }),
      z.object({
        kind: z.literal(Receipt.Read),
        read_at: z.iso.datetime({ offset: true }),
      }),
    ]),
  });
  readonly pageFilter = z.enum(InboxFilter);
  readonly page = z.object({
    has_more: z.boolean(),
    next_offset: z.int().nonnegative(),
  });
  readonly approval = z.object({
    actor_kind: z.string(),
    actor_id: z.string(),
    operation_id: z.string(),
    target: z.string(),
    payload_digest: z.string(),
    expires_at: z.iso.datetime({ offset: true }),
    state: z.string(),
  });
  readonly inspection = this.approval.extend({ can_decide: z.boolean() });
  readonly guidance = z.object({
    request: this.approval,
    scope_digest: z.string(),
    can_decide: z.boolean(),
  });
  action(
    entity: Entity,
    name: SessionOperation | InboxOperation | Decision,
  ): Action {
    const action = entity.actions.find((candidate) => candidate.name === name);
    if (!action)
      throw new Error(
        "This action is unavailable. Refresh to see the current options.",
      );
    return action;
  }
}
export type Notice = z.infer<BrowserContract["item"]>;
export type Approval = z.infer<BrowserContract["approval"]>;
