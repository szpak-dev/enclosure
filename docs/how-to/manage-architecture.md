# Manage architecture contracts

Accepted diagrams own architectural intent. Modwire provides source observations;
Enclosure does not infer intended architecture from existing code.

1. Author one TreeView and at least one ClassDiagram in each contract unit's set.
2. Resolve diagram constraints and accept exact diagram revisions.
3. Provide explicit placements from every class element to a file element in the
   same unit. A placement names both diagram IDs and both element IDs.
4. Publish the unit's source root, coverage policy, diagrams, placements, and
   exclusions. Accept the immutable publication and bind its exact revision in
   the project's operating contract.
5. Run project health. It compiles the accepted structural contract and compares
   it directly with the same public Modwire Code Map used for analysis reports.

The structural contract covers file paths, class names, properties, methods,
ordered named parameters, and recursive type references. Declared coverage checks
those declarations. Closed coverage also reports unexpected governed files and
class declarations. Unsupported observations remain unverified.

Publications are immutable. To adopt changed diagrams or placements, publish a
new contract version and explicitly update the project's operating-contract
binding.
