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
  PendingApproval = "pending-approval",
  Guidance = "guidance-review",
}
export enum ActorKind {
  Human = "human",
  Service = "service",
}
export enum ApprovalState {
  Pending = "pending",
  Approved = "approved",
  Rejected = "rejected",
  Consumed = "consumed",
  Expired = "expired",
}
export enum NoticeProvider {
  Information = "information",
  Approvals = "approvals",
}
export enum BrowserHeader {
  CsrfRefresh = "X-CSRF-Refresh",
  Session = "X-Session-User",
  Accept = "Accept",
  ContentType = "Content-Type",
}
export enum HttpStatus {
  Unauthorized = 401,
  Forbidden = 403,
  NotFound = 404,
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
export enum MutationNetwork {
  Immediate = "always",
}
export enum ClientKind {
  SignIn = "sign-in",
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
  approvalsTarget: z.string().min(1),
  itemIdLimit: z.coerce.number().int().positive(),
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
  readonly browserTarget = z
    .string()
    .refine(
      (value) =>
        value.startsWith("#/") &&
        !value.startsWith("#//") &&
        !value.includes("\\"),
    );
  readonly item = (itemIdLimit: number) =>
    z.object({
      entry: z.object({
        key: z.object({
          source: z.enum(NoticeProvider),
          item_id: z
            .string()
            .min(1)
            .refine(
              (id) =>
                !id.includes("\0") && Array.from(id).length <= itemIdLimit,
            ),
        }),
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
            href: this.browserTarget,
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
    next_cursor: z.string(),
  });
  readonly approvalPage = z.object({
    first_page: z.boolean(),
    has_more: z.boolean(),
    end_cursor: z.string().min(1),
  });
  readonly requestIdentity = z.object({
    id: z.string().min(1),
    actor_kind: z.enum(ActorKind),
    actor_id: z.string(),
    operation_id: z.string(),
    target: z.string(),
    expires_at: z.iso.datetime({ offset: true }),
  });
  readonly pendingApproval = this.requestIdentity.extend({
    requested_at: z.iso.datetime({ offset: true }),
    browser: this.browserTarget,
  });
  readonly approval = this.requestIdentity.extend({
    payload_digest: z.string().regex(/^[a-f0-9]{64}$/),
    state: z.enum(ApprovalState),
  });
  readonly inspection = this.approval
    .extend({ can_decide: z.boolean() })
    .transform((request) => ({
      request,
      can_decide: request.can_decide,
      scope_digest: request.payload_digest,
    }));
  readonly guidance = z
    .object({
      request: this.approval,
      receipt: z.string().min(1),
      scope_digest: z.string(),
      can_decide: z.boolean(),
    })
    .refine(
      (data) =>
        data.request.id === data.receipt &&
        data.scope_digest === data.request.payload_digest,
      "The review does not match the request.",
    );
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
export type Notice = z.infer<ReturnType<BrowserContract["item"]>>;
export type ReviewDecision = z.infer<
  BrowserContract["inspection"] | BrowserContract["guidance"]
>;
export type PendingApproval = z.infer<BrowserContract["pendingApproval"]>;
export type Approval = z.infer<BrowserContract["approval"]>;
