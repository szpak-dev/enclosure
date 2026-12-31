from ninja import Field, Schema

from ...shared.contracts.notifications import NoticeLimit


class FindNotifications(Schema):
    after: str = Field("", description="Opaque cursor returned by the previous page for this recipient.")
    limit: int = Field(ge=1, le=NoticeLimit.MAXIMUM, description="Maximum number of visible items.")
