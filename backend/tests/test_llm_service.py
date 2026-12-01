"""Unit tests for backend/llm_service.py using a temporary SQLite DB and mocked Gemini client."""
import json
import os
import sys
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

import database  # noqa: E402
import llm_service  # noqa: E402


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    db_file = str(tmp_path / "test_rootfix.db")
    monkeypatch.setattr(database, "DB_PATH", db_file)
    database.init_db()
    yield db_file


def test_1_fallback_when_no_api_key(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")
    insight, source = llm_service.generate_cluster_insight(
        category="Water Supply",
        block="Kolar",
        district="Bhopal",
        count=40,
        repeat_count=20,
        repeat_rate=50.0,
        avg_score=32.0,
        samples=["Paani nahi aa raha Kolar mein"],
    )
    assert source == "rule-based"
    assert "Kolar" in insight["title"]
    assert len(insight["why_hi"]) > 10


def test_2_invalid_json_triggers_retry_and_fallback(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "fake-test-key")
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = SimpleNamespace(text="not valid json {{{")
    monkeypatch.setattr(llm_service, "_create_genai_client", lambda key: mock_client)

    insight, source = llm_service.generate_cluster_insight(
        category="Streetlights",
        block="Huzur",
        district="Bhopal",
        count=25,
        repeat_count=12,
        repeat_rate=48.0,
        avg_score=25.0,
        samples=["Streetlight not working"],
    )
    assert source == "rule-based"
    # 1 initial attempt + 1 retry = 2 calls
    assert mock_client.models.generate_content.call_count == 2
    assert "Huzur" in insight["title"]


def test_3_redaction_runs_before_gemini_call(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "fake-test-key")
    captured_prompts = []

    valid_json = json.dumps({
        "title_en": "Kolar Pipeline Leak",
        "title_hi": "कोलार पाइपलाइन रिसाव",
        "root_cause": "Main distribution valve leak in Kolar.",
        "action": "Inspect and replace sluice valve in Kolar.",
        "why_hi": "कोलार में 40 शिकायतें पाइपलाइन से जुड़ी हैं।",
    })

    def fake_generate_content(**kwargs):
        captured_prompts.append(kwargs["contents"])
        return SimpleNamespace(text=valid_json)

    mock_client = MagicMock()
    mock_client.models.generate_content.side_effect = fake_generate_content
    monkeypatch.setattr(llm_service, "_create_genai_client", lambda key: mock_client)

    raw_sample = "My name is Ramesh Kumar, phone 9876543210, H.No. 42, Gandhi Nagar. Water pipe leaking."
    insight, source = llm_service.generate_cluster_insight(
        category="Water Supply",
        block="Kolar",
        district="Bhopal",
        count=40,
        repeat_count=18,
        repeat_rate=45.0,
        avg_score=30.0,
        samples=[raw_sample],
    )
    assert source == "gemini"
    assert len(captured_prompts) == 1
    sent_prompt = captured_prompts[0]
    assert "Ramesh Kumar" not in sent_prompt
    assert "9876543210" not in sent_prompt
    assert "[PHONE]" in sent_prompt
    assert "[NAME]" in sent_prompt
    assert "[ADDRESS]" in sent_prompt


def test_4_cache_prevents_second_call_for_identical_input(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "fake-test-key")
    valid_json = json.dumps({
        "title_en": "Berasia Ration PoS Issue",
        "title_hi": "बैरसिया राशन ई-पॉस समस्या",
        "root_cause": "Offline e-PoS devices in Berasia.",
        "action": "Provide dual-SIM backup for e-PoS.",
        "why_hi": "बैरसिया में 30 शिकायतें ई-पॉस से जुड़ी हैं।",
    })

    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = SimpleNamespace(text=valid_json)
    monkeypatch.setattr(llm_service, "_create_genai_client", lambda key: mock_client)

    kwargs = dict(
        category="Ration / PDS",
        block="Berasia",
        district="Bhopal",
        count=30,
        repeat_count=20,
        repeat_rate=66.7,
        avg_score=28.0,
        samples=["Ration dealer PoS offline"],
    )
    _, src1 = llm_service.generate_cluster_insight(**kwargs)
    _, src2 = llm_service.generate_cluster_insight(**kwargs)

    assert src1 == "gemini"
    assert src2 == "gemini"
    assert mock_client.models.generate_content.call_count == 1


def test_5_audit_log_entry_written(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "fake-test-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-2.5-flash")
    valid_json = json.dumps({
        "title_en": "Sanchi Transformer Overload",
        "title_hi": "सांची ट्रांसफार्मर ओवरलोड",
        "root_cause": "Evening peak load tripping in Sanchi.",
        "action": "Balance phase load on 100kVA transformer.",
        "why_hi": "सांची में 45 शिकायतें ट्रांसफार्मर से जुड़ी हैं।",
    })

    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = SimpleNamespace(text=valid_json)
    monkeypatch.setattr(llm_service, "_create_genai_client", lambda key: mock_client)

    llm_service.generate_cluster_insight(
        category="Electricity",
        block="Sanchi",
        district="Vidisha",
        count=45,
        repeat_count=22,
        repeat_rate=48.9,
        avg_score=40.0,
        samples=["Transformer tripping every evening"],
    )

    with database.db_session() as conn:
        rows = conn.execute(
            "SELECT event_type, summary, details FROM audit_log WHERE event_type = 'GEMINI_CLUSTER_INSIGHT'"
        ).fetchall()
    assert len(rows) == 1
    assert "gemini-2.5-flash" in rows[0]["summary"]
