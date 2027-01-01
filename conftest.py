# يجعل جذر المشروع قابلًا للاستيراد في الاختبارات
import pytest

import config
from engine import market


@pytest.fixture(autouse=True)
def private_database(tmp_path, monkeypatch):
    """كل اختبار على قاعدة بيانات خاصة، فلا يلمس بيانات المنصة."""
    monkeypatch.setattr(config, "APP_DB", tmp_path / "app" / "nawa.db")
    monkeypatch.setattr(market, "start", lambda: False)  # لا إنترنت في الاختبارات
    market._state.update(thread=None, rest=0.0, ads=None, read=0.0)
