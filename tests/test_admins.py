"""管理员名单（admin_user 表）测试：增删幂等 + QQ 号校验 + 权限口径。

离线：只碰 conftest 提供的临时 SQLite，不读 .env、不触网。
"""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models import AdminUser
from app.models.base import Base
from app.services import admins


@pytest.fixture()
def temp_db(tmp_path, monkeypatch):
    """把 services.admins 用的 get_session 指向临时库（不改 conftest 的共享 fixture）。"""
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}", future=True)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    monkeypatch.setattr(admins, "get_session", factory)
    try:
        yield factory
    finally:
        engine.dispose()


def test_is_qq():
    assert admins.is_qq("3409917271")
    assert admins.is_qq("12345")
    assert not admins.is_qq("1234")  # 太短
    assert not admins.is_qq("1234567890123")  # 太长
    assert not admins.is_qq("3409917271a")
    assert not admins.is_qq("")


def test_add_list_remove_idempotent(temp_db):
    assert admins.list_admins() == []
    assert admins.is_extra_admin("10001") is False

    assert admins.add_admin("10001", added_by="937826956") is True
    # 幂等：重复加不算失败，也不会出现两条
    assert admins.add_admin("10001") is False
    assert admins.is_extra_admin("10001") is True

    rows = admins.list_admins()
    assert len(rows) == 1
    assert rows[0].qq == "10001"
    assert rows[0].added_by == "937826956"

    assert admins.remove_admin("10001") is True
    assert admins.remove_admin("10001") is False
    assert admins.is_extra_admin("10001") is False


def test_admin_user_columns(temp_db):
    # 表结构：QQ 主键 + 加人者 + 时间（时间由数据库默认值填，不要求客户端传）
    s = temp_db()
    try:
        s.add(AdminUser(qq="20002"))
        s.commit()
        row = s.get(AdminUser, "20002")
        assert row is not None
        assert row.added_by == ""
        assert row.created_at is not None
    finally:
        s.close()
