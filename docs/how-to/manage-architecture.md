# Manage architecture contracts

Accepted diagrams own architectural intent. Modwire provides source observations;
Enclosure does not infer intended architecture from existing code.

1. Publish a universal type model with `publish_universal_model`. Include the
   complete core vocabulary and the project's nominal types and type parameters.
   ClassDiagram types use this vocabulary, not source-language expressions.
2. Create the TreeView and ClassDiagrams in each contract unit's diagram set.
   Initialize the set with `initialize_authoring_model`, supplying the model
   revision and explicit class-element-to-model bindings. For new ClassDiagrams,
   create an empty diagram, bind its planned class elements, then apply commands.
3. Use `apply_diagram_command_batch` to author the diagrams. Resolve constraints
   and accept exact revisions. To replace a model or its bindings, use
   `bind_authoring_model` with the current context revision.
4. Provide explicit placements from every class element to a TreeView file
   element in the same unit. Each placement identifies both diagrams and elements,
   the language scope, and the source class's enclosing owner chain. Multiple
   classes may share a file, and multiple diagrams may depict the same class.
   Each unit must contain files and class declarations. Declare each relative
   file path once across the unit's TreeViews.
5. Configure language scopes with exact correspondence profile pins and explicit
   scan policies. Supply scoped nominal correspondences for project types. Keep
   these policies separate from coverage exclusions and analysis-report filters.
6. Submit one `inventory` alongside `units` through
   `publish_project_architecture_contract`. Each unit supplies its source root,
   diagrams, placements, correspondence configuration, authoring context and
   explicit facet omissions. Review the compiled manifest, then reference the
   exact publication revision in the project's operating contract.
7. Run project health. It compiles the accepted structural contract and compares
   it directly with the same public Modwire Code Map used for analysis reports.

The structural contract covers file paths, class names, properties, methods,
ordered named parameters, and recursive type references. Unsupported
observations remain unverified.

## Set the inventory boundary

Choose `declared` to check the design's assertions and report inventory counts.
Choose `closed` to also detect unexpected files and declarations across all
units. Include each governed package even when no diagram covers it yet.
Repeated views share coverage and retain their own member checks.

For example, the following `inventory` governs a single package. The unit's
`python` scope must use the same root.

```json
{
  "coverage": "closed",
  "roots": [
    {"key": "orders", "source_root": "src/orders", "scope_keys": ["python"]}
  ],
  "file_scan_policy": {"excluded_patterns": [], "follow_symlinks": false},
  "exclusions": [],
  "excluded_directories": [],
  "file_only": [
    {"path": "src/orders/receipt.html", "reason": "Receipt template"}
  ]
}
```

Use disjoint workspace-relative roots. Assign every published scope to its
exact root, with one scope per language there. Closed coverage requires
unfiltered file and language scans. Supply a reason for each excluded path
(`path`), excluded directory segment (`name`) or file-only asset (`path`).
File-only assets still need TreeView entries. Any observed declarations in
those files still count.

Publications are immutable. To adopt changed diagrams or placements, publish a
new contract version and explicitly update the project's operating-contract
binding.

## Declaring a closed choice

For a named type that permits a fixed set of alternatives, include the
`uml.core` constructor `Choice` in the published model with minimum arity
two and an unbounded maximum. On the zero-arity nominal declaration, set
`alternatives` to the identities of its permitted types. For example, a
`Receipt` can list `Started` and `Finished`. Use `Receipt` in the ClassDiagram.

For an inline `Choice`, supply at least two distinct concrete types. Fully
applied generics such as `Choice<Sequence<String>, Sequence<Integer>>` are
valid. List alternatives directly, without nesting another choice as an
alternative. Named choices still require zero-arity type identities.

Supply a scoped correspondence for each project-defined alternative at the
property, parameter, or result where the choice is used. Conformance verifies
the exact set in any order. An extra or missing mapped alternative is a
mismatch. An alternative with insufficient evidence leaves the check unverified.

## Migrating an existing project

When upgrading from 5.x, retain the accepted diagram revisions and placements.
Remove `coverage`, `file_scan_policy` and `exclusions` from each unit. Reconcile
them into the single inventory above, converting exclusions to workspace paths.
Update scope roots and recompute affected correspondence digests. Publish the
replacement and verify the manifest before rebinding. Run a fresh health check
and review the inventory counts, findings and omissions. Historical publications
remain stored. The database migration retires cached results and leaves
replacement policy decisions to the project.

For a contract pinned to Python profile 5, update the Python scopes and
nominal bindings to profile 6 with its exact digest. Recompute the affected
configuration digests, publish the replacement contract, activate it, and
run a fresh health check. A database migration cannot update these pins.

For diagrams that predate universal types, initialize their authoring model,
correct their typed declarations through command batches, and publish and
activate a new architecture contract using the steps above.

Use the [public API reference](../reference/api.md) for HTTP routes and matching
MCP operations. Reload revisions after each write. Unverified findings identify
unsupported observations or correspondences that have not been established;
they must not be treated as successful matches.
