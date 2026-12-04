from enum import StrEnum


class OperatingContractReferenceKind(StrEnum):
    GUIDANCE = "guidance"
    POLICY = "policy"
    ARCHITECTURE = "architecture"


class OperatingContractBindingState(StrEnum):
    CONFIGURED = "configured"
    UNCONFIGURED = "unconfigured"
