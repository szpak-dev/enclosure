from ninja import Field, Schema

from ...shared.contracts.notifications import NoticeLimit


class FindNotifications(Schema):
    offset: int = Field(0, ge=0, description="Continuation offset returned by the previous page.")
    limit: int = Field(ge=1, le=NoticeLimit.MAXIMUM, description="Maximum number of visible items.")
