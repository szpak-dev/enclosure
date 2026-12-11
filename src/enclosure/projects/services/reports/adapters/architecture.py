from dataclasses import dataclass
from pathlib import Path

import yaml
from django.conf import settings
from modwire.application import (
    ArchitectureConfig,
    ArchitectureConfigValidationError,
    CacheError,
    CacheOptions,
    ExtractionError,
    FileObservation,
    ModwireApplication,
    ScanPolicy,
    SourceObservationInvalidatedError,
)
from pydantic import JsonValue, TypeAdapter
from wireup import injectable
from yaml import YAMLError

from .....diagnostics.services import CacheDiagnosticsContext
from .....shared.contracts.correspondence import LanguageScope
from .....shared.contracts.evidence import FilesystemScope
from ....errors import ProjectsError
from ..model import (
    ArchitectureCodeMapObservation,
    ArchitectureReportObservation,
    ArchitectureSource,
    ArchitectureSourceObservation,
)


@injectable
@dataclass(frozen=True)
class ArchitectureAdapter:
    cache_diagnostics: CacheDiagnosticsContext

    def observe_files(self, source: ArchitectureSource, scope: FilesystemScope) -> FileObservation:
        application = ModwireApplication.create()
        root = Path(source.architecture_root) / scope.root.root
        policy = ScanPolicy(
            excluded_patterns=scope.scan_policy.excluded_patterns,
            follow_symlinks=scope.scan_policy.follow_symlinks,
        )
        try:
            return application.observe_files(str(root), policy)
        except ExtractionError as error:
            raise ProjectsError(f"Conformance files could not be observed: {error}") from error

    def observe_scope(
        self,
        source: ArchitectureSource,
        scope: LanguageScope,
    ) -> ArchitectureSourceObservation:
        application = ModwireApplication.create()
        root = Path(source.architecture_root) / scope.root.root
        policy = ScanPolicy(
            excluded_patterns=scope.scan_policy.excluded_patterns,
            follow_symlinks=scope.scan_policy.follow_symlinks,
        )
        try:
            observation = application.observe_sources(scope.language, str(root), policy)
        except ExtractionError as error:
            raise ProjectsError(f"Conformance source could not be observed: {error}") from error
        return ArchitectureSourceObservation(observation=observation, source_digest=observation.identity().digest)

    def validate_yaml_config(self, boundaries_yaml: str, shape_yaml: str) -> None:
        self.build_configuration(ModwireApplication.create(), boundaries_yaml, shape_yaml)

    def generate_reports(
        self,
        source: ArchitectureSource,
    ) -> tuple[dict[str, JsonValue], ...]:
        source_observation = self.observe_source(source)
        observation = self.code_map(source, source_observation)
        return self.observe_reports(source, observation).reports

    def observe_source(self, source: ArchitectureSource) -> ArchitectureSourceObservation:
        application = ModwireApplication.create()
        config = self.build_configuration(application, source.boundaries_yaml, source.shape_yaml)
        try:
            observation = application.observe_sources(
                source.report_language,
                source.architecture_root,
                ScanPolicy(excluded_patterns=config.excluded_patterns),
            )
        except ExtractionError as error:
            raise ProjectsError(f"Project source could not be observed: {error}") from error
        return ArchitectureSourceObservation(
            observation=observation,
            source_digest=observation.identity().digest,
        )

    def code_map(
        self,
        source: ArchitectureSource,
        source_observation: ArchitectureSourceObservation,
    ) -> ArchitectureCodeMapObservation:
        application = ModwireApplication.create()
        cache = self.cache_options(source.workspace_id)
        try:
            result = application.generate_queryable_map_cached_from_observation_with_diagnostics(
                source_observation.observation,
                cache,
            )
        except SourceObservationInvalidatedError as error:
            raise ProjectsError("Project source changed during health evaluation.") from error
        except CacheError as error:
            raise ProjectsError(f"Project health cache could not be used: {error}") from error
        self.cache_diagnostics.record(result.outcomes)
        return ArchitectureCodeMapObservation(
            code_map=result.value,
            source_digest=source_observation.source_digest,
        )

    def observe_reports(
        self,
        source: ArchitectureSource,
        observation: ArchitectureCodeMapObservation,
    ) -> ArchitectureReportObservation:
        application = ModwireApplication.create()
        config = self.build_configuration(application, source.boundaries_yaml, source.shape_yaml)
        cache = self.cache_options(source.workspace_id)
        try:
            reports = application.analyze_cached_with_diagnostics(observation.code_map, config, cache)
        except CacheError as error:
            raise ProjectsError(f"Project health cache could not be used: {error}") from error
        self.cache_diagnostics.record(reports.outcomes)
        return ArchitectureReportObservation(
            reports=tuple(
                TypeAdapter(dict[str, JsonValue]).validate_python(report.to_dict()) for report in reports.value
            ),
            source_digest=observation.source_digest,
        )

    def verify_source_identity(self, source: ArchitectureSource, expected_digest: str) -> None:
        if self.observe_source(source).source_digest != expected_digest:
            raise ProjectsError("Project source changed during health evaluation.")

    def build_configuration(
        self,
        application: ModwireApplication,
        boundaries_yaml: str,
        shape_yaml: str,
    ) -> ArchitectureConfig:
        try:
            values = TypeAdapter(dict[str, JsonValue]).validate_python(
                yaml.safe_load("\n".join((boundaries_yaml, shape_yaml)))
            )
            return application.configure(values)
        except (ArchitectureConfigValidationError, ValueError, YAMLError) as error:
            raise ProjectsError(f"Invalid architecture configuration: {error}") from error

    def cache_options(self, workspace_id: str) -> CacheOptions:
        return CacheOptions(
            directory=settings.MODWIRE_CACHE_DIRECTORY,
            namespace=workspace_id,
            max_bytes=settings.MODWIRE_CACHE_MAX_BYTES,
        )
