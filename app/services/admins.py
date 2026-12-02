"""数据库里的管理员名单：`.env` 的 SUPERUSERS 之外，允许群主在群里自助增删管理员。

SUPERUSERS 是运行环境里的配置（本仓库规则：不读、不改 .env），要加人得登服务器改配置再重启。
这里补一个落库的名单表，加人只需在群里发「添加管理员 QQ」——superusers 照样有效，
二者取并集，互不覆盖。

权限口径统一走 ``app.services.permission.is_superuser``，其它命令不要自己比 QQ 号。
"""

from sqlalchemy import select

from ..db import get_session
from ..models.admin_user import AdminUser


def is_qq(text: str) -> bool:
    """QQ 号校验：5~12 位纯数字（排除群号之外的随意字符串，也避免把命令参数写错当成号码）。"""
    return text.isdigit() and 5 <= len(text) <= 12


def list_admins() -> list[AdminUser]:
    """全部额外管理员（按添加时间），读失败返回空列表（不阻断 superusers 判断）。"""
    session = get_session()
    try:
        return (
            session.execute(select(AdminUser).order_by(AdminUser.created_at, AdminUser.qq))
            .scalars()
            .all()
        )
    finally:
        session.close()


def is_extra_admin(qq: str) -> bool:
    session = get_session()
    try:
        return session.get(AdminUser, qq) is not None
    finally:
        session.close()


def add_admin(qq: str, *, added_by: str = "") -> bool:
    """加入管理员名单；已在名单里返回 False（幂等）。"""
    session = get_session()
    try:
        if session.get(AdminUser, qq) is not None:
            return False
        session.add(AdminUser(qq=qq, added_by=added_by))
        session.commit()
        return True
    finally:
        session.close()


def remove_admin(qq: str) -> bool:
    """移出管理员名单；不在名单里返回 False。

    不提供「最后一个管理员保护」：superusers 永远在，名单删空也不会把人锁在外面。
    """
    session = get_session()
    try:
        row = session.get(AdminUser, qq)
        if row is None:
            return False
        session.delete(row)
        session.commit()
        return True
    finally:
        session.close()
