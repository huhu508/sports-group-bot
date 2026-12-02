"""权限判断：统一「是否管理员」的口径，供需要管理员权限的命令复用。

管理员 = `.env` 的 SUPERUSERS ∪ 库里的 admin_user 名单（services/admins.py）。
所有需要管理权限的命令都必须走这里，不要在插件里再直接比 `config.superusers`，
否则群里新加的管理员会遇到「有的命令能用、有的不能用」。
"""

from nonebot import get_driver
from nonebot.adapters.onebot.v11 import MessageEvent

from . import admins


def is_superuser(event: MessageEvent) -> bool:
    """判断消息发送者是不是管理员：SUPERUSERS 命中，或已加入库里管理员名单。"""
    qq = event.get_user_id()
    if qq in get_driver().config.superusers:
        return True
    try:
        return admins.is_extra_admin(qq)
    except Exception:
        # 名单表查询失败不能把管理员锁在外面；宁可退回 SUPERUSERS 口径
        return False
