"""Bilingual (Arabic/English) intent + action engine.

Understands messy human replies: Arabic dialect, Arabizi, typos
(fuzzy matching), synonyms, short follow-ups that rely on context
("و بكام؟", "open it", "tell me more"), small talk, and direct
commands that DO things (open links, compose email, calculate,
theme, clear/export chat...). Mirrored by assets/engine.js so the
GitHub Pages demo behaves the same as the FastAPI backend.
"""
from __future__ import annotations

import ast
import math
import operator
import re
import unicodedata
from datetime import datetime
from zoneinfo import ZoneInfo

EMAIL = "ahmed.u.farag@gmail.com"
LINKS = {
    "portfolio": "https://bashmohandes-ahmed.github.io/",
    "github": "https://github.com/bashmohandes-ahmed",
    "freelancer": "https://www.freelancer.com/u/AhmedFarag123",
    "linkedin": "https://www.linkedin.com/in/ahmed-f-208266329/",
    "email": f"https://mail.google.com/mail/?view=cm&fs=1&to={EMAIL}&su=Project%20inquiry",
    "cv": "assets/ahmed-cv.html",
}
PROJECTS = [
    {"name": "Farag Hotel", "aliases": ["hotel", "اوتيل", "فندق", "farag"], "url": "https://bashmohandes-ahmed.github.io/demos/Farag-Hotel/", "desc": "Luxury hotel booking platform, 79 languages, gym/spa, full board, loyalty."},
    {"name": "PayLedger", "aliases": ["payledger", "ledger", "دفع", "مدفوعات"], "url": "https://github.com/bashmohandes-ahmed/payledger", "desc": "Double-entry payment ledger engine in Go (in development)."},
    {"name": "PulseMesh", "aliases": ["pulsemesh", "telemetry", "observability"], "url": "https://github.com/bashmohandes-ahmed/pulsemesh", "desc": "Distributed real-time telemetry/observability platform (in development)."},
    {"name": "Ravens Match Center", "aliases": ["ravens", "baltimore", "بالتيمور"], "url": "https://ravens-baltimore.vercel.app", "desc": "Baltimore Ravens live match centre dashboard."},
    {"name": "CampusCore", "aliases": ["campuscore", "student", "طلاب", "جامعه"], "url": "https://bashmohandes-ahmed.github.io/demos/student-system/", "desc": "University student information system with role-based access."},
    {"name": "The Cars Game", "aliases": ["cars", "game", "لعبه", "عربيات"], "url": "https://bashmohandes-ahmed.github.io/neon-city-drive/", "desc": "Open-city 3D driving game with police, boats and an airport."},
    {"name": "Chatbot", "aliases": ["chatbot", "شات", "بوت"], "url": "https://bashmohandes-ahmed.github.io/chatbot/", "desc": "This bilingual RAG chatbot."},
]

# canonical concept -> every way people actually say it
SYNONYMS = {
    "price": "price pricing cost quote budget rate charge fee سعر اسعار تكلفه بكام فلوس اجر مقابل",
    "project": "project projects work portfolio مشاريع مشروع اعمال شغل",
    "service": "service services offer build develop خدمات خدمه بتعمل بتقدم",
    "contact": "contact email reach message تواصل ايميل كلم اكلم راسل",
    "hire": "hire hiring job employ recruit وظف توظيف شغل اشتغل",
    "skill": "skill skills stack languages technologies مهارات لغات تقنيات",
    "experience": "experience background career خبره خلفيه",
    "available": "available availability free متاح فاضي متوفر",
    "time": "time duration long deadline timeline مده وقت امتي يخلص",
}
_SYN = {}
for canon, words in SYNONYMS.items():
    for w in words.split():
        _SYN[w] = canon

_ARABIZI = {"ezayak": "ازيك", "ezzayak": "ازيك", "ahlan": "اهلا", "salam": "سلام",
            "shokran": "شكرا", "shukran": "شكرا", "bekam": "بكام", "kam": "كام",
            "mashrou3": "مشروع", "khadamat": "خدمات", "se3r": "سعر", "ahmed": "احمد"}


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text or "").lower()
    text = re.sub(r"[\u064b-\u0652\u0640]", "", text)          # diacritics, tatweel
    text = text.translate(str.maketrans("إأآٱةىؤئ", "ااااهيوي"))
    text = text.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    text = re.sub(r"(.)\1{2,}", r"\1\1", text)                 # اهلاااا -> اهلاا
    words = [_ARABIZI.get(w, w) for w in re.findall(r"[a-z0-9]+(?:[-+.][a-z0-9]+)*|[\u0600-\u06ff]+|[^\w\s]", text)]
    words = [w[2:] if w.startswith("ال") and len(w) > 4 else w for w in words]
    return " ".join(words)


def tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9][a-z0-9_+\-.]*|[\u0600-\u06ff]+", normalize(text))


def lang_of(text: str) -> str:
    return "ar" if re.search(r"[\u0600-\u06ff]", text or "") else "en"


def _lev(a: str, b: str) -> int:
    if abs(len(a) - len(b)) > 2:
        return 9
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[-1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def expand_query(text: str) -> str:
    """Add canonical synonym terms so RAG matches however it was phrased."""
    out = list(tokens(text))
    for t in list(out):
        if t in _SYN:
            out.append(_SYN[t])
    return " ".join(out)


def _has(norm: str, toks: list[str], *phrases: str, fuzzy: bool = True) -> bool:
    for p in phrases:
        p = normalize(p)
        if " " in p:
            if p in norm:
                return True
        elif p in toks:
            return True
        elif fuzzy and len(p) >= 4 and any(_lev(t, p) <= (1 if len(p) < 7 else 2) for t in toks):
            return True
    return False


# ---------------------------------------------------------------- answers
def _t(lang: str, en: str, ar: str) -> str:
    return ar if lang == "ar" else en


ANSWERS = {
    "about_ahmed": ("**Ahmed Farag** — Computer & Telecommunication Engineering student at Mansoura National University (graduating 2029), based between Mansoura and Cairo. He builds Go payment systems, cloud backends, web apps and AI features; trained in AWS at NTI and AI apps with Google Build with AI / ITI. 62 public GitHub repos, 15 live deployments.",
                    "**أحمد فراج** — طالب هندسة حاسبات واتصالات بجامعة المنصورة الأهلية (تخرج 2029)، بين المنصورة والقاهرة. بيبني أنظمة دفع بـ Go وباك إند سحابي ومواقع وAI؛ تدريب AWS في NTI وAI مع Google/ITI. عنده 62 repo و15 مشروع لايف."),
    "projects": ("Top projects:\n" + "\n".join(f"- **{p['name']}** — {p['desc']} {p['url']}" for p in PROJECTS[:6]) + "\nSay *open hotel* (or any name) and I will open it.",
                 "أهم المشاريع:\n" + "\n".join(f"- **{p['name']}** — {p['desc']} {p['url']}" for p in PROJECTS[:6]) + "\nقول *افتح الأوتيل* (أو أي اسم) وأنا أفتحه."),
    "services": ("Services: **Go payment systems & APIs**, full-stack web apps/dashboards (TypeScript, Python), AWS/Google Cloud backends, AI/ML integration, automation, games/3D. Say *start a project* and I will open an email draft.",
                 "الخدمات: **أنظمة دفع وAPI بـ Go**، مواقع وداشبورد (TypeScript وPython)، باك إند AWS/Google Cloud، دمج AI، أتمتة، ألعاب 3D. قول *ابدأ مشروع* وأفتح لك إيميل جاهز."),
    "pricing": ("Ahmed's rate is **$15/hour** on Freelancer; fixed-price projects are quoted after a free discussion of scope and timeline. Say *compose email* and I will draft it for you.",
                "سعر أحمد **15 دولار/ساعة** على Freelancer، والمشاريع بسعر ثابت بتتسعر بعد مناقشة مجانية للنطاق والمدة. قول *اكتب إيميل* وأجهزه لك."),
    "contact": (f"Email: **{EMAIL}** (say *copy email* or *compose email*). Portfolio: {LINKS['portfolio']} · GitHub: {LINKS['github']} · Freelancer: {LINKS['freelancer']}",
                f"الإيميل: **{EMAIL}** (قول *انسخ الإيميل* أو *اكتب إيميل*). البورتفوليو: {LINKS['portfolio']} · GitHub: {LINKS['github']} · Freelancer: {LINKS['freelancer']}"),
    "skills": ("**Go · Python · C++ · C · Java**, TypeScript/JavaScript, FastAPI, AWS, Google Cloud, SQL, REST APIs, ML/AI, telecom (RAN/RF, fiber). Spoken: Arabic native, English fluent, German B2, French learning.",
               "**Go · Python · C++ · C · Java**، TypeScript/JavaScript، FastAPI، AWS، Google Cloud، SQL، REST APIs، AI، اتصالات (RAN/RF وفايبر). لغات: عربي أصلي، إنجليزي بطلاقة، ألماني B2، فرنساوي بيتعلم."),
    "experience": ("Experience: Telecom trainee at Netnova and Telecom Egypt, Cloud Solutions Architect intern at NTI (AWS), Google Build with AI with ITI, cybersecurity intern, FORMULA MNU software team, IEEE Computer Society member.",
                   "الخبرة: تدريب اتصالات في Netnova وTelecom Egypt، تدريب Cloud/AWS في NTI، Google Build with AI مع ITI، تدريب سيبراني، فريق FORMULA MNU، عضو IEEE Computer Society."),
    "availability": ("Available remote full-time or part-time during term, on-site in Egypt in summer. Say *hire Ahmed* or *compose email* to start.",
                     "متاح ريموت فول تايم أو بارت تايم وقت الدراسة، وحضوري في مصر في الصيف. قول *وظف أحمد* أو *اكتب إيميل* للبدء."),
    "process": ("How it works: free discussion → clear plan, timeline and price → daily updates → tested delivery with live demo. Say *start a project*.",
                "طريقة الشغل: مناقشة مجانية ← خطة ومدة وسعر واضحين ← تحديثات يومية ← تسليم متجرب بلايف ديمو. قول *ابدأ مشروع*."),
    "education": ("Computer & Telecommunication Engineering, Mansoura National University, expected 2029. GPA 3.33, 5 semesters completed.",
                  "هندسة حاسبات واتصالات، جامعة المنصورة الأهلية، تخرج متوقع 2029. المعدل 3.33، خلص 5 ترمات."),
    "location": ("Based between Mansoura and Cairo, Egypt; works remote worldwide.",
                 "بين المنصورة والقاهرة، مصر؛ وبيشتغل ريموت مع أي مكان في العالم."),
    "who_are_you": ("I am Ahmed Farag's bilingual assistant chatbot — I answer about Ahmed, his projects, services and pricing, and I can *do* things: open links, compose email, calculate, search projects, change theme. Try: *open github*, *احسب 15*40*, *افتح الأوتيل*.",
                    "أنا شات بوت مساعد أحمد فراج — بجاوب عن أحمد ومشاريعه وخدماته وأسعاره، وبقدر *أنفذ*: أفتح لينكات، أكتب إيميل، أحسب، أدور في المشاريع، أغير الثيم. جرب: *افتح جيت هاب*، *احسب 15*40*."),
    "help": ("I can: answer about Ahmed/projects/services/pricing/contact · **open** portfolio/GitHub/Freelancer/any project · **compose/copy email** · **download CV** · **calculate** (احسب 12*8) · **time/date** · **search projects** · **theme** light/dark · **clear/export chat**. Ask in Arabic or English, any phrasing.",
             "أقدر: أجاوب عن أحمد/المشاريع/الخدمات/الأسعار/التواصل · **أفتح** البورتفوليو/GitHub/Freelancer/أي مشروع · **أكتب/أنسخ الإيميل** · **أنزل CV** · **أحسب** (احسب 12*8) · **الوقت/التاريخ** · **أدور في المشاريع** · **الثيم** فاتح/غامق · **أمسح/أصدر الشات**. اسأل عربي أو إنجليزي بأي صياغة."),
}

INTENT_PATTERNS = [
    ("greeting", ["hello", "hi", "hey", "salam", "سلام", "اهلا", "مرحبا", "صباح", "مساء", "ازيك", "هاي"]),
    ("how_are_you", ["how are you", "عامل ايه", "اخبارك", "ازيك عامل"]),
    ("thanks", ["thanks", "thank you", "شكرا", "متشكر", "تسلم"]),
    ("goodbye", ["bye", "goodbye", "مع السلامه", "سلام باي", "باي"]),
    ("joke", ["joke", "نكته", "ضحكني"]),
    ("who_are_you", ["who are you", "انت مين", "مين انت", "your name", "اسمك ايه"]),
    ("help", ["help", "menu", "options", "مساعده", "تقدر تعمل ايه", "what can you do", "اوامر"]),
    ("about_ahmed", ["who is ahmed", "about ahmed", "احمد مين", "مين احمد", "عن احمد", "عرفني باحمد"]),
    ("projects", ["projects", "مشاريع", "اعماله", "portfolio work", "show work", "وريني شغله"]),
    ("services", ["services", "خدمات", "بيقدم ايه", "what does he do", "بيعمل ايه"]),
    ("pricing", ["price", "pricing", "cost", "بكام", "سعر", "اسعار", "تكلفه", "how much"]),
    ("contact", ["contact", "تواصل", "اكلمه ازاي", "reach him"]),
    ("skills", ["skills", "مهارات", "لغات برمجه", "tech stack", "بيعرف ايه"]),
    ("experience", ["experience", "خبره", "اشتغل فين", "background"]),
    ("availability", ["available", "متاح", "hire", "وظف", "توظيف", "يشتغل معايا"]),
    ("process", ["how does it work", "طريقه الشغل", "نبدا ازاي", "process", "خطوات"]),
    ("education", ["education", "جامعه ايه", "بيذرس", "يدرس", "university", "تخرج"]),
    ("location", ["where", "فين", "مكان", "location", "عايش فين"]),
]

FOLLOWUPS = {
    "more": ["more", "details", "tell me more", "المزيد", "تفاصيل", "كمل", "وبعدين", "explain more", "اشرح اكتر"],
    "why": ["why", "ليه", "لماذا"],
    "yes": ["yes", "ok", "okay", "تمام", "ايوه", "ماشي", "حاضر", "sure"],
    "no": ["no", "لا", "لأ", "مش عايز"],
    "link": ["link", "لينك", "رابط", "open it", "افتحه", "افتحها"],
    "price": ["how much", "بكام", "سعره", "سعرها"],
}


def _find_project(norm: str, toks: list[str]):
    for p in PROJECTS:
        if _has(norm, toks, p["name"].lower(), *p["aliases"]):
            return p
    return None


def _find_link(norm: str, toks: list[str]):
    table = [("portfolio", ["portfolio", "بورتفوليو", "موقعه", "website", "site"]),
             ("github", ["github", "جيت هاب", "جيتهاب"]),
             ("freelancer", ["freelancer", "فريلانسر", "فري لانسر"]),
             ("linkedin", ["linkedin", "لينكد ان", "لينكدان"])]
    for key, words in table:
        if _has(norm, toks, *words):
            return key
    return None


# ---------------------------------------------------------------- calculator
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
        ast.Div: operator.truediv, ast.Mod: operator.mod, ast.Pow: operator.pow,
        ast.USub: operator.neg, ast.UAdd: operator.pos}


def calculate(expr: str) -> float | None:
    expr = normalize(expr).replace("×", "*").replace("÷", "/").replace("^", "**").replace(",", ".")
    expr = re.sub(r"(\d+(?:\.\d+)?)\s*%", r"(\1/100)", expr)
    expr = re.sub(r"sqrt\s*\(", "sqrt(", expr)
    if not re.fullmatch(r"[0-9+\-*/().\s%sqrt]+", expr) or not re.search(r"\d", expr):
        return None
    try:
        tree = ast.parse(expr, mode="eval")

        def ev(node):
            if isinstance(node, ast.Expression):
                return ev(node.body)
            if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
                return float(node.value)
            if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
                return _OPS[type(node.op)](ev(node.left), ev(node.right))
            if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
                return _OPS[type(node.op)](ev(node.operand))
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "sqrt":
                return math.sqrt(ev(node.args[0]))
            raise ValueError

        value = ev(tree)
        return value if math.isfinite(value) and abs(value) < 1e15 else None
    except Exception:
        return None


def _fmt_num(v: float) -> str:
    return str(int(v)) if v == int(v) else f"{v:.6f}".rstrip("0").rstrip(".")


def _result(intent, lang, answer, action=None, topic=None, confidence=0.95):
    return {"intent": intent, "lang": lang, "answer": answer, "action": action,
            "topic": topic or intent, "confidence": confidence}


def last_topic(history: list[dict] | None) -> str | None:
    for msg in reversed(history or []):
        if msg.get("role") == "user" and msg.get("text"):
            found = detect(msg["text"], [], _depth=1)
            if found and found["intent"] not in ("fallback", "yes", "no", "more"):
                return found["topic"]
    return None


def detect(message: str, history: list[dict] | None = None, _depth: int = 0) -> dict | None:
    """Return intent/action answer, or None to fall through to RAG."""
    raw = (message or "").strip()
    if not raw:
        return None
    lang, norm, toks = lang_of(raw), normalize(raw), tokens(raw)
    topic = last_topic(history) if _depth == 0 else None
    project = _find_project(norm, toks)

    # ---- commands that DO things -------------------------------------
    if _has(norm, toks, "calculate", "calc", "احسب", "حساب", "كام يساوي") or re.fullmatch(r"[\d\s+\-*/().%^×÷]+", norm):
        expr = re.sub(r".*?(?=[\d(])", "", norm, count=1) if not re.fullmatch(r"[\d\s+\-*/().%^×÷]+", norm) else norm
        value = calculate(expr)
        if value is not None:
            return _result("calculate", lang, f"`{expr.strip()} = **{_fmt_num(value)}**`", topic="calculate")
    if _has(norm, toks, "what time", "time now", "الساعه كام", "الوقت", "date today", "تاريخ النهارده", "النهارده ايه", "what day"):
        now = datetime.now(ZoneInfo("Africa/Cairo"))
        ar_days = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]
        text = (f"النهارده {ar_days[now.weekday()]} {now:%Y-%m-%d} والساعة {now:%H:%M} بتوقيت القاهرة."
                if lang == "ar" else f"It is {now:%A %Y-%m-%d}, {now:%H:%M} Cairo time.")
        return _result("time", lang, text, topic="time")
    if _has(norm, toks, "copy email", "انسخ الايميل", "انسخ ايميل", "copy his email"):
        return _result("copy_email", lang, _t(lang, f"Copied: **{EMAIL}**", f"اتنسخ: **{EMAIL}**"),
                       action={"type": "copy", "text": EMAIL}, topic="contact")
    if _has(norm, toks, "compose email", "send email", "start a project", "ابدأ مشروع", "ابدا مشروع",
            "اكتب ايميل", "ابعت ايميل", "راسله", "hire ahmed", "وظف احمد"):
        return _result("compose_email", lang, _t(lang, "Opening an email draft to Ahmed…", "بفتح إيميل جاهز لأحمد…"),
                       action={"type": "open_url", "url": LINKS["email"]}, topic="contact")
    if _has(norm, toks, "download cv", "نزل cv", "حمل cv", "download resume", "السيره الذاتيه", "cv"):
        return _result("download_cv", lang, _t(lang, "Downloading Ahmed's CV…", "بنزل CV أحمد…"),
                       action={"type": "download", "url": LINKS["cv"], "filename": "Ahmed-Farag-CV.html"}, topic="about_ahmed")
    if _has(norm, toks, "download portfolio", "نزل البورتفوليو", "حمل البورتفوليو"):
        return _result("download_portfolio", lang, _t(lang, "Opening the portfolio to save/print…", "بفتح البورتفوليو للحفظ/الطباعة…"),
                       action={"type": "open_url", "url": LINKS["portfolio"]}, topic="projects")
    if _has(norm, toks, "dark mode", "light mode", "theme", "الثيم", "الوضع الليلي", "الوضع النهاري", "غير الشكل", "فاتح", "غامق"):
        mode = "light" if _has(norm, toks, "light", "فاتح", "نهاري") else "dark" if _has(norm, toks, "dark", "غامق", "ليلي") else "toggle"
        return _result("theme", lang, _t(lang, f"Theme: {mode}.", f"الثيم: {mode}."),
                       action={"type": "theme", "mode": mode}, topic="theme")
    if _has(norm, toks, "clear chat", "امسح الشات", "مسح المحادثه", "clear conversation"):
        return _result("clear", lang, _t(lang, "Chat cleared.", "الشات اتمسح."), action={"type": "clear_chat"}, topic="chat")
    if _has(norm, toks, "export chat", "صدر الشات", "نزل المحادثه", "export conversation"):
        return _result("export", lang, _t(lang, "Exporting this conversation…", "بصدر المحادثة…"), action={"type": "export_chat"}, topic="chat")
    if _has(norm, toks, "new chat", "محادثه جديده", "شات جديد"):
        return _result("new_chat", lang, _t(lang, "New conversation started.", "محادثة جديدة بدأت."), action={"type": "new_chat"}, topic="chat")
    if _has(norm, toks, "speak arabic", "اتكلم عربي", "بالعربي"):
        return _result("language", "ar", "تمام، هكلمك بالعربي.", action={"type": "set_language", "lang": "ar"}, topic="language")
    if _has(norm, toks, "speak english", "اتكلم انجليزي", "بالانجليزي", "in english"):
        return _result("language", "en", "Sure, switching to English.", action={"type": "set_language", "lang": "en"}, topic="language")
    if _has(norm, toks, "search projects", "دور في المشاريع", "ابحث في المشاريع", "find project"):
        query = [t for t in toks if t not in ("search", "find", "projects", "project", "دور", "ابحث", "في", "المشاريع", "مشروع")]
        hits = [p for p in PROJECTS if not query or any(q in normalize(p["name"] + " " + p["desc"] + " " + " ".join(p["aliases"])) for q in query)]
        lines = "\n".join(f"- **{p['name']}** — {p['desc']} {p['url']}" for p in hits) or _t(lang, "No matching project.", "مفيش مشروع مطابق.")
        return _result("search_projects", lang, lines, topic="projects")
    if _has(norm, toks, "open", "افتح", "وريني", "show me", "go to", "روح"):
        if project:
            return _result("open_project", lang, _t(lang, f"Opening **{project['name']}**…", f"بفتح **{project['name']}**…"),
                           action={"type": "open_url", "url": project["url"]}, topic="projects")
        key = _find_link(norm, toks)
        if key:
            return _result("open_link", lang, _t(lang, f"Opening **{key}**…", f"بفتح **{key}**…"),
                           action={"type": "open_url", "url": LINKS[key]}, topic=key)

    # ---- context follow-ups ------------------------------------------
    if topic and len(toks) <= 6:
        for kind, phrases in FOLLOWUPS.items():
            if _has(norm, toks, *phrases, fuzzy=False):
                if kind == "price":
                    return _result("pricing", lang, _t(lang, *ANSWERS["pricing"]), topic="pricing")
                if kind == "link":
                    proj = next((p for p in PROJECTS if p["name"].lower() in topic), None)
                    url = proj["url"] if proj else LINKS.get(topic, LINKS["portfolio"])
                    return _result("open_link", lang, _t(lang, f"Opening {url} …", f"بفتح {url} …"),
                                   action={"type": "open_url", "url": url}, topic=topic)
                if kind in ("more", "why", "yes") and topic in ANSWERS:
                    return _result(topic, lang, _t(lang, *ANSWERS[topic]), topic=topic)
                if kind == "no":
                    return _result("no", lang, _t(lang, "No problem — ask me anything else, or say *help*.", "ولا يهمك — اسألني أي حاجة تانية، أو قول *مساعدة*."), topic=topic)
    if project and _has(norm, toks, "what is", "ايه", "عن", "tell me", "كلمني"):
        return _result("project_info", lang, f"**{project['name']}** — {project['desc']}\n{project['url']}", topic="projects")

    # ---- intents / small talk -----------------------------------------
    for intent, phrases in INTENT_PATTERNS:
        if _has(norm, toks, *phrases):
            if intent == "greeting":
                return _result(intent, lang, _t(lang, "Hello! Ask me about Ahmed, his projects or pricing — or tell me to *open GitHub*, *compose email*, *calculate 15*40*.",
                                                "أهلًا! اسألني عن أحمد أو مشاريعه أو الأسعار — أو قولي *افتح جيت هاب*، *اكتب إيميل*، *احسب 15*40*."), topic="greeting")
            if intent == "how_are_you":
                return _result(intent, lang, _t(lang, "All good, ready to help. What do you need?", "تمام الحمد لله، جاهز أساعدك. محتاج إيه؟"), topic="greeting")
            if intent == "thanks":
                return _result(intent, lang, _t(lang, "You're welcome! Anything else?", "العفو! أي حاجة تانية؟"), topic="greeting")
            if intent == "goodbye":
                return _result(intent, lang, _t(lang, "Goodbye! Ahmed's email is " + EMAIL, "مع السلامة! إيميل أحمد " + EMAIL), topic="greeting")
            if intent == "joke":
                return _result(intent, lang, _t(lang, "Why do programmers prefer dark mode? Because light attracts bugs. 🐛",
                                                "ليه المبرمجين بيحبوا الوضع الليلي؟ عشان النور بيجيب bugs. 🐛"), topic="joke")
            if intent in ANSWERS:
                return _result(intent, lang, _t(lang, *ANSWERS[intent]), topic=intent)
    return None


def clarify(message: str) -> dict:
    lang = lang_of(message)
    text = _t(lang,
              "I want to help, but I am not sure what you mean. Do you mean Ahmed's **projects**, **services**, **pricing**, or **contact**? You can also command me: *open GitHub*, *download CV*, *احسب 12*8*.",
              "عايز أساعدك بس مش متأكد قصدك إيه. تقصد **مشاريع** أحمد، ولا **خدماته**، ولا **الأسعار**، ولا **التواصل**؟ وتقدر تأمرني: *افتح جيت هاب*، *نزل CV*، *احسب 12*8*.")
    return _result("clarify", lang, text, topic="clarify", confidence=0.3)
