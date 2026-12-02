"""截图打卡 / 今日查询的文案组装测试（离线，不触网）。

覆盖两处群友反馈过的问题：
1. 打卡回复把「名字，评价」「已记入」「连续打卡」「名次」堆成四段；
2. 「今日」对未绑定成员的标题写着「截图记录」，但累计/本周是全部数据口径。
"""

from datetime import date

from app.services.cheers import format_manual_today, format_reply


def test_format_cheer_without_closer():
    # 后面还要接「已记入 / 连续打卡」内容时不再追加结尾句，避免一条消息四段
    text = format_reply({"distance_km": 5.03}, "下午", closer=None)
    assert text.startswith("下午 5.03 km，收下啦")
    assert "📏 距离：5.03 km" in text
    assert "继续保持" not in text and "数据不会说谎" not in text


def test_format_cheer_with_closer():
    # 单独的截图回显（只有数据、后面没内容）才给结尾句
    text = format_reply({"distance_km": 5.03}, "", closer="结尾")
    assert text.endswith("\n\n结尾")
    assert "📏 距离：5.03 km" in text


class _Rec:
    distance_km = 5.0
    activities_count = 1
    steps = 0
    avg_pace_sec_per_km = 0
    ascent_meters = 0
    active_minutes = 0
    calories = 0
    avg_hr = 0
    training_load = 0
    sleep_hours = 0


HEAD = "张三 今日运动（截图记录）：\n"


def test_format_manual_labels_screenshot_only():
    text = format_manual_today(HEAD, date(2026, 12, 2), _Rec(), 120.5, 20.0)
    assert "今日运动（截图记录）" in text
    assert "📈 累计里程：120.5 km" in text
    assert "🏷️ 今日已记录 1 次运动" in text

    # 今日没有截图但历史有累计：仍标明是截图口径，不把累计说成今日数据
    text2 = format_manual_today(HEAD, date(2026, 12, 2), None, 120.5, 0)
    assert "今天还没有新截图" in text2
