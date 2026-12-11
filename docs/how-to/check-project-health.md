# Check project health

Resolve the workspace, then call `check_project_health` with its project and
workspace identifiers. The project must have a bound architecture contract with
explicit class-to-file placements; see [Manage architecture contracts](manage-architecture.md).

The report contains boundary and guidance findings plus a typed structural
comparison, including contract and source digests. Use `read_project_health_findings`
for general findings and `read_architecture_health_findings` for structural
findings. Structural findings, receipts, and evidence are read from stored
results using `read_architecture_health_findings`,
`read_architecture_health_receipts`, and `read_architecture_health_evidence`.
These pages require `expected_revision` and check freshness without rerunning
analysis. If the stored result is stale, run project health again and use its
new revision.

A structural comparison conforms only when both failure and unverified counts
are zero. Missing, duplicate, mismatched, and unexpected declarations fail the
gate. Missing authored types fail; unsupported types or incomplete required
observation capabilities remain unverified and also prevent a passing gate.

Project health is capacity bounded. A request returns HTTP 503 when all
worker slots are busy. The architecture worker has an overall deadline and a
bootstrap cap; disconnecting clients cancel the active worker. Guidance and
final project-input checks run after architecture evaluation.
