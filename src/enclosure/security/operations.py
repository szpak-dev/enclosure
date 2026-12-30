from enum import StrEnum


class ApprovalOperation(StrEnum):
    REQUEST = "get_approval_request"
    READ = "get_guidance_review"
