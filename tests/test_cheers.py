"""鼓励语库纯函数测试：时段称呼 / 当日多次运动文案 / 时段开场 / 凌晨档。"""

from app.services.cheers import day_period, is_early, multi_session_note, opener


def test_day_period_boundaries():
    assert day_period(None) == ""
    assert day_period(4 * 60) == "清晨"
    assert day_period(8 * 60 + 59) == "清晨"
    assert day_period(9 * 60) == "上午"
    assert day_period(12 * 60) == "中午"
    assert day_period(14 * 60) == "下午"
    assert day_period(18 * 60) == "傍晚"
    assert day_period(21 * 60) == "晚上"
    assert day_period(2 * 60) == "深夜"


def test_multi_session_note():
    assert multi_session_note(1) == ""
    assert "第 2 次" in multi_session_note(2)
    assert "第 3 次" in multi_session_note(3)
    assert "第 4 次" in multi_session_note(4)


def test_opener_with_period_and_distance():
    # 有开始时段 + 距离 → 优先用时段开场（「清晨 5.2 km，收下啦」）
    text = opener({"distance_km": 5.2}, period="清晨")
    assert "清晨" in text and "5.2" in text
    # 无距离时时段开场不生效（退回通用开场池）
    assert "清晨" not in opener({"steps": 8000}, period="清晨")


def test_opener_not_comma_chained():
    # 群友吐槽过的句式：距离 + 逗号 + 口号。评价句里允许逗号，但不再出现「收下啦」式的套话拼接。
    for km in (1.5, 3.0, 8.0, 15.0, 26.0):
        text = opener({"distance_km": km})
        assert text
        assert text.count("，") <= 1
        assert "收下啦" not in text
    # 时段 + 距离时用空格断开，不再「清晨的 5.2 km，收下啦！」
    assert "的" not in opener({"distance_km": 5.2}, period="下午")


def test_is_early_uses_start_minute_then_now():
    assert is_early(0) is True
    assert is_early(3 * 60 + 59) is True
    assert is_early(4 * 60) is False
    assert is_early(22 * 60) is False
    # 识别不出开始时间 → 按当前时刻兜底（类型只校验返回值，避免依赖跑测试的钟点）
    assert isinstance(is_early(None), bool)
