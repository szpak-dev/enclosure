from dataclasses import dataclass

from modwire.application import (
    SourceCallableTypeForm,
    SourceCallableTypeParameterMode,
    SourceDefaultKind,
    SourceParameterBindingKind,
    SourceParameterKind,
)
from wireup import injectable

from ......shared.contracts.correspondence import UnverifiedReason
from ......shared.contracts.universal import ModelIdentity
from ......shared.contracts.vocabulary import ConstructorKind


@injectable
@dataclass(frozen=True)
class CallableCorrespondence:
    @property
    def target(self) -> ModelIdentity:
        return ConstructorKind.CALLABLE.identity

    def limitations(self, form: SourceCallableTypeForm) -> tuple[UnverifiedReason, ...]:
        if form.parameter_mode != SourceCallableTypeParameterMode.ORDERED:
            return (UnverifiedReason.RULE_PRECONDITION_UNPROVEN,)
        for parameter in form.parameter_metadata:
            if (
                parameter.kind != SourceParameterKind.POSITIONAL_ONLY
                or parameter.binding.kind
                not in (SourceParameterBindingKind.ANONYMOUS, SourceParameterBindingKind.NAMED)
                or parameter.default.kind != SourceDefaultKind.ABSENT
                or parameter.is_optional
                or parameter.is_by_reference
            ):
                return (UnverifiedReason.UNSUPPORTED_SOURCE_FORM,)
        return ()
