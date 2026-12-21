import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.intents import calculate, clarify, detect, expand_query, normalize  # noqa: E402
from backend.service import ChatService  # noqa: E402

HIST = [{"role": "user", "text": "what are his projects"}]


def test_arabic_dialect_and_arabizi():
    assert detect("ازيك عامل ايه")["intent"] in ("greeting", "how_are_you")
    assert detect("ezayak")["intent"] == "greeting"
    assert detect("مين احمد؟")["intent"] == "about_ahmed"
    assert detect("بكام الشغل؟")["intent"] == "pricing"
    assert normalize("الأوتيل") == "اوتيل"


def test_fuzzy_typos_and_synonyms():
    assert detect("pricng")["intent"] == "pricing"
    assert detect("servces")["intent"] == "services"
    assert "price" in expand_query("بكام")


def test_context_followups():
    assert detect("tell me more", HIST)["intent"] == "projects"
    assert detect("و بكام؟", HIST)["intent"] == "pricing"
    assert detect("تمام", HIST)["intent"] == "projects"


def test_actions_open_copy_compose_download():
    assert detect("open github")["action"]["url"].endswith("bashmohandes-ahmed")
    assert detect("افتح الأوتيل")["action"]["url"].endswith("demos/Farag-Hotel/")
    assert detect("انسخ الإيميل")["action"] == {"type": "copy", "text": "ahmed.u.farag@gmail.com"}
    assert "mail.google.com" in detect("اكتب إيميل")["action"]["url"]
    assert detect("download cv")["action"]["type"] == "download"
    assert detect("dark mode")["action"] == {"type": "theme", "mode": "dark"}
    assert detect("امسح الشات")["action"]["type"] == "clear_chat"
    assert detect("export chat")["action"]["type"] == "export_chat"
    assert detect("اتكلم عربي")["action"]["lang"] == "ar"


def test_calculator_and_time_and_search():
    assert calculate("15*40") == 600
    assert calculate("sqrt(144)+2^3") == 20
    assert calculate("os.system(1)") is None
    assert detect("احسب 12*8")["intent"] == "calculate"
    assert detect("الساعه كام")["intent"] == "time"
    found = detect("search projects game")
    assert found["intent"] == "search_projects" and "Cars Game" in found["answer"]


def test_small_talk_and_clarify_fallback():
    assert detect("شكرا")["intent"] == "thanks"
    assert detect("نكته")["intent"] == "joke"
    assert detect("xyzzy plugh") is None
    assert clarify("xyzzy")["intent"] == "clarify"
    result = ChatService().answer("xyzzy plugh frobnicate")
    assert result["intent"] == "clarify" and "projects" in result["answer"]


def test_service_returns_action():
    result = ChatService().answer("افتح جيت هاب")
    assert result["intent"] == "open_link"
    assert result["action"]["type"] == "open_url"
