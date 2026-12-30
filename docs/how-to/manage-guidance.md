# Manage guidance and operating contracts

Guidance starts as a record. An operating contract publishes an immutable ordered
set of mandatory guidance references, and a project binding selects the effective
contract revision.

1. Create record tags and a category whose JSON Schema owns the content shape.
2. Create the guidance records with provenance-bearing resources where needed.
3. Create an operating contract with a stable authority.
4. Preview a revision containing at least one mandatory guidance reference
   with `preview_operating_contract_revision`. Review the impact, obtain any
   required approval and publish the same proposal with its receipt.
5. Use `preview_operating_contract_binding` to review the selected version
   and update policy. After review, bind the project with the receipt and
   either `pinned` or `follow-latest`.
6. Add eligible optional records through `replace_guidance_scopes`.
7. Describe prerequisites, containment, refinement, and escalation through
   `replace_guidance_relationships`.
8. Call `get_workspace_context` with representative tasks and inspect the receipt.

Replacing scopes or relationships replaces the complete project collection. Read
the current collection first and submit the intended complete result. A record
referenced by a published operating contract cannot be deleted.

Use `pinned` when a project must remain on one reviewed revision. Use
`follow-latest` only when the contract owner and project have agreed that later
publications become effective without replacing the binding.

## Review a shared change

Open the review returned by the preview operation. Check the named sources,
including removals, and inspect each affected project. Two records can share
a title and a version number. Open their individual links to compare them.
For a binding, check the effective version as well as the requested version.
Use workspace paths to distinguish projects with the same name. Follow the
current and proposed contract links to check a rebind. When two policies
share an authority and revision, download the reference lists and compare
the targets at the numbered positions. An approved publication advances
projects that follow the latest version. Pinned projects keep their version.

Removing a scope or relationship stops routing through it. Projects retains
the association for review while the project and record exist. Removing all
routes therefore cannot turn a protected change into an unreviewed save.
Migration 0016 recovers earlier scope and relationship assignments from
saved review evidence. It does not reactivate those routes. A record created
before routing history was retained may also have had unrecorded consumers.
Its review marks that history as incomplete and requires human approval,
even when the list of known projects is empty. This also applies to older
private records because they cannot be reliably distinguished.

## Publish a schema used by guidance

Submit the schema from the category editor. If any record in the category
has guidance authority or incomplete history, the schema stays unchanged
and the server returns a review link. Check the schema diff, affected records
and projects. After a signed-in reviewer approves, retry the same request as
the original actor. Changes to the schema, affected record versions or
project audience require a fresh review.

An approved publication preserves existing record contents and their assigned
schema versions. Mandatory guidance on an older schema will make workspace
context incomplete until it is updated and republished. Plan that work before
approving the change.

If the MCP presentation reports incomplete guidance, stop and follow its
record reads. Use the revision-pinned content pages until you have read all
selected guidance. A presentation limit does not authorize shortening a record.
