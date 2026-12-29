# يجعل جذر المشروع قابلًا للاستيراد في الاختبارات
import pytest

import config


@pytest.fixture(autouse=True)
def private_database(tmp_path, monkeypatch):
    """كل اختبار على قاعدة بيانات خاصة، فلا يلمس بيانات المنصة."""
    monkeypatch.setattr(config, "APP_DB", tmp_path / "app" / "nawa.db")
