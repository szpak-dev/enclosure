# Security and approval

Protected operations pass through the security permission boundary.
Enclosure first resolves one actor. Session, bearer, and trusted-envelope actors
use credentials; local development may supply the configured unauthenticated
fallback actor. Credential-authentication failures are rejected before an audit
event is created. For a resolved actor, Enclosure classifies the operation,
creates a payload-bound intent, and records the authorization decision. A denial
stops before execution. An allowed request is bound to its actor and intent, and
its execution outcome is then recorded.

Actors may arrive through an authenticated Django session, a bearer token, or a
trusted internal envelope. HTTP local development supplies a configured local
human actor with wildcard permission when `DEBUG=1` or when every allowed host
is local. Because `DEBUG=1` activates that HTTP actor independently of the host
list, it must never be enabled on a remotely reachable runtime.

MCP uses `SECURITY_MCP_AUTH_REQUIRED` directly. Local-development detection only
chooses its default. Explicitly setting it to `0` supplies the unauthenticated
wildcard MCP actor regardless of `DEBUG` or `ALLOWED_HOSTS`; never use that
setting on a remotely reachable runtime.

Operation classes require distinct permissions:

| Classification | Required permission |
| --- | --- |
| Read | `security.invoke_read` |
| Mutation | `security.invoke_mutation` |
| Destructive | `security.invoke_destructive` |
| Approval decision | Active human session, assignment, `security.invoke_read` and `security.approve_operation` |
| Personal inbox | Active human session and ownership of the delivery |
| Audit | `security.view_audit_event` |

The audit entry is the permission string required by Enclosure's operation
registry. Bearer and trusted actors must carry that exact string; superusers pass
through their wildcard permission. In the current release, Django's automatically
generated session permission is named `security.view_auditevent` and does not
satisfy the registry check for an ordinary session user.

Destructive approval is exact and temporary. The pending request identifies the
actor, operation intent, payload digest, and expiry. Approval is one-time and does
not authorize a changed payload or a later unrelated action.

## Setting up reviewers

Install the locked dependencies with `uv sync --locked` and apply the Security,
Notifications and Axes migrations with `uv run python manage.py migrate`. Use the
Django admin to create an Approvers group with `security.invoke_read` and
`security.approve_operation`. Add active users to that group. Staff and superuser
status are unnecessary. Set passwords locally through Django. No migration
creates a default account. New passwords use Argon2. Existing password hashers
remain available for verification.

Open the application at the Django root and sign in. The Django shell supplies
the session and inbox URLs, page size and CSRF settings. Vite builds the assets
for this shell. `get_session` sets the CSRF cookie. The browser captures the
token on session load and refreshes it after login. Authenticated requests send
the expected account ID in `X-Session-User`. Django checks it against the active
session before execution. The header grants no access. A stale tab must reload
its session and the user must explicitly resubmit any interrupted action.
Axes throttles repeated failed attempts by username and IP address. A locked
login returns HTTP 429 with a generic error and preserves any retry delay.
If the CSRF token changes before sign-in, the browser refreshes the session
and waits for the user to submit again. The browser does not queue decisions,
read changes or sign-out for replay when connectivity returns.

Provision reviewers before accepting new requests. Assignment requires both read
and approval permissions. Approval, rejection and retries take the same lock
for an exact scope. A retry checks for an approved operation to consume before
looking for or creating a pending request, all in one transaction.
A matching retry can assign reviewers to an unassigned request, including
a guidance receipt whose first submission was blocked.

Assignments stay fixed while any member of the assigned cohort exists. If all
assigned accounts are deleted, a matching retry can deliver the pending request
to replacement reviewers. Security explicitly requests reassignment with
`AudienceChange.REASSIGN`. The event retains the original recipient IDs and
each replacement group. Replaying a recorded assignment never restores deleted
deliveries. A new group must be disjoint from all earlier groups. The migration
can recover only replacement recipients whose deliveries still exist.

## Human review

Sign in as a reviewer and open **Security → Pending Approvals** in the sidebar. On a
narrow screen, open the navigation menu first. Select **Review** to inspect an
operation or guidance change. **Refresh** reloads the current page. On later
pages, **Back to first page** returns to the earliest pending requests even if
the current page has emptied. The browser rechecks reviewer permissions when
the tab regains focus or reconnects. If reviewer access changes, the browser
hides the open review or queue while Security checks access again. If Security
denies access and the reviewer stays on that page, the browser retries the read
when reviewer access returns. The original requester can still inspect their
request. Unrelated editor drafts stay open.
Only the notification summary polls every 30 seconds while the signed-in tab
is active.

Security lists pending assignments in order of expiry, 25 per page. The
browser-only `find_pending_approvals` operation checks the signed-in reviewer
and reads assignments directly. The collection at `/api/security/pending-approvals`
is read-only. Each row links to the appropriate decision screen. Its cursor
belongs to that reviewer. Omit `after` to start and follow the next link to
continue. The end cursor identifies the last item reached. Only `has_more`
indicates that another page is available. Closing, consuming or expiring a request removes it
from the next listing. The list works even when notification storage is disabled.
Opening a request here leaves notification read history unchanged.

The bell beside the account menu opens Notifications. Its **Pending** filter
shows delivered notifications for all kinds of outstanding requests. Select
**Open** on an approval notification to follow its review link. The **Unread**
and **All** filters also show informational notices.

The bell counts visible pending requests. Notifications sends Security bounded
groups of delivered IDs and the unread IDs in each group. Security checks
assignments and returns counts using one expiry cutoff for the whole poll.
Opening the drawer leaves read state unchanged. Opening one item records a
read transition with the server time.
Marking it unread preserves the earlier transition. A decision or expiry clears
the pending count for all reviewers without changing anyone’s read history.

Agents can initiate work, inspect their own requests and retry the same operation.
Scripts that previously approved through a bearer token, MCP or the development
actor must hand the returned browser link to an assigned reviewer. The reviewer
inspects the actor, operation, target, digest and expiry. Guidance changes also
require confirmation of the exact reviewed scope and affected projects. After
locking the request, Security locks the assignment and reviewer account and
checks current eligibility again before recording the decision. Only the
original requester can consume the approved operation. A stale decision returns
a conflict and the browser reloads the review.

## Delivering notifications from another app

Declare an immutable `ActionOrigin` with the app label and the action names that
should be stored. Use the app’s action enum. An empty set opts the app out.
Emit an `ActionEvent` inside the source transaction, using the original business
occurrence ID and time and the authorized recipient IDs. The synchronous listener
deduplicates the occurrence and recipients. A conflicting replay or storage error
aborts the transaction.

For an informational notice supply `BulletinContent` with `InlineNotice` or a
trusted, same-origin `NoticeLink`. For workflow requests supply a `NoticeKey`.
The source app owns authorization, state and expiry. Register each workflow in
both `NoticeProvider` enums and bind its `NotificationSource` in `SourceCatalog`
through the Notifications outbound adapter and the owner’s inbound adapter.
Implement summary, list and detail with the same visibility rules. Unknown
provider keys fail validation before storage. Suppressing notification storage
leaves assignments and decisions intact.

The [API reference](../reference/api.md) lists the HTTP operations. Use
`find_notifications` with a filter of `pending`, `unread` or `all` and a limit
from 1 through 100. Follow the advertised next link with its opaque, recipient-scoped
cursor. New deliveries do not shift page boundaries. Mark actions take the
item’s source and item ID. Missing and foreign deliveries both return 404.
MCP excludes browser-only operations before compiling its tools and links.
Personal inbox operations, session management and decisions stay in the browser API.
