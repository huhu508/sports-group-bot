"""运动排行：把 daily_record 按时间范围聚合成两榜（日榜/周榜/月榜共用），月榜追加运动天数。

榜单口径：
  - 运动距离榜：范围内所有记录的距离之和；
  - 爬升榜：范围内所有记录的爬升之和；
  - 运动天数榜（仅月榜）：范围内有运动数据的天数。

单次运动最长距离（max_activity_distance_km）只在截图打卡落库时读取一次，
任何榜单不再排行此类数据。

未绑定平台、靠截图记录（platform="manual"）的成员也纳入统计。
"""

from collections import defaultdict
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_session
from ..models.daily_record import DailyRecord
from ..models.manual_distance import ManualDistance
from ..models.member import Member
from . import timeutil
from .checkin import is_active_day

_TOP_N = 10
_MEDALS = ["🥇", "🥈", "🥉"]


def compute_range_rankings(
    start: date,
    end: date,
    session: Session | None = None,
    top_n: int = _TOP_N,
    scope: str = "day",
) -> dict:
    """聚合 [start, end) 区间的 daily_record，返回两榜（+ 运动天数）。

    形如 {distance: [(昵称, 值), ...], ascent: [...], active_days: [...]}。

    scope 取值（决定未绑定成员的距离榜数据源）：
      - "day"：日榜，聚合所有 daily_record（含截图 manual 明细）；
      - "week"：周榜，未绑定成员的距离榜改用 ManualDistance.week_distance_km（本周累计），
        不依赖可能已被 retention 清理的明细；绑定成员仍按明细聚合；
      - "month"：月榜，同 "day"。
    """
    own_session = session is None
    if own_session:
        session = get_session()
    try:
        rows = session.execute(
            select(DailyRecord, Member)
            .join(Member, DailyRecord.member_qq == Member.qq, isouter=True)
            .where(DailyRecord.record_date >= start, DailyRecord.record_date < end)
        ).all()

        distance = defaultdict(float)
        ascent = defaultdict(float)
        active_days: dict[str, set] = defaultdict(set)
        nicknames: dict[str, str] = {}

        for rec, member in rows:
            qq = rec.member_qq
            nicknames.setdefault(qq, member.display_name if member else qq)
            distance[qq] += rec.distance_km or 0.0
            ascent[qq] += rec.ascent_meters or 0.0
            # 运动天数：同一天只要「有数据」就记 1 天（口径同 is_active_day），用 set 按日期去重
            if is_active_day(rec.distance_km, rec.active_minutes, rec.calories):
                active_days[qq].add(rec.record_date)

        # 周榜：未绑定成员的距离榜改用「本周累计」（ManualDistance 只存未绑定成员的累加值，
        # 绑定时会被 clear_member_records 清空，故这里取到的必是当前未绑定成员）。
        if scope == "week":
            md_rows = session.execute(
                select(ManualDistance, Member)
                .join(Member, ManualDistance.member_qq == Member.qq)
                .where(ManualDistance.week_distance_km > 0)
            ).all()
            for md, member in md_rows:
                qq = md.member_qq
                nicknames.setdefault(qq, member.display_name)
                # week_distance_km 只在「本周有新增截图」时被 add_manual_distance 重置为本周值；
                # 若 week_start 不是本周一（=start），说明该成员本周尚未记录，week_distance_km
                # 仍是上周旧值，不能计入本周 → 跳过，distance[qq] 保留 daily_record 的本周聚合。
                if md.week_start == start:
                    distance[qq] = round(md.week_distance_km, 2)

        def _rank(agg: dict) -> list[tuple[str, float]]:
            # 先四舍五入再排序：榜单展示的是两位小数，同一展示值应并列，
            # 再按昵称做次级排序，保证同值成员每次顺序稳定。
            pairs = [(nicknames[qq], round(v, 2)) for qq, v in agg.items() if v > 0]
            pairs.sort(key=lambda nv: (-nv[1], nv[0]))
            return pairs[:top_n]

        return {
            "distance": _rank(distance),
            "ascent": _rank(ascent),
            "active_days": _rank({qq: len(ds) for qq, ds in active_days.items()}),
        }
    finally:
        if own_session:
            session.close()


def today_distance_rank(qq: str, session: Session, d: date | None = None) -> int | None:
    """该成员某日（默认今天）运动距离在群内的名次（1 起）；当日无距离数据返回 None。

    复用 daily_record 按成员聚合距离，与今日距离榜同口径。``d`` 参数供测试注入固定日期。
    """
    d = d or timeutil.today()
    rows = session.execute(
        select(DailyRecord.member_qq, func.sum(DailyRecord.distance_km))
        .where(DailyRecord.record_date == d)
        .group_by(DailyRecord.member_qq)
    ).all()
    dists = {r[0]: float(r[1] or 0.0) for r in rows if float(r[1] or 0.0) > 0}
    mine = dists.get(qq)
    if mine is None:
        return None
    return sum(1 for v in dists.values() if v > mine) + 1


def _fmt_rank(items: list[tuple[str, float]], unit: str, fmt: str) -> str:
    if not items:
        return "（暂无数据）"
    lines = []
    rank = 0
    prev: float | None = None
    for i, (name, val) in enumerate(items):
        # 同值并列同一名次（与 today_distance_rank 的「比我有多少人」口径一致），
        # 否则两个同为 12.30 km 的人会被分到不同奖牌。
        if prev is None or abs(val - prev) > 1e-9:
            rank = i + 1
            prev = val
        medal = _MEDALS[rank - 1] if rank <= 3 else f"{rank}."
        text = fmt.format(val)
        # 0.004 km 这类正数按两位小数会显示 0.00，看起来像没运动
        try:
            if val > 0 and float(text) == 0:
                text = "<0.01"
        except ValueError:
            pass
        lines.append(f"{medal} {name}  {text} {unit}")
    return "\n".join(lines)


def daily_title(d: date) -> str:
    return f"🏆 今日运动排行（{d.month}月{d.day}日）"


def weekly_title(start: date, end: date) -> str:
    """end 为本周最后一天（含）。"""
    return f"🏆 本周运动排行（{start.month}月{start.day}日~{end.month}月{end.day}日）"


def monthly_title(d: date) -> str:
    return f"🏆 本月运动排行（{d.month}月）"


def format_leaderboards(rankings: dict, title: str, with_active_days: bool = False) -> str:
    """把榜单渲染为消息文本（距离/爬升两榜）；title 为完整标题（如「🏆 今日运动排行（9月17日）」）。

    with_active_days=True 时末尾追加「运动天数排行」（仅月榜有意义——日榜天数退化为 0/1，
    周榜最多 7，均无排行价值）。
    """
    parts = [
        f"{title}\n",
        "━━━━━━━━━━━━\n",
        f"📏 运动距离排行\n{_fmt_rank(rankings.get('distance', []), 'km', '{:.2f}')}\n\n",
        f"⛰️ 爬升排行\n{_fmt_rank(rankings.get('ascent', []), 'm', '{:.0f}')}",
    ]
    if with_active_days:
        parts.append(
            f"\n\n📅 运动天数排行\n{_fmt_rank(rankings.get('active_days', []), '天', '{:.0f}')}"
        )
    return "".join(parts)


def member_distance_totals(
    session: Session | None = None,
    *,
    bound_only: bool = False,
) -> list[tuple[str, str, float, int]]:
    """按成员聚合「累计里程 + 有运动数据的天数」（管理员「总里程」命令的数据源）。

    数据源是 daily_record 明细，受 db.retention 清理约束（默认保留 365 天）——统计窗口是
    「仍留存的记录」，不是入群至今的绝对总量，展示文案必须如实说明，避免管理员误读。
    bound_only=False（默认）统计全部成员：新增走 daily_record，无需绑定平台，同一天多平台
    的距离累加但「运动天数」按日期去重；bound_only=True 只统计已绑定平台（Member.platform
    非空）的成员。

    返回 [(qq, 显示昵称, 累计里程 km, 运动天数)]，按里程降序、同里程按天数降序、再按昵称。
    """
    own_session = session is None
    if own_session:
        session = get_session()
    try:
        rows = session.execute(
            select(DailyRecord, Member).join(
                Member, DailyRecord.member_qq == Member.qq, isouter=True
            )
        ).all()

        distance: dict[str, float] = defaultdict(float)
        days: dict[str, set[date]] = defaultdict(set)
        names: dict[str, str] = {}
        for rec, member in rows:
            if bound_only and (member is None or not member.platform):
                continue
            qq = rec.member_qq
            names.setdefault(qq, member.display_name if member else qq)
            distance[qq] += rec.distance_km or 0.0
            if is_active_day(rec.distance_km, rec.active_minutes, rec.calories):
                days[qq].add(rec.record_date)

        totals = [
            (qq, names[qq], round(km, 2), len(days.get(qq, ())))
            for qq, km in distance.items()
            if km > 0
        ]
        totals.sort(key=lambda it: (-it[2], -it[3], it[1]))
        return totals
    finally:
        if own_session:
            session.close()
