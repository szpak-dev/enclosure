# Architecture as an executable promise

Mermaiden supplies typed, revisioned diagram snapshots. An accepted architecture
publication assigns exact TreeView and ClassDiagram revisions to governed units,
records explicit class-to-file placements, and identifies coverage exclusions.
Enclosure compiles those declarations into an expected structural contract.

Modwire's public Code Map supplies observed files and declarations. Enclosure
binds classes by exact file and name, then compares properties, methods, ordered
parameters, and recursive type references. The health worker shares that Code Map
with Modwire's configured architecture analyses.

The comparison does not interpret framework conventions, inheritance,
relationships, annotations, visibility, or runtime behavior. Missing declared
types and unsupported observations have distinct outcomes. Incomplete evidence
cannot become a successful comparison.

Accepted diagrams define the intended structure. The Code Map describes the
observed source.
