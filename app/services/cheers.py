"""鼓励语与运动数据展示文案的集中库。

把原来散落在 image_ocr.py 里、与数据无关的几句随机开场/结尾，扩成
「依据识别结果 + 时段」上下文选取的池子，避免每条回复都一个味（尴尬）。

文案口味按群里真实的说话方式校准：短、口语、爱用「啊 / 呀 / 哈 / 捏 / 冲」，
句子之间用空格或换行断开，**不堆逗号**（「3.87 km，动起来就是胜利！」这种机器味句式
是群友明确吐槽过的，别再回来）；同一场运动只给一句评价，不把「里程碑 + 连续天数 +
名次」一次性堆成一堵墙。

同时提供 ``format_pace`` 给查询 / 截图 / 排行三处复用配速展示。
"""

import random

from . import timeutil

# ---------------------------------------------------------------------------
# 通用开场 / 结尾（无具体数据可用时的兜底池）
# ---------------------------------------------------------------------------

_OPENERS = [
    "收到！",
    "漂亮！",
    "可以啊！",
    "状态在线！",
    "这波稳！",
    "冲得不错！",
    "好家伙，来活儿了！",
    "数据来了，今天不白练！",
    "有内味儿了！",
    "又拿下一场！",
]

_CLOSERS = [
    "继续保持，下次更猛！💪",
    "数据不会说谎，你在变强。",
    "给自己点个赞，明天继续！",
    "明天接着来！😎",
    "积少成多，冲！",
    "今天已经赢过昨天的自己了。",
    "歇两天也没事，身体要紧。",
    "坚持的人才最酷，下回见！✨",
    "能出门就已经赢了。",
    "路还长，慢慢来也挺快。",
]

# 时段问候（开场时偶尔带一句，让语气更自然）
_GREETINGS = [
    (5, "早！"),
    (11, "上午好！"),
    (14, "中午好！"),
    (18, "下午好！"),
    (23, "晚上好！"),
    (24, "这么晚还在动，佩服！"),
]


def _greeting() -> str:
    h = timeutil.now().hour
    for until, text in _GREETINGS:
        if h < until:
            return text
    return _GREETINGS[-1][1]


# ---------------------------------------------------------------------------
# 按指标的评价句（有对应数据时优先用，比通用开场更贴切）
# ---------------------------------------------------------------------------


def _distance_note(km: float) -> str:
    if not km or km <= 0:
        return ""
    if km >= 20:
        return f"{km:.2f} km 啊，这是真大佬 🙇"
    if km >= 10:
        return f"{km:.2f} km，是真能跑"
    if km >= 5:
        return f"{km:.2f} km，距离拿捏了"
    if km >= 2:
        return f"{km:.2f} km，动起来就赢"
    return f"{km:.2f} km，也算是活动开了"


def _pace_note(sec_per_km: float) -> str:
    if not sec_per_km or sec_per_km <= 0:
        return ""
    p = format_pace(sec_per_km)
    if sec_per_km <= 300:
        return f"配速 {p} 飞起来了 🦅"
    if sec_per_km <= 360:
        return f"配速 {p} 很稳"
    if sec_per_km <= 420:
        return f"配速 {p} 节奏舒服"
    return f"配速 {p} 主打一个舒坦"


def _ascent_note(meters: float) -> str:
    if not meters or meters <= 0:
        return ""
    if meters >= 500:
        return f"还爬了 {meters:.0f} m，真·越野战士 ⛰️"
    if meters >= 200:
        return f"爬升 {meters:.0f} m，今天没少爬"
    if meters >= 50:
        return f"还带 {meters:.0f} m 爬升，腿辛苦了"
    return ""


def _calorie_note(kcal: int) -> str:
    if not kcal or kcal <= 0:
        return ""
    if kcal >= 1000:
        return f"{kcal} 千卡，晚饭放开吃"
    if kcal >= 500:
        return f"{kcal} 千卡，燃脂拉满"
    return ""


def opener(data: dict, period: str = "") -> str:
    """按数据选一句开场（无数据时退回通用池，偶尔带时段问候）。

    ``period``：截图识别的运动开始时段（「清晨」「晚上」等，见 day_period），
    有距离时优先用它打招呼——比通用开场更贴切（「清晨 5.20 km，收下啦」）。
    """
    if period and data.get("distance_km"):
        return f"{period} {data['distance_km']:.2f} km，收下啦"
    note = (
        _distance_note(data.get("distance_km", 0))
        or _pace_note(data.get("avg_pace_sec_per_km", 0))
        or _ascent_note(data.get("ascent_meters", 0))
        or _calorie_note(data.get("calories", 0))
    )
    if note:
        return note
    if random.random() < 0.4:
        return _greeting()
    return random.choice(_OPENERS)


def format_reply(data: dict, period: str = "", *, closer: str | None = "") -> str:
    """把一次截图识别的结果渲染成一段鼓励语气文本（开场 + 数据行 + 可选结尾）。

    ``period`` 为运动开始时段（「清晨」「晚上」等），有距离时开场优先用它称呼；
    ``closer`` 传 None 表示不结尾——数据行后面还要接「已记入 / 连续打卡」等内容时，
    再来一句「继续保持」会把一条消息堆成四段。
    """
    lines = format_stat_lines(data)
    text = opener(data, period) + "\n" + "\n".join(lines)
    return text + (f"\n\n{closer}" if closer else "")


def is_early(start_minute: int | None) -> bool:
    """这场运动是不是凌晨档（0 点~4 点的「深夜」）。

    截图里如果识别出开始时间，就按它判断；识别不出（None）时按打卡时刻兜底。
    只在标记为「深夜」时才为真：中午跑完随手补发一张截图，不会被说成「凌晨还在跑」。
    """
    minute = start_minute if start_minute is not None else timeutil.now().hour * 60
    return minute // 60 < 4


def day_period(start_minute: int | None) -> str:
    """把「从 0 点起的分钟数」翻译成口语时段称呼；None/未知返回空串。

    供截图回复与「今日明细」「打卡记录」复用，统一同一场运动的口头叫法。
    """
    if start_minute is None:
        return ""
    h = start_minute // 60
    if 4 <= h < 9:
        return "清晨"
    if 9 <= h < 12:
        return "上午"
    if 12 <= h < 14:
        return "中午"
    if 14 <= h < 18:
        return "下午"
    if 18 <= h < 21:
        return "傍晚"
    if 21 <= h < 24:
        return "晚上"
    return "深夜"


def multi_session_note(count: int) -> str:
    """当天第 N 次运动的专属文案（第 2 次起才有；第 1 次不硬夸）。"""
    if count == 2:
        return "今天第 2 次了，一天两练 双倍自律！"
    if count == 3:
        return "今天第 3 次，铁人作息 respect！"
    if count >= 4:
        return f"今天第 {count} 次了……机器人都不好意思了"
    return ""


def closer(data: dict) -> str:
    """结尾通用池随机一句。"""
    return random.choice(_CLOSERS)


def format_pace(sec_per_km: float) -> str:
    """配速（秒/公里）→ ``X'XX"`` 展示；无值返回空串。"""
    if not sec_per_km or sec_per_km <= 0:
        return ""
    m, s = divmod(int(round(sec_per_km)), 60)
    return f"{m}'{s:02d}\""


def format_stat_lines(d, *, calories_label: str = "活动消耗") -> list[str]:
    """把一份运动数据渲染成 emoji 行列表（值 >0 才显示），供查询/截图/汇总复用。

    ``d`` 支持 dict 或带同名属性的对象（DailyStats / DailyRecord），统一 ``get``/``getattr`` 取值。
    顺序参考主流运动 App「用户最关心」：步数 / 距离 / 配速 / 爬升 / 时长 / 消耗 / 心率 / 负荷 /
    睡眠。口径与 checkin.is_active_day 一致（消耗=运动消耗，非基础代谢）。
    """

    def g(k: str):
        v = d.get(k) if isinstance(d, dict) else getattr(d, k, None)
        return v or 0

    lines: list[str] = []
    if g("steps"):
        lines.append(f"👟 步数：{g('steps')}")
    if g("distance_km"):
        lines.append(f"📏 距离：{g('distance_km')} km")
    if g("avg_pace_sec_per_km"):
        lines.append(f"🏃 平均配速：{format_pace(g('avg_pace_sec_per_km'))} /km")
    if g("ascent_meters"):
        lines.append(f"⛰️ 爬升：{g('ascent_meters'):.0f} m")
    if g("active_minutes"):
        lines.append(f"⏱ 活动时长：{g('active_minutes')} 分钟")
    if g("calories"):
        lines.append(f"🔥 {calories_label}：{g('calories')} 千卡")
    if g("avg_hr"):
        lines.append(f"💓 平均心率：{g('avg_hr')} bpm")
    if g("training_load"):
        lines.append(f"⚡ 运动负荷：{g('training_load'):.0f}")
    if g("sleep_hours"):
        lines.append(f"😴 睡眠：{g('sleep_hours')} 小时")
    return lines


def format_manual_today(head: str, d, rec, total_km: float, week_km: float = 0.0) -> str:
    """「今日」查询对未绑定成员的正文：当日截图明细 + 本周/累计里程。

    ``rec`` 为 None 表示今日暂无新截图，只展示累计里程并引导发截图。
    放在 cheers 库里是为了让这组文案可以离线单测（plugin 模块 import 需要 NoneBot 初始化）。
    """
    lines = [f"📅 {d}"]
    if rec is not None:
        lines += format_stat_lines(rec)
        if rec.activities_count:
            lines.append(f"🏷️ 今日已记录 {rec.activities_count} 次运动")
    if week_km:
        lines.append(f"🗓 本周累计：{week_km} km")
    if total_km:
        lines.append(f"📈 累计里程：{total_km} km")
    if rec is None:
        return head + "\n".join(lines) + "\n（今天还没有新截图，发一张运动截图就记上）"
    return head + "\n".join(lines)


def streak_note(n: int) -> str:
    """连续打卡天数的专属鼓励（>=7 天才给，1~6 天不硬夸）；无对应档位返回空串。"""
    if n >= 100:
        return "连续破百，群里狠人！"
    if n >= 66:
        return "六六大顺，稳如老狗！"
    if n >= 30:
        return "一个月不间断，自律到可怕！"
    if n >= 14:
        return "两周不断，习惯长身上了！"
    if n >= 7:
        return "一周连击，节奏起来了！"
    return ""
