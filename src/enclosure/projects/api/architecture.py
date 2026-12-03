from enum import StrEnum
from typing import Annotated, Literal

from modwire.application import DeclarationIdentity, SourceTypeKind
from pydantic import BaseModel, ConfigDict, Field, RootModel


class ArchitectureClassPlacementInput(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    class_diagram_id: str = Field(description="Accepted ClassDiagram containing the placed class.")
    class_element_id: str = Field(description="Exact class element identifier within the accepted ClassDiagram.")
    tree_diagram_id: str = Field(description="Accepted TreeView containing the destination file.")
    file_element_id: str = Field(description="Exact file element identifier within the accepted TreeView.")
    scope_key: str = Field(min_length=1, description="Published language scope owning this source declaration.")
    source_owner: tuple[Annotated[str, Field(pattern="^\\S(?:[\\s\\S]*\\S)?$")], ...] = Field(
        description="Exact lexical owner chain enclosing the source class."
    )


class ArchitectureClassPlacement(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    class_diagram_id: str = Field(description="Accepted ClassDiagram containing the placed class.")
    class_element_id: str = Field(description="Exact class element identifier within the accepted ClassDiagram.")
    tree_diagram_id: str = Field(description="Accepted TreeView containing the destination file.")
    file_element_id: str = Field(description="Exact file element identifier within the accepted TreeView.")
    scope_key: str = Field(min_length=1, description="Published language scope owning this source declaration.")
    source_owner: tuple[Annotated[str, Field(pattern="^\\S(?:[\\s\\S]*\\S)?$")], ...] = Field(
        description="Exact lexical owner chain enclosing the source class."
    )


class ArchitectureAssertionKind(StrEnum):
    FILE = "file"
    CLASS = "class"
    PROPERTY = "property"
    METHOD = "method"
    COVERAGE = "coverage"


class ArchitectureAssertion(BaseModel, frozen=True):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    kind: ArchitectureAssertionKind = Field(description="Structural requirement represented by this assertion.")


class ModelIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    namespace: str = Field(min_length=1, description="Case-sensitive namespace owning the universal declaration.")
    key: str = Field(min_length=1, description="Stable declaration key within its namespace.")


class ClassAssertion(ArchitectureAssertion, frozen=True):
    identity: ModelIdentity = Field(description="Universal nominal identity assigned to this independent class view.")
    unit_key: str = Field(description="Contract unit that owns this assertion.")
    kind: Literal[ArchitectureAssertionKind.CLASS] = Field(
        default=ArchitectureAssertionKind.CLASS,
        description="Discriminator selecting the structural assertion, difference, or finding variant.",
    )
    diagram_id: str = Field(description="Identifier of the accepted source diagram.")
    element_id: str = Field(description="Stable element identifier inside the accepted diagram.")
    name: str = Field(description="Exact declared name; aliases and spelling variants are not normalized.")


class ArchitectureContractCoverage(StrEnum):
    CLOSED = "closed"
    DECLARED = "declared"


class RelativeSourcePath(RootModel[str]):
    model_config = ConfigDict(frozen=True)
    root: str = Field(min_length=1, pattern="^[^\\\\\\x00]+$", description="Normalized workspace-relative POSIX path.")


class CoverageAssertion(ArchitectureAssertion, frozen=True):
    unit_key: str = Field(description="Contract unit governed by this coverage requirement.")
    kind: Literal[ArchitectureAssertionKind.COVERAGE] = Field(
        default=ArchitectureAssertionKind.COVERAGE, description="Explicit coverage requirement."
    )
    coverage: ArchitectureContractCoverage = Field(description="Declared-only or closed source inventory coverage.")
    root: RelativeSourcePath = Field(description="Exact source root governed by this coverage assertion.")


class FileAssertion(ArchitectureAssertion, frozen=True):
    unit_key: str = Field(description="Contract unit that owns this assertion.")
    kind: Literal[ArchitectureAssertionKind.FILE] = Field(
        default=ArchitectureAssertionKind.FILE,
        description="Discriminator selecting the structural assertion, difference, or finding variant.",
    )
    diagram_id: str = Field(description="Identifier of the accepted source diagram.")
    element_id: str = Field(description="Stable element identifier inside the accepted diagram.")
    path: RelativeSourcePath = Field(description="Normalized relative path of the declared file or coverage exclusion.")


class ClassAssertionReference(BaseModel, frozen=True):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    kind: Literal[ArchitectureAssertionKind.CLASS] = Field(
        default=ArchitectureAssertionKind.CLASS, description="Reference to one independent class depiction."
    )
    unit_key: str = Field(description="Contract unit containing the class assertion.")
    diagram_id: str = Field(description="ClassDiagram containing this class depiction.")
    element_id: str = Field(description="Class element within that ClassDiagram.")


class TypeReference(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    declaration: ModelIdentity = Field(description="Registered universal declaration referenced by this type.")
    arguments: tuple["TypeReference", ...] = Field(description="Ordered recursive universal type arguments.")


class TypeRequirementKind(StrEnum):
    NOT_ASSERTED = "not_asserted"
    ASSERTED = "asserted"


class AssertedType(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    kind: Literal[TypeRequirementKind.ASSERTED] = Field(
        default=TypeRequirementKind.ASSERTED, description="The universal type must be verified."
    )
    reference: TypeReference = Field(description="Required recursive universal type.")


class TypeNotAsserted(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    kind: Literal[TypeRequirementKind.NOT_ASSERTED] = Field(
        default=TypeRequirementKind.NOT_ASSERTED, description="The type facet is explicitly omitted."
    )


class TypeRequirement(RootModel[Annotated[TypeNotAsserted | AssertedType, Field(discriminator="kind")]]):
    model_config = ConfigDict(frozen=True)


class ParameterContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    position: int = Field(ge=0, description="Zero-based position in the required parameter sequence.")
    name: str = Field(min_length=1, description="Exact required parameter name.")
    type: TypeRequirement = Field(description="Asserted or explicitly omitted parameter type.")


class ResultRequirementKind(StrEnum):
    NOT_ASSERTED = "not_asserted"
    VALUE = "value"
    NO_VALUE = "no_value"


class NoResultValue(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    kind: Literal[ResultRequirementKind.NO_VALUE] = Field(
        default=ResultRequirementKind.NO_VALUE, description="Positive evidence of no result value is required."
    )


class ResultNotAsserted(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    kind: Literal[ResultRequirementKind.NOT_ASSERTED] = Field(
        default=ResultRequirementKind.NOT_ASSERTED, description="Result facets are explicitly omitted."
    )


class ResultValue(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    kind: Literal[ResultRequirementKind.VALUE] = Field(
        default=ResultRequirementKind.VALUE, description="A result value with an asserted type is required."
    )
    type: TypeReference = Field(description="Required universal result type.")


class ResultRequirement(
    RootModel[Annotated[ResultNotAsserted | ResultValue | NoResultValue, Field(discriminator="kind")]]
):
    model_config = ConfigDict(frozen=True)


class OperationContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    position: int = Field(ge=0, description="Revision-scoped position of the operation in its diagram class.")
    name: str = Field(min_length=1, description="Exact required operation name.")
    parameters: tuple[ParameterContract, ...] = Field(description="Ordered required parameters.")
    result: ResultRequirement = Field(description="Required value, no-result or explicitly omitted result.")


class MethodAssertion(ArchitectureAssertion, frozen=True):
    kind: Literal[ArchitectureAssertionKind.METHOD] = Field(
        default=ArchitectureAssertionKind.METHOD,
        description="Discriminator selecting the structural assertion, difference, or finding variant.",
    )
    owner: ClassAssertionReference = Field(description="Exact class assertion that owns this operation.")
    operation: OperationContract = Field(
        description="Revision-scoped operation with ordered parameters and result requirements."
    )


class PropertyAssertion(ArchitectureAssertion, frozen=True):
    kind: Literal[ArchitectureAssertionKind.PROPERTY] = Field(
        default=ArchitectureAssertionKind.PROPERTY,
        description="Discriminator selecting the structural assertion, difference, or finding variant.",
    )
    owner: ClassAssertionReference = Field(description="Exact class assertion that owns this property.")
    name: str = Field(description="Exact declared name; aliases and spelling variants are not normalized.")
    type: TypeRequirement = Field(description="Accepted named type and its ordered generic arguments.")


class ArchitectureAssertionDocument(
    RootModel[
        Annotated[
            FileAssertion | ClassAssertion | PropertyAssertion | MethodAssertion | CoverageAssertion,
            Field(discriminator="kind"),
        ]
    ]
):
    root: FileAssertion | ClassAssertion | PropertyAssertion | MethodAssertion | CoverageAssertion = Field(
        discriminator="kind"
    )


class ArchitectureContractExclusionContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    path: RelativeSourcePath = Field(description="Normalized relative path of the declared file or coverage exclusion.")
    reason: str = Field(description="Explicit rationale for excluding the relative path from coverage.")


class ArchitectureDiagramRevision(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    diagram_id: str = Field(description="Identifier of the accepted source diagram.")
    diagram_revision: int = Field(description="Exact accepted revision of the source diagram.")


class ProfileRevision(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    profile_id: str = Field(description="Profile id carried by ProfileRevision.")
    version: str = Field(description="Version carried by ProfileRevision.")
    digest: str = Field(description="Digest carried by ProfileRevision.")


class SourceVersionKind(StrEnum):
    KNOWNSOURCEVERSION = "KnownSourceVersion"
    UNKNOWNSOURCEVERSION = "UnknownSourceVersion"


class KnownSourceVersion(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    kind: Literal[SourceVersionKind.KNOWNSOURCEVERSION] = Field(
        default=SourceVersionKind.KNOWNSOURCEVERSION, description="Selects the KnownSourceVersion variant."
    )
    value: str = Field(description="Value carried by KnownSourceVersion.")


class UnknownSourceVersion(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    kind: Literal[SourceVersionKind.UNKNOWNSOURCEVERSION] = Field(
        default=SourceVersionKind.UNKNOWNSOURCEVERSION, description="Selects the UnknownSourceVersion variant."
    )


class SourceVersion(RootModel[Annotated[KnownSourceVersion | UnknownSourceVersion, Field(discriminator="kind")]]):
    model_config = ConfigDict(frozen=True)


class LanguageScope(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    key: str = Field(min_length=1, description="Key carried by LanguageScope.")
    root: RelativeSourcePath = Field(description="Root carried by LanguageScope.")
    profile: ProfileRevision = Field(description="Profile carried by LanguageScope.")
    language: str = Field(min_length=1, description="Language carried by LanguageScope.")
    language_version: SourceVersion = Field(description="Language version carried by LanguageScope.")
    dialect: SourceVersion = Field(description="Dialect carried by LanguageScope.")


class SourceNameReference(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    scope_key: str = Field(description="Scope key carried by SourceNameReference.")
    path: RelativeSourcePath = Field(description="Path carried by SourceNameReference.")
    owners: tuple[str, ...] = Field(description="Owners carried by SourceNameReference.")
    name: str = Field(description="Name carried by SourceNameReference.")


class NominalCorrespondence(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    id: str = Field(description="Id carried by NominalCorrespondence.")
    universal_identity: ModelIdentity = Field(description="Universal identity carried by NominalCorrespondence.")
    source: SourceNameReference = Field(description="Source carried by NominalCorrespondence.")
    profile: ProfileRevision = Field(description="Profile carried by NominalCorrespondence.")


class CorrespondenceConfiguration(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    model_revision: str = Field(min_length=1, description="Exact immutable universal model revision.")
    vocabulary_revision: str = Field(min_length=1, description="Version fixing the universal vocabulary meanings.")
    scopes: tuple[LanguageScope, ...] = Field(
        min_length=1, description="Explicit language scopes with pinned profiles."
    )
    nominal_bindings: tuple[NominalCorrespondence, ...] = Field(
        description="Accepted use-site nominal correspondences."
    )
    digest: str = Field(min_length=1, description="SHA-256 of the canonical configuration excluding this digest.")


class DeclarationModelBinding(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    diagram_id: str = Field(min_length=1, description="Enclosure diagram ID owning the class depiction.")
    class_element_id: str = Field(min_length=1, description="Exact class element ID within the owning diagram.")
    identity: ModelIdentity = Field(description="Registered nominal identity assigned to this depiction.")


class ArityLimitKind(StrEnum):
    FINITE = "finite"
    UNBOUNDED = "unbounded"


class FiniteArity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    kind: Literal[ArityLimitKind.FINITE] = Field(
        default=ArityLimitKind.FINITE, description="A finite generic argument limit."
    )
    value: int = Field(ge=0, description="Maximum number of ordered type arguments.")


class UnboundedArity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    kind: Literal[ArityLimitKind.UNBOUNDED] = Field(
        default=ArityLimitKind.UNBOUNDED, description="No upper generic argument limit."
    )


class ArityLimit(RootModel[Annotated[FiniteArity | UnboundedArity, Field(discriminator="kind")]]):
    model_config = ConfigDict(frozen=True)


class TypeArity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    minimum: int = Field(ge=0, description="Minimum number of ordered type arguments.")
    maximum: ArityLimit = Field(description="Finite or explicitly unbounded upper argument limit.")


class TypeDeclarationKind(StrEnum):
    PRIMITIVE = "primitive"
    NOMINAL = "nominal"
    PARAMETER = "parameter"
    CONSTRUCTOR = "constructor"


class TypeDeclaration(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    identity: ModelIdentity = Field(description="Stable semantic identity of this type declaration.")
    name: str = Field(pattern="^[A-Za-z_][A-Za-z0-9_]*$", description="Language-neutral diagram type name.")
    kind: TypeDeclarationKind = Field(description="Universal declaration category.")
    parameters: tuple[ModelIdentity, ...] = Field(description="Ordered identities of nominal generic parameters.")
    arity: TypeArity = Field(description="Permitted number of ordered generic arguments.")


class UniversalContractModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    revision: str = Field(min_length=1, description="Content digest of this immutable universal model.")
    types: tuple[TypeDeclaration, ...] = Field(description="Complete registry of universal type declarations.")


class DiagramAuthoringContext(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    revision: str = Field(min_length=1, description="Digest pinning the complete authoring context.")
    model: UniversalContractModel = Field(description="Immutable model governing this diagram set.")
    bindings: tuple[DeclarationModelBinding, ...] = Field(description="Explicit diagram/class-to-model assignments.")


class DiagramFacet(StrEnum):
    TYPE = "type"
    RESULT = "result"


class DiagramMemberKind(StrEnum):
    PROPERTY = "property"
    OPERATION = "operation"
    PARAMETER = "parameter"


class DiagramOperationReference(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    kind: Literal[DiagramMemberKind.OPERATION] = Field(
        default=DiagramMemberKind.OPERATION, description="A revision-scoped operation."
    )
    position: int = Field(ge=0, description="Zero-based operation position within the class depiction.")
    name: str = Field(min_length=1, description="Exact operation name at the selected position.")


class DiagramParameterReference(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    kind: Literal[DiagramMemberKind.PARAMETER] = Field(
        default=DiagramMemberKind.PARAMETER, description="A revision-scoped operation parameter."
    )
    operation_position: int = Field(ge=0, description="Zero-based owning operation position.")
    position: int = Field(ge=0, description="Zero-based parameter position within the operation.")
    name: str = Field(min_length=1, description="Exact parameter name at the selected position.")


class DiagramPropertyReference(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    kind: Literal[DiagramMemberKind.PROPERTY] = Field(
        default=DiagramMemberKind.PROPERTY, description="An exact property name."
    )
    name: str = Field(min_length=1, description="Property name within its class depiction.")


class DiagramMemberReference(
    RootModel[
        Annotated[
            DiagramPropertyReference | DiagramOperationReference | DiagramParameterReference,
            Field(discriminator="kind"),
        ]
    ]
):
    model_config = ConfigDict(frozen=True)


class DiagramFacetCoordinate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    diagram_id: str = Field(min_length=1, description="Exact Enclosure diagram ID.")
    diagram_revision: int = Field(ge=1, description="Exact diagram revision containing the selected facet.")
    class_element_id: str = Field(min_length=1, description="Owning class depiction element ID.")
    member: DiagramMemberReference = Field(description="Exact revision-scoped member coordinate.")
    facet: DiagramFacet = Field(description="Type or complete result facet being selected.")


class OmittedDiagramFacet(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    coordinate: DiagramFacetCoordinate = Field(description="Exact diagram facet intentionally omitted from assertions.")
    reason: str = Field(
        min_length=1, pattern="\\S", description="Explicit reason for omitting this otherwise declared facet."
    )


class ArchitectureContractManifestUnit(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    key: str = Field(description="Stable contract-unit identifier within the publication.")
    source_root: RelativeSourcePath = Field(description="Normalized project-relative source root governed by the unit.")
    coverage: ArchitectureContractCoverage = Field(
        description="Whether comparison verifies declared elements only or also rejects undeclared files and classes."
    )
    diagram_revisions: tuple[ArchitectureDiagramRevision, ...] = Field(
        description="Exact diagram revisions compiled into this contract unit."
    )
    placements: tuple[ArchitectureClassPlacement, ...] = Field(
        description="Accepted explicit mappings from class elements to file elements."
    )
    exclusions: tuple[ArchitectureContractExclusionContract, ...] = Field(
        description="Unit-relative paths excluded from coverage with their accepted rationale."
    )
    correspondence: CorrespondenceConfiguration = Field(description="Pinned scope and correspondence configuration.")
    authoring: DiagramAuthoringContext = Field(description="Exact authoring context compiled into this unit.")
    omitted_facets: tuple[OmittedDiagramFacet, ...] = Field(
        description="Explicit revision-scoped omitted requirements."
    )
    assertions: tuple[ArchitectureAssertionDocument, ...] = Field(
        description="Typed file, class, property, and method assertions compiled from accepted diagrams."
    )


class ArchitectureComparisonConclusion(StrEnum):
    CONFORMS = "conforms"
    DOES_NOT_CONFORM = "does_not_conform"
    UNVERIFIED = "unverified"


class FactValueKind(StrEnum):
    NAMEFACT = "NameFact"
    TYPEFACT = "TypeFact"
    PARAMETERSFACT = "ParametersFact"
    RESULTFACT = "ResultFact"
    EXISTENCEFACT = "ExistenceFact"


class ExistenceFact(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    kind: Literal[FactValueKind.EXISTENCEFACT] = Field(
        default=FactValueKind.EXISTENCEFACT, description="Selects the ExistenceFact variant."
    )
    present: bool = Field(description="Present carried by ExistenceFact.")


class NameFact(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    kind: Literal[FactValueKind.NAMEFACT] = Field(
        default=FactValueKind.NAMEFACT, description="Selects the NameFact variant."
    )
    name: str = Field(description="Name carried by NameFact.")


class ParametersFact(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    kind: Literal[FactValueKind.PARAMETERSFACT] = Field(
        default=FactValueKind.PARAMETERSFACT, description="Selects the ParametersFact variant."
    )
    names: tuple[str, ...] = Field(description="Names carried by ParametersFact.")


class ResultFact(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    kind: Literal[FactValueKind.RESULTFACT] = Field(
        default=FactValueKind.RESULTFACT, description="Selects the ResultFact variant."
    )
    has_value: bool = Field(description="Has value carried by ResultFact.")


class TypeFact(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    kind: Literal[FactValueKind.TYPEFACT] = Field(
        default=FactValueKind.TYPEFACT, description="Selects the TypeFact variant."
    )
    reference: TypeReference = Field(description="Reference carried by TypeFact.")


class FactValue(
    RootModel[Annotated[NameFact | TypeFact | ParametersFact | ResultFact | ExistenceFact, Field(discriminator="kind")]]
):
    model_config = ConfigDict(frozen=True)


class FactFacet(StrEnum):
    FILE = "file"
    DECLARATION_NAME = "declaration_name"
    PROPERTY_NAME = "property_name"
    PROPERTY_TYPE = "property_type"
    OPERATION_NAME = "operation_name"
    PARAMETERS = "parameters"
    PARAMETER_TYPE = "parameter_type"
    RESULT = "result"
    RESULT_TYPE = "result_type"


class MemberCoordinateKind(StrEnum):
    DECLARATIONCOORDINATE = "DeclarationCoordinate"
    NAMEDMEMBERCOORDINATE = "NamedMemberCoordinate"
    PARAMETERCOORDINATE = "ParameterCoordinate"


class DeclarationCoordinate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    kind: Literal[MemberCoordinateKind.DECLARATIONCOORDINATE] = Field(
        default=MemberCoordinateKind.DECLARATIONCOORDINATE, description="Selects the DeclarationCoordinate variant."
    )


class NamedMemberCoordinate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    kind: Literal[MemberCoordinateKind.NAMEDMEMBERCOORDINATE] = Field(
        default=MemberCoordinateKind.NAMEDMEMBERCOORDINATE, description="Selects the NamedMemberCoordinate variant."
    )
    name: str = Field(description="Name carried by NamedMemberCoordinate.")


class ParameterCoordinate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    kind: Literal[MemberCoordinateKind.PARAMETERCOORDINATE] = Field(
        default=MemberCoordinateKind.PARAMETERCOORDINATE, description="Selects the ParameterCoordinate variant."
    )
    operation: str = Field(description="Operation carried by ParameterCoordinate.")
    position: int = Field(ge=0, description="Position carried by ParameterCoordinate.")


class MemberCoordinate(
    RootModel[
        Annotated[DeclarationCoordinate | NamedMemberCoordinate | ParameterCoordinate, Field(discriminator="kind")]
    ]
):
    model_config = ConfigDict(frozen=True)


class ObservationScopeKind(StrEnum):
    FILESYSTEMSCOPE = "FilesystemScope"
    LANGUAGEOBSERVATIONSCOPE = "LanguageObservationScope"


class FilesystemScope(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    kind: Literal[ObservationScopeKind.FILESYSTEMSCOPE] = Field(
        default=ObservationScopeKind.FILESYSTEMSCOPE, description="Selects the FilesystemScope variant."
    )


class LanguageObservationScope(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    kind: Literal[ObservationScopeKind.LANGUAGEOBSERVATIONSCOPE] = Field(
        default=ObservationScopeKind.LANGUAGEOBSERVATIONSCOPE,
        description="Selects the LanguageObservationScope variant.",
    )
    scope_key: str = Field(description="Scope key carried by LanguageObservationScope.")


class ObservationScope(RootModel[Annotated[FilesystemScope | LanguageObservationScope, Field(discriminator="kind")]]):
    model_config = ConfigDict(frozen=True)


class StructuralCoordinate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    scope: ObservationScope = Field(description="Scope carried by StructuralCoordinate.")
    path: RelativeSourcePath = Field(description="Path carried by StructuralCoordinate.")
    owners: tuple[str, ...] = Field(description="Owners carried by StructuralCoordinate.")
    member: MemberCoordinate = Field(description="Member carried by StructuralCoordinate.")
    facet: FactFacet = Field(description="Facet carried by StructuralCoordinate.")


class ArchitectureStructuralDifference(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    coordinate: StructuralCoordinate = Field(description="Exact structural facet that differs.")
    expected: FactValue = Field(description="Universal fact required by the accepted view.")
    observed: FactValue = Field(description="Contradictory universal fact established by source evidence.")


class ArchitectureDifferenceDocument(RootModel[ArchitectureStructuralDifference]):
    model_config = ConfigDict(frozen=True)


class CoverageAssertionReference(BaseModel, frozen=True):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    kind: Literal[ArchitectureAssertionKind.COVERAGE] = Field(
        default=ArchitectureAssertionKind.COVERAGE, description="Reference to a contract unit's coverage requirement."
    )
    unit_key: str = Field(description="Contract unit governed by the coverage requirement.")


class FileAssertionReference(BaseModel, frozen=True):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    kind: Literal[ArchitectureAssertionKind.FILE] = Field(
        default=ArchitectureAssertionKind.FILE, description="Reference to one declared file."
    )
    unit_key: str = Field(description="Contract unit containing the file assertion.")
    diagram_id: str = Field(description="TreeView containing the file element.")
    element_id: str = Field(description="File element within that TreeView.")


class MethodAssertionReference(BaseModel, frozen=True):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    kind: Literal[ArchitectureAssertionKind.METHOD] = Field(
        default=ArchitectureAssertionKind.METHOD, description="Reference to a revision-scoped operation."
    )
    owner: ClassAssertionReference = Field(description="Class depiction declaring the operation.")
    position: int = Field(ge=0, description="Zero-based operation position within the accepted depiction.")


class PropertyAssertionReference(BaseModel, frozen=True):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    kind: Literal[ArchitectureAssertionKind.PROPERTY] = Field(
        default=ArchitectureAssertionKind.PROPERTY, description="Reference to a declared property."
    )
    owner: ClassAssertionReference = Field(description="Class depiction declaring the property.")
    name: str = Field(description="Exact property name within that depiction.")


class ArchitectureAssertionReference(
    RootModel[
        Annotated[
            FileAssertionReference
            | ClassAssertionReference
            | PropertyAssertionReference
            | MethodAssertionReference
            | CoverageAssertionReference,
            Field(discriminator="kind"),
        ]
    ]
):
    model_config = ConfigDict(frozen=True)


class SourceCaptureRevision(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    scope_key: str = Field(description="Scope key carried by SourceCaptureRevision.")
    profile: ProfileRevision = Field(description="Profile carried by SourceCaptureRevision.")
    source_digest: str = Field(description="Source digest carried by SourceCaptureRevision.")
    producer_revision: str = Field(description="Producer revision carried by SourceCaptureRevision.")
    capabilities_digest: str = Field(description="Capabilities digest carried by SourceCaptureRevision.")
    scope_digest: str = Field(description="Scope digest carried by SourceCaptureRevision.")
    digest: str = Field(description="Digest carried by SourceCaptureRevision.")


class ConformanceInputRevision(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    manifest_digest: str = Field(description="Manifest digest carried by ConformanceInputRevision.")
    model_revision: str = Field(description="Model revision carried by ConformanceInputRevision.")
    configuration_digest: str = Field(description="Configuration digest carried by ConformanceInputRevision.")
    filesystem_digest: str = Field(description="Filesystem digest carried by ConformanceInputRevision.")
    captures: tuple[SourceCaptureRevision, ...] = Field(description="Captures carried by ConformanceInputRevision.")
    engine_revision: str = Field(description="Engine revision carried by ConformanceInputRevision.")
    digest: str = Field(description="Digest carried by ConformanceInputRevision.")


class ObservationIdentity(RootModel[DeclarationIdentity | RelativeSourcePath]):
    model_config = ConfigDict(frozen=True)


class EvidenceReference(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    capture_digest: str = Field(description="Capture digest carried by EvidenceReference.")
    coordinate: StructuralCoordinate = Field(description="Coordinate carried by EvidenceReference.")
    observation: ObservationIdentity = Field(
        description="Typed Modwire declaration identity or the observed file path."
    )


class CorrespondenceRuleFamily(StrEnum):
    TYPE = "type"
    DECLARATIONS = "declarations"
    SIGNATURES = "signatures"
    NOMINAL = "nominal"


class NominalRuleReference(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    family: Literal[CorrespondenceRuleFamily.NOMINAL] = Field(
        default=CorrespondenceRuleFamily.NOMINAL,
        description="Rule derives from an explicitly published nominal binding.",
    )
    binding_id: str = Field(description="Exact nominal binding identifier within the pinned configuration.")


class CorrespondenceLanguage(StrEnum):
    PYTHON = "python"
    TYPESCRIPT = "typescript"
    PHP = "php"
    JAVA = "java"
    RUBY = "ruby"


class StructuralRuleReference(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    family: Literal[CorrespondenceRuleFamily.DECLARATIONS, CorrespondenceRuleFamily.SIGNATURES] = Field(
        description="Structural facts supplied by the rule."
    )
    language: CorrespondenceLanguage = Field(description="Source language governed by the rule.")


class SourceNameSelectorKind(StrEnum):
    EXACTSOURCENAMES = "ExactSourceNames"
    ANYSOURCENAME = "AnySourceName"
    UNNAMEDSOURCEFORM = "UnnamedSourceForm"


class AnySourceName(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    kind: Literal[SourceNameSelectorKind.ANYSOURCENAME] = Field(
        default=SourceNameSelectorKind.ANYSOURCENAME, description="Selects the AnySourceName variant."
    )


class ExactSourceNames(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    kind: Literal[SourceNameSelectorKind.EXACTSOURCENAMES] = Field(
        default=SourceNameSelectorKind.EXACTSOURCENAMES, description="Selects the ExactSourceNames variant."
    )
    names: frozenset[str] = Field(min_length=1, description="Names carried by ExactSourceNames.")


class UnnamedSourceForm(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    kind: Literal[SourceNameSelectorKind.UNNAMEDSOURCEFORM] = Field(
        default=SourceNameSelectorKind.UNNAMEDSOURCEFORM, description="Selects the UnnamedSourceForm variant."
    )


class SourceNameSelector(
    RootModel[Annotated[ExactSourceNames | AnySourceName | UnnamedSourceForm, Field(discriminator="kind")]]
):
    model_config = ConfigDict(frozen=True)


class SourceTypeSelector(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    kind: SourceTypeKind = Field(description="Kind carried by SourceTypeSelector.")
    names: SourceNameSelector = Field(description="Names carried by SourceTypeSelector.")


class TypeRuleReference(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    family: Literal[CorrespondenceRuleFamily.TYPE] = Field(
        default=CorrespondenceRuleFamily.TYPE,
        description="Rule maps an explicit source type form to a universal identity.",
    )
    language: CorrespondenceLanguage = Field(description="Source language governed by the rule.")
    selector: SourceTypeSelector = Field(description="Exact source form and names selected by this rule.")
    target: ModelIdentity = Field(description="Universal identity produced by this rule.")


class RuleReference(
    RootModel[
        Annotated[TypeRuleReference | StructuralRuleReference | NominalRuleReference, Field(discriminator="family")]
    ]
):
    model_config = ConfigDict(frozen=True)


class RuleRevision(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    reference: RuleReference = Field(description="Structured identity of the rule.")
    version: str = Field(description="Version of the rule implementation.")
    digest: str = Field(description="Digest of the exact rule configuration and directional capabilities.")


class CorrespondenceProvenance(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    inputs: ConformanceInputRevision = Field(description="Inputs carried by CorrespondenceProvenance.")
    profiles: tuple[ProfileRevision, ...] = Field(description="Profiles carried by CorrespondenceProvenance.")
    rules: tuple[RuleRevision, ...] = Field(description="Rules carried by CorrespondenceProvenance.")
    nominal_binding_ids: tuple[str, ...] = Field(description="Nominal binding ids carried by CorrespondenceProvenance.")
    source_evidence: tuple[EvidenceReference, ...] = Field(
        description="Source evidence carried by CorrespondenceProvenance."
    )


class ArchitectureFinding(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    assertion_reference: ArchitectureAssertionReference = Field(
        description="Independent assertion or coverage assertion producing this finding."
    )
    coordinate: StructuralCoordinate = Field(description="Exact file, declaration, member and facet being evaluated.")
    provenance: CorrespondenceProvenance = Field(
        description="Pinned inputs and source evidence supporting the finding."
    )


class ArchitectureFindingKind(StrEnum):
    MISSING = "missing"
    MISMATCHED = "mismatched"
    UNEXPECTED = "unexpected"
    UNVERIFIED = "unverified"


class ArchitectureMismatchFinding(ArchitectureFinding):
    kind: Literal[ArchitectureFindingKind.MISMATCHED] = Field(
        default=ArchitectureFindingKind.MISMATCHED, description="A proven contradiction of an asserted fact."
    )
    differences: tuple[ArchitectureDifferenceDocument, ...] = Field(
        description="Established universal facts contradicting the requirement."
    )


class InventoryCompleteness(StrEnum):
    COMPLETE = "complete"
    INCOMPLETE = "incomplete"


class UnverifiedReason(StrEnum):
    EXTRACTION_UNSUPPORTED = "extraction_unsupported"
    TYPE_NOT_OBSERVED = "type_not_observed"
    INCOMPLETE_INVENTORY = "incomplete_inventory"
    PARENT_NOT_BOUND = "parent_not_bound"
    PATH_UNAVAILABLE = "path_unavailable"
    UNSUPPORTED_PROFILE = "unsupported_profile"
    UNKNOWN_LANGUAGE_VERSION = "unknown_language_version"
    NO_APPLICABLE_RULE = "no_applicable_rule"
    RULE_PRECONDITION_UNPROVEN = "rule_precondition_unproven"
    AMBIGUOUS_RULES = "ambiguous_rules"
    UNRESOLVED_NOMINAL_IDENTITY = "unresolved_nominal_identity"
    AMBIGUOUS_DECLARATION = "ambiguous_declaration"
    AMBIGUOUS_OPERATION = "ambiguous_operation"
    UNSUPPORTED_SOURCE_FORM = "unsupported_source_form"
    ASSERTED_FACT_LOSS = "asserted_fact_loss"


class InventoryEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    root: RelativeSourcePath = Field(description="Root carried by InventoryEvidence.")
    coordinate: StructuralCoordinate = Field(description="Coordinate carried by InventoryEvidence.")
    exclusions: tuple[ArchitectureContractExclusionContract, ...] = Field(
        description="Exclusions carried by InventoryEvidence."
    )
    completeness: InventoryCompleteness = Field(description="Completeness carried by InventoryEvidence.")
    reasons: tuple[UnverifiedReason, ...] = Field(description="Reasons carried by InventoryEvidence.")


class ArchitectureMissingFinding(ArchitectureFinding):
    kind: Literal[ArchitectureFindingKind.MISSING] = Field(
        default=ArchitectureFindingKind.MISSING, description="Proven absence in a complete local inventory."
    )
    inventory: InventoryEvidence = Field(description="Complete local inventory proving this absence.")


class ArchitectureUnexpectedFinding(ArchitectureFinding):
    kind: Literal[ArchitectureFindingKind.UNEXPECTED] = Field(
        default=ArchitectureFindingKind.UNEXPECTED,
        description="Observed structure outside the closed accepted inventory.",
    )
    observed: EvidenceReference = Field(description="Capture-local identity of the unexpected observation.")
    inventory: InventoryEvidence = Field(description="Local inventory governing the closed coverage requirement.")


class ArchitectureUnverifiedFinding(ArchitectureFinding):
    kind: Literal[ArchitectureFindingKind.UNVERIFIED] = Field(
        default=ArchitectureFindingKind.UNVERIFIED, description="Evidence does not establish a conformance verdict."
    )
    reason: UnverifiedReason = Field(description="Explicit reason this asserted fact cannot be verified.")
    detail: str = Field(description="Concrete limitation affecting this coordinate.")
    observations: tuple[EvidenceReference, ...] = Field(
        description="Relevant competing or incomplete source observations."
    )


class ArchitectureFindingDocument(
    RootModel[
        Annotated[
            ArchitectureMissingFinding
            | ArchitectureMismatchFinding
            | ArchitectureUnexpectedFinding
            | ArchitectureUnverifiedFinding,
            Field(discriminator="kind"),
        ]
    ]
):
    model_config = ConfigDict(frozen=True)


class AssertionStatus(StrEnum):
    VERIFIED = "verified"
    MISMATCHED = "mismatched"
    UNVERIFIED = "unverified"


class AssertionReceipt(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    assertion_reference: ArchitectureAssertionReference = Field(
        description="Independent assertion checked by this receipt."
    )
    coordinate: StructuralCoordinate = Field(description="The single asserted structural facet checked.")
    status: AssertionStatus = Field(description="Evidence-backed result for this asserted coordinate.")
    provenance: CorrespondenceProvenance = Field(
        description="Exact inputs, mappings and evidence establishing the result."
    )


class ExcludedCharacteristic(StrEnum):
    NULLABILITY = "nullability"
    PRESENCE = "presence"
    NUMERIC_RANGE = "numeric_range"
    PRECISION = "precision"
    MUTABILITY = "mutability"
    PERMITTED_VALUES = "permitted_values"
    VISIBILITY = "visibility"
    MODIFIERS = "modifiers"
    INHERITANCE = "inheritance"
    RELATIONSHIPS = "relationships"
    RUNTIME_BEHAVIOR = "runtime_behavior"


class AssertionScopeSummary(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    omitted_assertions: tuple[StructuralCoordinate, ...] = Field(
        description="Explicitly omitted type and result facets; none is reported as verified."
    )
    excluded_characteristics: frozenset[ExcludedCharacteristic] = Field(
        description="Characteristics outside universal structural conformance."
    )


class ArchitectureComparison(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    schema_version: int = Field(description="Version of the universal comparison document.")
    inputs: ConformanceInputRevision = Field(description="Complete immutable input identity for this evaluation.")
    conclusion: ArchitectureComparisonConclusion = Field(
        description="Overall structural result; contradictions take precedence over unknowns."
    )
    receipts: tuple[AssertionReceipt, ...] = Field(
        description="Deterministically ordered receipts for asserted coordinates."
    )
    findings: tuple[ArchitectureFindingDocument, ...] = Field(
        description="Deterministically ordered contradictions and verification limitations."
    )
    scope: AssertionScopeSummary = Field(
        description="Explicit omissions and characteristics excluded from the verdict."
    )
    digest_algorithm: str = Field(description="Digest algorithm identifying the canonical document.")
    digest: str = Field(description="Digest of the canonical comparison excluding this digest field.")
    failed_count: int = Field(description="Number of findings establishing contradictions.")
    unverified_count: int = Field(description="Number of findings preventing verification.")


class ArchitectureFindingPage(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)
    revision: str = Field(description="Exact health report revision to which this page belongs.")
    offset: int = Field(description="Zero-based finding offset at which this page begins.")
    limit: int = Field(description="Maximum number of findings selected for this bounded page.")
    total: int = Field(description="Total structural findings in this health report revision.")
    items: tuple[ArchitectureFindingDocument, ...] = Field(
        description="Typed structural findings selected for this page."
    )
    has_more: bool = Field(description="Whether another page remains after the selected findings.")
    next_offset: int = Field(description="Offset immediately after this page, used to request the next page.")
