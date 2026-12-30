# Manage records

Records store typed engineering knowledge together with classification and source
material.

1. Create a tag for each stable classification needed by search or guidance.
2. Create a category with a JSON Schema Draft 2020-12 content contract.
3. Create the record with validated JSON content, tag assignments, and optional
   source resources.
4. Read the compact record first, then follow revision-pinned content and resource
   links for large bodies.
5. Use semantic search when a natural-language task is more useful than category
   or tag enumeration.

Category schema revisions are immutable once referenced. Updating a referenced
schema publishes its next version instead of changing the contract behind existing
records. Read operations are bounded so large guidance bodies do not crowd task
context.

## Edit without losing previous saves

Open the latest revision and keep the draft until the save succeeds. In the
browser, review the proposed changes, including any removed fields, tags and
files. If another writer saved first, compare their version with your draft
before submitting a new preview.

API and MCP clients must send a complete replacement. Include the numeric
record revision as `expected_revision` and every source file in `resources`.
An empty list removes all files. Omitting the list fails validation.
Call `preview_record_update`, inspect the result and obtain any required
human approval. Send the unchanged proposal with its single-use `receipt`
to `update_record`. On `record_revision_stale`, read the latest record and
reconcile your edits before previewing again.

## Inspect and restore

Open **Version history** or call `find_record_versions`. Read all pages of
`read_record_snapshot` for the chosen version. The snapshot includes the
original content, classification, assigned schema version and source files.
The history migration starts with the state stored at upgrade time. It
cannot recover earlier overwrites.

Use `preview_record_restore` with the version you want and the current
record's `expected_revision`. After review, call `restore_record` with the
same inputs and receipt. Restoration appends a new version. If a referenced
category, schema or tag is unavailable, the saved snapshot remains readable.

Permanent deletion removes the record and its entire history. Use
`preview_record_delete` and supply the expected revision and receipt to
`delete_record`. Destructive permission and one-time approval are required.
Records published in an operating contract cannot be deleted.
