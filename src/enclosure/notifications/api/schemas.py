from ninja import Field

from ...shared.contracts.notifications import NoticeLimit
from ...shared.schemas import CursorQuery


class FindNotifications(CursorQuery):
    limit: int = Field(ge=1, le=NoticeLimit.MAXIMUM, description="Maximum number of visible items.")
