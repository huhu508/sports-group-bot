from datetime import datetime

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class AdminUser(Base):
    """群里自助加的管理员（与 .env 的 SUPERUSERS 取并集）。

    放在库里而不是 .env：加人不用登服务器、不用重启；SUPERUSERS 依然有效，二者互不覆盖。
    """

    __tablename__ = "admin_user"

    qq: Mapped[str] = mapped_column(String(32), primary_key=True)
    # 加人的人（QQ 号 + 当时的显示名，留个痕迹方便回溯是谁放的权限）
    added_by: Mapped[str] = mapped_column(String(96), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
