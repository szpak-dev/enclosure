import { http, HttpResponse } from "msw";
import {
  ActorKind,
  ApprovalState,
  Decision,
  ResourceClass,
  type PendingApproval,
} from "../../src/client/BrowserContract";
import { sessionHandlers } from "../SessionHandlers";
import { shell } from "../SessionFixtures";
import { sirenFixtures as siren } from "../SirenFixtures";
import { rootDocument, SIREN_HEADERS as headers } from "./AppStoryFixtures";

export class ApprovalFixtures {
  readonly shell = {
    ...shell,
    approvalsTarget: "/siren/security/pending-approvals",
  };
  readonly operationPath =
    "/siren/security/approval-requests/example-operation";
  readonly guidancePath =
    "/siren/security/approval-requests/guidance-reviews/example-change";
  readonly linkedPath = "/siren/security/approval-requests/example-change";
  readonly operation: PendingApproval = {
    id: "example-operation",
    actor_kind: ActorKind.Service,
    actor_id: "example-service",
    operation_id: "delete_diagram_set",
    target: "/diagram-sets/example-architecture",
    requested_at: "2030-01-02T09:00:00Z",
    expires_at: "2030-01-02T10:00:00Z",
    browser: "#" + this.operationPath,
  };
  readonly guidance: PendingApproval = {
    id: "example-change",
    actor_kind: ActorKind.Human,
    actor_id: "example-author",
    operation_id: "record.update",
    target: "Example review policy",
    requested_at: "2030-01-02T09:15:00Z",
    expires_at: "2030-01-02T10:15:00Z",
    browser: "#" + this.guidancePath,
  };
  readonly digest = "a".repeat(64);
  readonly approvalPath = this.operationPath + "/approvals";
  readonly rejectionPath = this.linkedPath + "/rejections";
  readonly next = this.shell.approvalsTarget + "?after=" + this.operation.id;

  operationState = ApprovalState.Pending;
  guidanceState = ApprovalState.Pending;

  reset(): void {
    this.operationState = ApprovalState.Pending;
    this.guidanceState = ApprovalState.Pending;
    window.history.replaceState({}, "", "#" + this.shell.approvalsTarget);
  }

  queue(items: PendingApproval[], page: "only" | "first" | "last"): Response {
    const properties = {
      first_page: page !== "last",
      has_more: page === "first",
      end_cursor:
        page === "first" || items.length === 0
          ? this.operation.id
          : this.guidance.id,
    };
    return HttpResponse.json(
      siren.entity(
        ["collection", ResourceClass.PendingApproval],
        "Pending approvals",
        properties,
        properties.has_more
          ? [siren.link(this.next, ["next"], "Next approvals")]
          : [],
        items.map((item) =>
          siren.embeddedEntity(
            [ResourceClass.PendingApproval],
            ["item"],
            item.operation_id,
            item,
            [],
          ),
        ),
        [],
      ),
      { headers },
    );
  }

  inspection(): Response {
    const pending = this.operationState === ApprovalState.Pending;
    return HttpResponse.json(
      siren.entity(
        [ResourceClass.Approval],
        "Approval request",
        {
          ...this.operation,
          state: this.operationState,
          payload_digest: this.digest,
          can_decide: pending,
        },
        [siren.link(this.operationPath, ["self"], "Request")],
        [],
        pending
          ? [
              siren.action(
                Decision.Approve,
                "Approve",
                this.approvalPath,
                "POST",
                [],
              ),
              siren.action(
                Decision.Reject,
                "Reject",
                this.operationPath + "/rejections",
                "POST",
                [],
              ),
            ]
          : [],
      ),
      { headers },
    );
  }

  review(scopeDigest: string): Response {
    const pending = this.guidanceState === ApprovalState.Pending;
    return HttpResponse.json(
      siren.entity(
        [ResourceClass.Guidance],
        "Guidance review",
        {
          request: {
            ...this.guidance,
            state: this.guidanceState,
            payload_digest: this.digest,
          },
          can_decide: pending,
          requires_approval: true,
          receipt: this.guidance.id,
          browser: this.guidance.browser,
          scope_digest: scopeDigest,
          change: {
            operation: this.guidance.operation_id,
            target: this.guidance.target,
            payload_digest: "b".repeat(64),
            differences: ["Example policy now requires a reviewer."],
            previous_references: [],
            references: [],
            proposed_bindings: [],
            sources: [],
          },
          impact: {
            projects: [
              {
                id: "example-project",
                title: "Example workspace",
                href: "#/siren/projects/example-project",
                workspaces: ["/example/workspace"],
                effects: ["Example policy applies to all proposals."],
              },
            ],
            contracts: {},
            bindings: [],
            revisions: [],
            relationships: [],
            scopes: [],
          },
        },
        [siren.link(this.linkedPath, ["item"], "Request")],
        [],
        pending
          ? [
              siren.action(
                Decision.Confirm,
                "Confirm",
                this.guidancePath + "/approve",
                "POST",
                [siren.field("scope_digest", "Scope digest", "text")],
              ),
            ]
          : [],
      ),
      { headers },
    );
  }

  readonly handlers = [
    http.get(shell.sirenRoot, () =>
      HttpResponse.json(
        {
          ...rootDocument,
          links: [
            ...rootDocument.links,
            {
              href: this.shell.approvalsTarget,
              rel: ["collection"],
              title: "Pending Approvals",
            },
          ],
        },
        { headers },
      ),
    ),
    http.get(shell.summaryTarget, () => {
      const pending = [this.operationState, this.guidanceState].filter(
        (state) => state === ApprovalState.Pending,
      );
      return HttpResponse.json(
        {
          class: ["summary"],
          properties: { pending_count: pending.length, unread_count: 2 },
        },
        { headers },
      );
    }),
    http.get(this.shell.approvalsTarget, () =>
      this.queue([this.operation, this.guidance], "only"),
    ),
    http.get(this.operationPath, () => this.inspection()),
    http.get(this.guidancePath, () => this.review(this.digest)),
    http.get(this.linkedPath, () =>
      HttpResponse.json(
        siren.entity(
          [ResourceClass.Approval],
          "Approval request",
          {
            ...this.guidance,
            payload_digest: this.digest,
            state: this.guidanceState,
            can_decide: false,
          },
          [],
          [],
          [
            siren.action(
              Decision.Reject,
              "Reject",
              this.rejectionPath,
              "POST",
              [],
            ),
          ],
        ),
        { headers },
      ),
    ),
    http.post(this.rejectionPath, () => {
      this.guidanceState = ApprovalState.Rejected;
      return this.review(this.digest);
    }),
    http.post(this.approvalPath, () => {
      this.operationState = ApprovalState.Approved;
      return this.inspection();
    }),
    ...sessionHandlers,
  ];
}
