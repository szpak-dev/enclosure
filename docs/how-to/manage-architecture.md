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
6. Publish the unit's source root, coverage policy, diagrams, placements,
   exclusions, correspondence configuration, authoring context, and explicit
   facet omissions through `publish_project_architecture_contract`. Accept the
   immutable publication and reference its exact revision in the project's
   operating contract.
7. Run project health. It compiles the accepted structural contract and compares
   it directly with the same public Modwire Code Map used for analysis reports.

The structural contract covers file paths, class names, properties, methods,
ordered named parameters, and recursive type references. Declared coverage checks
those declarations. Closed coverage also reports unexpected governed files and
class declarations. Unsupported observations remain unverified.

Publications are immutable. To adopt changed diagrams or placements, publish a
new contract version and explicitly update the project's operating-contract
binding.

## Declaring a closed choice

For a named type that permits a fixed set of alternatives, include the
`uml.core` constructor `Choice` in the published model with minimum arity
two and an unbounded maximum. On the zero-arity nominal declaration, set
`alternatives` to the identities of its permitted types. For example, a
`Receipt` can list `Started` and `Finished`. Use `Receipt` in the ClassDiagram.

Supply a scoped correspondence for each project-defined alternative at the
property, parameter, or result where the choice is used. Conformance verifies
the exact set in any order. An extra or missing mapped alternative is a
mismatch. An alternative with insufficient evidence leaves the check unverified.

## Migrating an existing project

For a contract pinned to Python profile 5, update the Python scopes and
nominal bindings to profile 6 with its exact digest. Recompute the affected
configuration digests, publish the replacement contract, activate it, and
run a fresh health check. A database migration cannot update these pins.

Database migrations create storage for universal models, authoring contexts, and
typed evidence; they do not choose a project's model, placements, or type
correspondences. Older architecture publications are rejected by the new
contract. Preserve the existing diagrams, initialize their authoring model,
correct their typed declarations through command batches, and publish and
activate a new architecture contract using the steps above.

Use the [public API reference](../reference/api.md) for HTTP routes and matching
MCP operations. Reload revisions after each write. Unverified findings identify
unsupported observations or correspondences that have not been established;
they must not be treated as successful matches.
