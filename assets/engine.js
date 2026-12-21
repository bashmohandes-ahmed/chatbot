"use strict";
/* Bilingual intent + action engine (mirrors backend/intents.py).
   Understands Arabic dialect, Arabizi, typos, synonyms and context
   follow-ups, and returns actions the UI executes: open links,
   compose/copy email, download CV, calculate, theme, clear/export. */
const ChatEngine = (() => {
  const EMAIL = "ahmed.u.farag@gmail.com";
  const LINKS = {
    portfolio: "https://bashmohandes-ahmed.github.io/",
    github: "https://github.com/bashmohandes-ahmed",
    freelancer: "https://www.freelancer.com/u/AhmedFarag123",
    linkedin: "https://www.linkedin.com/in/ahmed-f-208266329/",
    email: `https://mail.google.com/mail/?view=cm&fs=1&to=${EMAIL}&su=Project%20inquiry`,
    cv: "assets/ahmed-cv.html",
  };
  const PROJECTS = [
    {name:"Farag Hotel",aliases:["hotel","اوتيل","فندق","farag"],url:"https://bashmohandes-ahmed.github.io/demos/Farag-Hotel/",desc:"Luxury hotel booking platform, 79 languages, gym/spa, full board, loyalty."},
    {name:"PayLedger",aliases:["payledger","ledger","دفع","مدفوعات"],url:"https://github.com/bashmohandes-ahmed/payledger",desc:"Double-entry payment ledger engine in Go (in development)."},
    {name:"PulseMesh",aliases:["pulsemesh","telemetry","observability"],url:"https://github.com/bashmohandes-ahmed/pulsemesh",desc:"Distributed real-time telemetry/observability platform (in development)."},
    {name:"Ravens Match Center",aliases:["ravens","baltimore","بالتيمور"],url:"https://ravens-baltimore.vercel.app",desc:"Baltimore Ravens live match centre dashboard."},
    {name:"CampusCore",aliases:["campuscore","student","طلاب","جامعه"],url:"https://bashmohandes-ahmed.github.io/demos/student-system/",desc:"University student information system with role-based access."},
    {name:"The Cars Game",aliases:["cars","game","لعبه","عربيات"],url:"https://bashmohandes-ahmed.github.io/neon-city-drive/",desc:"Open-city 3D driving game with police, boats and an airport."},
    {name:"Chatbot",aliases:["chatbot","شات","بوت"],url:"https://bashmohandes-ahmed.github.io/chatbot/",desc:"This bilingual RAG chatbot."},
  ];
  const ARABIZI = {ezayak:"ازيك",ezzayak:"ازيك",ahlan:"اهلا",salam:"سلام",shokran:"شكرا",shukran:"شكرا",bekam:"بكام",kam:"كام",mashrou3:"مشروع",khadamat:"خدمات",se3r:"سعر",ahmed:"احمد"};
  const normalize = s => (s || "").toLowerCase()
    .replace(/[ً-ْٰـ]/g, "")
    .replace(/[إأآٱ]/g, "ا").replace(/ة/g, "ه").replace(/ى/g, "ي").replace(/[ؤئ]/g, "ي")
    .replace(/[٠-٩]/g, d => "٠١٢٣٤٥٦٧٨٩".indexOf(d))
    .replace(/(.)\1{2,}/g, "$1$1")
    .split(/([a-z0-9]+|[؀-ۿ]+)/).map(w => ARABIZI[w] || (w.startsWith("ال") && w.length > 4 ? w.slice(2) : w)).join("");
  const tokens = s => normalize(s).match(/[a-z0-9][a-z0-9_+\-.]*|[؀-ۿ]+/g) || [];
  const langOf = s => /[؀-ۿ]/.test(s || "") ? "ar" : "en";
  const lev = (a, b) => {
    if (Math.abs(a.length - b.length) > 2) return 9;
    let prev = [...Array(b.length + 1).keys()];
    for (let i = 1; i <= a.length; i++) {
      const cur = [i];
      for (let j = 1; j <= b.length; j++)
        cur.push(Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] !== b[j - 1])));
      prev = cur;
    }
    return prev[b.length];
  };
  function has(norm, toks, phrases, fuzzy = true) {
    return phrases.some(raw => {
      const p = normalize(raw);
      if (p.includes(" ")) return norm.includes(p);
      if (toks.includes(p)) return true;
      return fuzzy && p.length >= 4 && toks.some(t => lev(t, p) <= (p.length < 7 ? 1 : 2));
    });
  }
  const T = (lang, en, ar) => lang === "ar" ? ar : en;
  const projectLines = () => PROJECTS.slice(0, 6).map(p => `- **${p.name}** — ${p.desc} ${p.url}`).join("\n");
  const ANSWERS = {
    about_ahmed: ["**Ahmed Farag** — Computer & Telecommunication Engineering student at Mansoura National University (graduating 2029), based between Mansoura and Cairo. He builds Go payment systems, cloud backends, web apps and AI features; trained in AWS at NTI and AI apps with Google Build with AI / ITI. 62 public GitHub repos, 15 live deployments.",
                  "**أحمد فراج** — طالب هندسة حاسبات واتصالات بجامعة المنصورة الأهلية (تخرج 2029)، بين المنصورة والقاهرة. بيبني أنظمة دفع بـ Go وباك إند سحابي ومواقع وAI؛ تدريب AWS في NTI وAI مع Google/ITI. عنده 62 repo و15 مشروع لايف."],
    projects: [`Top projects:\n${projectLines()}\nSay *open hotel* (or any name) and I will open it.`,
               `أهم المشاريع:\n${projectLines()}\nقول *افتح الأوتيل* (أو أي اسم) وأنا أفتحه.`],
    services: ["Services: **Go payment systems & APIs**, full-stack web apps/dashboards (TypeScript, Python), AWS/Google Cloud backends, AI/ML integration, automation, games/3D. Say *start a project* and I will open an email draft.",
               "الخدمات: **أنظمة دفع وAPI بـ Go**، مواقع وداشبورد (TypeScript وPython)، باك إند AWS/Google Cloud، دمج AI، أتمتة، ألعاب 3D. قول *ابدأ مشروع* وأفتح لك إيميل جاهز."],
    pricing: ["Ahmed's rate is **$15/hour** on Freelancer; fixed-price projects are quoted after a free discussion of scope and timeline. Say *compose email* and I will draft it for you.",
              "سعر أحمد **15 دولار/ساعة** على Freelancer، والمشاريع بسعر ثابت بتتسعر بعد مناقشة مجانية للنطاق والمدة. قول *اكتب إيميل* وأجهزه لك."],
    contact: [`Email: **${EMAIL}** (say *copy email* or *compose email*). Portfolio: ${LINKS.portfolio} · GitHub: ${LINKS.github} · Freelancer: ${LINKS.freelancer}`,
              `الإيميل: **${EMAIL}** (قول *انسخ الإيميل* أو *اكتب إيميل*). البورتفوليو: ${LINKS.portfolio} · GitHub: ${LINKS.github} · Freelancer: ${LINKS.freelancer}`],
    skills: ["**Go · Python · C++ · C · Java**, TypeScript/JavaScript, FastAPI, AWS, Google Cloud, SQL, REST APIs, ML/AI, telecom (RAN/RF, fiber). Spoken: Arabic native, English fluent, German B2, French learning.",
             "**Go · Python · C++ · C · Java**، TypeScript/JavaScript، FastAPI، AWS، Google Cloud، SQL، REST APIs، AI، اتصالات (RAN/RF وفايبر). لغات: عربي أصلي، إنجليزي بطلاقة، ألماني B2، فرنساوي بيتعلم."],
    experience: ["Experience: Telecom trainee at Netnova and Telecom Egypt, Cloud Solutions Architect intern at NTI (AWS), Google Build with AI with ITI, cybersecurity intern, FORMULA MNU software team, IEEE Computer Society member.",
                 "الخبرة: تدريب اتصالات في Netnova وTelecom Egypt، تدريب Cloud/AWS في NTI، Google Build with AI مع ITI، تدريب سيبراني، فريق FORMULA MNU، عضو IEEE Computer Society."],
    availability: ["Available remote full-time or part-time during term, on-site in Egypt in summer. Say *hire Ahmed* or *compose email* to start.",
                   "متاح ريموت فول تايم أو بارت تايم وقت الدراسة، وحضوري في مصر في الصيف. قول *وظف أحمد* أو *اكتب إيميل* للبدء."],
    process: ["How it works: free discussion → clear plan, timeline and price → daily updates → tested delivery with live demo. Say *start a project*.",
              "طريقة الشغل: مناقشة مجانية ← خطة ومدة وسعر واضحين ← تحديثات يومية ← تسليم متجرب بلايف ديمو. قول *ابدأ مشروع*."],
    education: ["Computer & Telecommunication Engineering, Mansoura National University, expected 2029. GPA 3.33, 5 semesters completed.",
                "هندسة حاسبات واتصالات، جامعة المنصورة الأهلية، تخرج متوقع 2029. المعدل 3.33، خلص 5 ترمات."],
    location: ["Based between Mansoura and Cairo, Egypt; works remote worldwide.",
               "بين المنصورة والقاهرة، مصر؛ وبيشتغل ريموت مع أي مكان في العالم."],
    who_are_you: ["I am Ahmed Farag's bilingual assistant chatbot — I answer about Ahmed, his projects, services and pricing, and I can *do* things: open links, compose email, calculate, search projects, change theme. Try: *open github*, *احسب 15*40*, *افتح الأوتيل*.",
                  "أنا شات بوت مساعد أحمد فراج — بجاوب عن أحمد ومشاريعه وخدماته وأسعاره، وبقدر *أنفذ*: أفتح لينكات، أكتب إيميل، أحسب، أدور في المشاريع، أغير الثيم. جرب: *افتح جيت هاب*، *احسب 15*40*."],
    help: ["I can: answer about Ahmed/projects/services/pricing/contact · **open** portfolio/GitHub/Freelancer/any project · **compose/copy email** · **download CV** · **calculate** (احسب 12*8) · **time/date** · **search projects** · **theme** light/dark · **clear/export chat**. Ask in Arabic or English, any phrasing.",
           "أقدر: أجاوب عن أحمد/المشاريع/الخدمات/الأسعار/التواصل · **أفتح** البورتفوليو/GitHub/Freelancer/أي مشروع · **أكتب/أنسخ الإيميل** · **أنزل CV** · **أحسب** (احسب 12*8) · **الوقت/التاريخ** · **أدور في المشاريع** · **الثيم** فاتح/غامق · **أمسح/أصدر الشات**. اسأل عربي أو إنجليزي بأي صياغة."],
  };
  const PATTERNS = [
    ["greeting", ["hello","hi","hey","salam","سلام","اهلا","مرحبا","صباح","مساء","ازيك","هاي"]],
    ["how_are_you", ["how are you","عامل ايه","اخبارك"]],
    ["thanks", ["thanks","thank you","شكرا","متشكر","تسلم"]],
    ["goodbye", ["bye","goodbye","مع السلامه","باي"]],
    ["joke", ["joke","نكته","ضحكني"]],
    ["who_are_you", ["who are you","انت مين","مين انت","your name","اسمك ايه"]],
    ["help", ["help","menu","options","مساعده","تقدر تعمل ايه","what can you do","اوامر"]],
    ["about_ahmed", ["who is ahmed","about ahmed","احمد مين","مين احمد","عن احمد","عرفني باحمد"]],
    ["projects", ["projects","مشاريع","اعماله","show work","وريني شغله"]],
    ["services", ["services","خدمات","بيقدم ايه","what does he do","بيعمل ايه"]],
    ["pricing", ["price","pricing","cost","بكام","سعر","اسعار","تكلفه","how much"]],
    ["contact", ["contact","تواصل","اكلمه ازاي","reach him"]],
    ["skills", ["skills","مهارات","لغات برمجه","tech stack","بيعرف ايه"]],
    ["experience", ["experience","خبره","اشتغل فين","background"]],
    ["availability", ["available","متاح","hire","وظف","توظيف","يشتغل معايا"]],
    ["process", ["how does it work","طريقه الشغل","نبدا ازاي","process","خطوات"]],
    ["education", ["education","جامعه ايه","يدرس","university","تخرج"]],
    ["location", ["where","فين","مكان","location","عايش فين"]],
  ];
  const FOLLOWUPS = {
    more: ["more","details","tell me more","المزيد","تفاصيل","كمل","وبعدين","explain more","اشرح اكتر"],
    why: ["why","ليه","لماذا"],
    yes: ["yes","ok","okay","تمام","ايوه","ماشي","حاضر","sure"],
    no: ["no","لا","مش عايز"],
    link: ["link","لينك","رابط","open it","افتحه","افتحها"],
    price: ["how much","بكام","سعره","سعرها"],
  };
  const findProject = (norm, toks) => PROJECTS.find(p => has(norm, toks, [p.name.toLowerCase(), ...p.aliases]));
  const findLink = (norm, toks) => {
    const table = [["portfolio",["portfolio","بورتفوليو","موقعه","website","site"]],
                   ["github",["github","جيت هاب","جيتهاب"]],
                   ["freelancer",["freelancer","فريلانسر","فري لانسر"]],
                   ["linkedin",["linkedin","لينكد ان","لينكدان"]]];
    const hit = table.find(([, words]) => has(norm, toks, words));
    return hit && hit[0];
  };

  /* Safe calculator: recursive descent, no eval. */
  function calculate(expr) {
    expr = normalize(expr).replace(/×/g, "*").replace(/÷/g, "/").replace(/\^/g, "**").replace(/,/g, ".");
    if (!/^[0-9+\-*/().\s%sqrt]+$/.test(expr) || !/\d/.test(expr)) return null;
    const toks = expr.match(/sqrt|\*\*|\d+(?:\.\d+)?|[+\-*/() %]/g)?.filter(t => t.trim());
    if (!toks) return null;
    let i = 0;
    const peek = () => toks[i], next = () => toks[i++];
    function parseExpr() { let v = parseTerm(); while (peek() === "+" || peek() === "-") v = next() === "+" ? v + parseTerm() : v - parseTerm(); return v; }
    function parseTerm() { let v = parseFactor(); while (["*", "/", "%"].includes(peek())) { const op = next(), r = parseFactor(); v = op === "*" ? v * r : op === "/" ? v / r : v % r; } return v; }
    function parseFactor() { let v = parseUnary(); if (peek() === "**") { next(); v = v ** parseFactor(); } return v; }
    function parseUnary() {
      if (peek() === "-") { next(); return -parseUnary(); }
      if (peek() === "+") { next(); return parseUnary(); }
      if (peek() === "sqrt") { next(); return Math.sqrt(parseUnary()); }
      if (peek() === "(") { next(); const v = parseExpr(); if (next() !== ")") throw 0; return postfix(v); }
      const n = Number(next()); if (Number.isNaN(n)) throw 0; return postfix(n);
    }
    function postfix(v) { if (peek() === "%") { next(); return v / 100; } return v; }
    try { const v = parseExpr(); return i === toks.length && Number.isFinite(v) && Math.abs(v) < 1e15 ? v : null; }
    catch { return null; }
  }
  const fmtNum = v => Number.isInteger(v) ? String(v) : String(Number(v.toFixed(6)));
  const result = (intent, lang, answer, action = null, topic = intent, confidence = 0.95) =>
    ({intent, lang, answer, action, topic, confidence});

  function lastTopic(history) {
    for (const m of [...(history || [])].reverse()) {
      if (m.role === "user" && m.text) {
        const found = detect(m.text, [], 1);
        if (found && !["fallback","yes","no","more"].includes(found.intent)) return found.topic;
      }
    }
    return null;
  }

  function detect(message, history = [], depth = 0) {
    const raw = (message || "").trim();
    if (!raw) return null;
    const lang = langOf(raw), norm = normalize(raw), toks = tokens(raw);
    const topic = depth === 0 ? lastTopic(history) : null;
    const project = findProject(norm, toks);
    const H = (...p) => has(norm, toks, p);

    if (H("calculate","calc","احسب","حساب","كام يساوي") || /^[\d\s+\-*/().%^×÷]+$/.test(norm)) {
      const expr = /^[\d\s+\-*/().%^×÷]+$/.test(norm) ? norm : norm.replace(/^.*?(?=[\d(])/, "");
      const value = calculate(expr);
      if (value !== null) return result("calculate", lang, `\`${expr.trim()} = **${fmtNum(value)}**\``, null, "calculate");
    }
    if (H("what time","time now","الساعه كام","الوقت","date today","تاريخ النهارده","النهارده ايه","what day")) {
      const now = new Date();
      const text = lang === "ar"
        ? `النهارده ${now.toLocaleDateString("ar-EG", {weekday:"long", year:"numeric", month:"2-digit", day:"2-digit"})} والساعة ${now.toLocaleTimeString("ar-EG", {hour:"2-digit", minute:"2-digit"})}.`
        : `It is ${now.toLocaleDateString("en-GB", {weekday:"long", year:"numeric", month:"2-digit", day:"2-digit"})}, ${now.toLocaleTimeString("en-GB", {hour:"2-digit", minute:"2-digit"})}.`;
      return result("time", lang, text, null, "time");
    }
    if (H("copy email","انسخ الايميل","انسخ ايميل","copy his email"))
      return result("copy_email", lang, T(lang, `Copied: **${EMAIL}**`, `اتنسخ: **${EMAIL}**`), {type:"copy", text:EMAIL}, "contact");
    if (H("compose email","send email","start a project","ابدأ مشروع","ابدا مشروع","اكتب ايميل","ابعت ايميل","راسله","hire ahmed","وظف احمد"))
      return result("compose_email", lang, T(lang, "Opening an email draft to Ahmed…", "بفتح إيميل جاهز لأحمد…"), {type:"open_url", url:LINKS.email}, "contact");
    if (H("download cv","نزل cv","حمل cv","download resume","السيره الذاتيه","cv"))
      return result("download_cv", lang, T(lang, "Downloading Ahmed's CV…", "بنزل CV أحمد…"), {type:"download", url:LINKS.cv, filename:"Ahmed-Farag-CV.html"}, "about_ahmed");
    if (H("download portfolio","نزل البورتفوليو","حمل البورتفوليو"))
      return result("download_portfolio", lang, T(lang, "Opening the portfolio to save/print…", "بفتح البورتفوليو للحفظ/الطباعة…"), {type:"open_url", url:LINKS.portfolio}, "projects");
    if (H("dark mode","light mode","theme","الثيم","الوضع الليلي","الوضع النهاري","غير الشكل","فاتح","غامق")) {
      const mode = H("light","فاتح","نهاري") ? "light" : H("dark","غامق","ليلي") ? "dark" : "toggle";
      return result("theme", lang, T(lang, `Theme: ${mode}.`, `الثيم: ${mode}.`), {type:"theme", mode}, "theme");
    }
    if (H("clear chat","امسح الشات","مسح المحادثه","clear conversation"))
      return result("clear", lang, T(lang, "Chat cleared.", "الشات اتمسح."), {type:"clear_chat"}, "chat");
    if (H("export chat","صدر الشات","نزل المحادثه","export conversation"))
      return result("export", lang, T(lang, "Exporting this conversation…", "بصدر المحادثة…"), {type:"export_chat"}, "chat");
    if (H("new chat","محادثه جديده","شات جديد"))
      return result("new_chat", lang, T(lang, "New conversation started.", "محادثة جديدة بدأت."), {type:"new_chat"}, "chat");
    if (H("speak arabic","اتكلم عربي","بالعربي"))
      return result("language", "ar", "تمام، هكلمك بالعربي.", {type:"set_language", lang:"ar"}, "language");
    if (H("speak english","اتكلم انجليزي","بالانجليزي","in english"))
      return result("language", "en", "Sure, switching to English.", {type:"set_language", lang:"en"}, "language");
    if (H("search projects","دور في المشاريع","ابحث في المشاريع","find project")) {
      const query = toks.filter(t => !["search","find","projects","project","دور","ابحث","في","مشاريع","مشروع"].includes(t));
      const hits = PROJECTS.filter(p => !query.length || query.some(q => normalize(`${p.name} ${p.desc} ${p.aliases.join(" ")}`).includes(q)));
      const lines = hits.map(p => `- **${p.name}** — ${p.desc} ${p.url}`).join("\n") || T(lang, "No matching project.", "مفيش مشروع مطابق.");
      return result("search_projects", lang, lines, null, "projects");
    }
    if (H("open","افتح","وريني","show me","go to","روح")) {
      if (project) return result("open_project", lang, T(lang, `Opening **${project.name}**…`, `بفتح **${project.name}**…`), {type:"open_url", url:project.url}, "projects");
      const key = findLink(norm, toks);
      if (key) return result("open_link", lang, T(lang, `Opening **${key}**…`, `بفتح **${key}**…`), {type:"open_url", url:LINKS[key]}, key);
    }

    if (topic && toks.length <= 6) {
      for (const [kind, phrases] of Object.entries(FOLLOWUPS)) {
        if (!has(norm, toks, phrases, false)) continue;
        if (kind === "price") return result("pricing", lang, T(lang, ...ANSWERS.pricing), null, "pricing");
        if (kind === "link") {
          const url = LINKS[topic] || LINKS.portfolio;
          return result("open_link", lang, T(lang, `Opening ${url} …`, `بفتح ${url} …`), {type:"open_url", url}, topic);
        }
        if (["more","why","yes"].includes(kind) && ANSWERS[topic])
          return result(topic, lang, T(lang, ...ANSWERS[topic]), null, topic);
        if (kind === "no")
          return result("no", lang, T(lang, "No problem — ask me anything else, or say *help*.", "ولا يهمك — اسألني أي حاجة تانية، أو قول *مساعدة*."), null, topic);
      }
    }
    if (project && H("what is","ايه","عن","tell me","كلمني"))
      return result("project_info", lang, `**${project.name}** — ${project.desc}\n${project.url}`, null, "projects");

    for (const [intent, phrases] of PATTERNS) {
      if (!H(...phrases)) continue;
      if (intent === "greeting") return result(intent, lang, T(lang, "Hello! Ask me about Ahmed, his projects or pricing — or tell me to *open GitHub*, *compose email*, *calculate 15*40*.", "أهلًا! اسألني عن أحمد أو مشاريعه أو الأسعار — أو قولي *افتح جيت هاب*، *اكتب إيميل*، *احسب 15*40*."), null, "greeting");
      if (intent === "how_are_you") return result(intent, lang, T(lang, "All good, ready to help. What do you need?", "تمام الحمد لله، جاهز أساعدك. محتاج إيه؟"), null, "greeting");
      if (intent === "thanks") return result(intent, lang, T(lang, "You're welcome! Anything else?", "العفو! أي حاجة تانية؟"), null, "greeting");
      if (intent === "goodbye") return result(intent, lang, T(lang, `Goodbye! Ahmed's email is ${EMAIL}`, `مع السلامة! إيميل أحمد ${EMAIL}`), null, "greeting");
      if (intent === "joke") return result(intent, lang, T(lang, "Why do programmers prefer dark mode? Because light attracts bugs. 🐛", "ليه المبرمجين بيحبوا الوضع الليلي؟ عشان النور بيجيب bugs. 🐛"), null, "joke");
      if (ANSWERS[intent]) return result(intent, lang, T(lang, ...ANSWERS[intent]), null, intent);
    }
    return null;
  }

  function clarify(message) {
    const lang = langOf(message);
    return result("clarify", lang, T(lang,
      "I want to help, but I am not sure what you mean. Do you mean Ahmed's **projects**, **services**, **pricing**, or **contact**? You can also command me: *open GitHub*, *download CV*, *احسب 12*8*.",
      "عايز أساعدك بس مش متأكد قصدك إيه. تقصد **مشاريع** أحمد، ولا **خدماته**، ولا **الأسعار**، ولا **التواصل**؟ وتقدر تأمرني: *افتح جيت هاب*، *نزل CV*، *احسب 12*8*."),
      null, "clarify", 0.3);
  }

  const SYNONYMS = {price:"سعر بكام",pricing:"سعر",cost:"تكلفه",سعر:"price",بكام:"price",
    project:"مشروع",مشاريع:"projects",service:"خدمات",خدمات:"services",
    contact:"تواصل",تواصل:"contact",hire:"توظيف",skill:"مهارات",مهارات:"skills"};
  const expandQuery = text => [...tokens(text), ...tokens(text).map(t => SYNONYMS[t]).filter(Boolean)].join(" ");

  return {detect, clarify, calculate, normalize, tokens, langOf, expandQuery, LINKS, PROJECTS, EMAIL};
})();
if (typeof module !== "undefined") module.exports = ChatEngine;
