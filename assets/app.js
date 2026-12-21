"use strict";
/* Chatbot frontend — zero dependencies.
   Demo mode (GitHub Pages / file://): embedded TF-IDF knowledge engine.
   Live mode (FastAPI backend on same origin): SSE token streaming. */

const KB = [
 {id:"about",title:"About this chatbot",source:"README",tags:"chatbot rag tf-idf fastapi",
  text:"This chatbot answers questions from a local knowledge base using TF-IDF retrieval-augmented generation. It needs no external API key: documents are chunked, indexed with TF-IDF, and the most relevant passages are retrieved by cosine similarity and cited in the answer. An optional LLM can be enabled with environment variables to rephrase retrieved passages."},
 {id:"architecture",title:"Architecture",source:"docs/architecture.md",tags:"architecture backend frontend streaming",
  text:"The system has three layers. The frontend is a dependency-free HTML, CSS and JavaScript chat interface with streaming typing, markdown-lite rendering, suggested prompts and a conversation history sidebar. The backend is a FastAPI service exposing health, chat, streaming chat, search and document-ingestion endpoints. The retrieval layer is a pure-Python TF-IDF index, so the whole stack runs with no ML dependencies and the static frontend also works alone on GitHub Pages with an embedded JavaScript knowledge engine."},
 {id:"add-docs",title:"Adding your own documents",source:"README",tags:"documents ingest upload knowledge",
  text:"Add knowledge two ways. Edit data/knowledge.json and restart the backend, or POST a document with id, title and text to the /api/documents endpoint and it is chunked and indexed immediately. Long documents are split into overlapping chunks so retrieval stays precise. Keep each document focused on one topic and give it descriptive tags for better matching."},
 {id:"llm",title:"Optional LLM mode",source:"README",tags:"llm openai api key env",
  text:"LLM mode is optional and off by default. Set LLM_API_KEY, LLM_BASE_URL and LLM_MODEL in the environment to have an OpenAI-compatible model compose the final answer from retrieved passages. Without those variables the chatbot answers extractively from the knowledge base, which is free, private and works offline."},
 {id:"deploy",title:"Deployment",source:"README",tags:"deploy docker github pages hosting",
  text:"Deploy the frontend alone to GitHub Pages for a zero-cost demo with the built-in JavaScript knowledge engine, or run the full stack with Docker: docker build and docker run expose the FastAPI backend and serve the frontend from the same origin. Locally, uvicorn backend.app:app --reload starts everything on port 8000."},
 {id:"privacy",title:"Privacy and safety",source:"README",tags:"privacy security offline",
  text:"In default mode nothing leaves the machine: retrieval and answer composition happen locally, conversation history is stored only in the browser local storage, and no tracking or analytics is included. User input is escaped before markdown rendering to prevent HTML injection."},
 {id:"ahmed",title:"About the author",source:"profile",tags:"ahmed author engineer telecom cloud",
  text:"Ahmed Farag is a Computer and Telecommunication Engineering student working across telecom, cloud, software and AI. His projects span distributed systems, payment ledgers, observability platforms and developer tooling, with a focus on production-grade engineering practices: tests, documentation, CI and clean architecture."},
 {id:"services",title:"Ahmed services",source:"profile",tags:"services خدمات go payment web cloud ai",
  text:"Ahmed offers Go payment systems and APIs, full-stack web apps and dashboards in TypeScript and Python, AWS and Google Cloud backends, AI and ML integration, automation and 3D games. Say start a project to compose an email."},
 {id:"pricing",title:"Pricing",source:"profile",tags:"price pricing سعر بكام rate",
  text:"Ahmed's rate is 15 US dollars per hour on Freelancer. Fixed-price projects are quoted after a free discussion of scope and timeline, with daily updates and tested delivery."},
 {id:"contact",title:"Contact Ahmed",source:"profile",tags:"contact تواصل email ايميل",
  text:"Contact Ahmed Farag by email at ahmed.u.farag@gmail.com. Portfolio bashmohandes-ahmed.github.io, GitHub bashmohandes-ahmed, Freelancer AhmedFarag123."},
 {id:"projects",title:"Ahmed projects",source:"profile",tags:"projects مشاريع hotel payledger ravens campuscore game",
  text:"Top projects: Farag Hotel luxury booking platform in 79 languages, PayLedger double-entry payment ledger in Go, PulseMesh telemetry platform, Ravens Match Center, CampusCore student system, The Cars Game 3D driving game. 62 public GitHub repositories and 15 live deployments."},
 {id:"limits",title:"Limitations",source:"README",tags:"limitations accuracy",
  text:"Extractive TF-IDF answering is transparent and cited, but it cannot reason beyond the knowledge base. If retrieval confidence is low the chatbot says so instead of hallucinating, and suggests rephrasing or adding a document on the topic. Enabling the optional LLM improves fluency while keeping answers grounded in retrieved passages."},
];
const SUGGESTIONS = ["افتح جيت هاب","مين أحمد؟","بكام الشغل؟","Open the hotel","احسب 15*40","Download CV","What are his projects?","اكتب إيميل"];
const STOP = new Set("a an the is are to of in on for with and or what how why when where who can you i me my do does please tell explain".split(" "));
const tokenize = s => ChatEngine.tokens(s).filter(t => t.length > 1 && !STOP.has(t));

/* --- TF-IDF index (mirrors backend/rag.py) --- */
const IDF = (() => {
  const df = new Map();
  for (const d of KB) for (const t of new Set(tokenize(`${d.title} ${d.tags} ${d.text}`)))
    df.set(t, (df.get(t) || 0) + 1);
  return new Map([...df].map(([t, c]) => [t, Math.log((KB.length + 1) / (c + 1)) + 1]));
})();
function vector(tokens) {
  const counts = new Map(); tokens.forEach(t => counts.set(t, (counts.get(t) || 0) + 1));
  const vec = new Map([...counts].map(([t, c]) => [t, (1 + Math.log(c)) * (IDF.get(t) || 1)]));
  const norm = Math.hypot(...vec.values()) || 1;
  vec.forEach((v, t) => vec.set(t, v / norm)); return vec;
}
const DOC_VECS = KB.map(d => vector(tokenize(`${d.title}. ${d.tags}. ${d.text}`)));
function search(query, topK = 3) {
  const q = vector(tokenize(query));
  return KB.map((doc, i) => ({doc, score: [...q].reduce((s, [t, w]) => s + w * (DOC_VECS[i].get(t) || 0), 0)}))
    .filter(h => h.score >= 0.03).sort((a, b) => b.score - a.score).slice(0, topK);
}
function demoAnswer(message, history = []) {
  const found = ChatEngine.detect(message, history);
  if (found) return {text:found.answer, sources:[], confidence:found.confidence, action:found.action, intent:found.intent};
  const hits = search(ChatEngine.expandQuery(message));
  if (!hits.length || hits[0].score < 0.08) {
    const c = ChatEngine.clarify(message);
    return {text:c.answer, sources:hits.map(h => ({title:h.doc.title, score:h.score})), confidence:c.confidence, intent:"clarify"};
  }
  const terms = new Set(tokenize(message)), picked = [];
  for (const {doc} of hits) {
    const sentences = doc.text.split(/(?<=[.!?])\s+/).filter(x => x.length > 25)
      .sort((a, b) => tokenize(b).filter(t => terms.has(t)).length - tokenize(a).filter(t => terms.has(t)).length);
    for (const x of sentences.slice(0, 2)) if (!picked.includes(x)) picked.push(x);
    if (picked.length >= 4) break;
  }
  const cites = hits.map(h => `- **${h.doc.title}** (\`${h.doc.source}\`, relevance ${h.score.toFixed(2)})`).join("\n");
  return {text:`${picked.slice(0, 4).join(" ")}\n\n**Sources**\n${cites}`,
          sources:hits.map(h => ({title:h.doc.title, score:h.score})), confidence:hits[0].score};
}

/* --- Actions: the chatbot DOES what you ask --- */
function executeAction(action) {
  if (!action) return;
  if (action.type === "open_url") window.open(action.url, "_blank", "noopener");
  else if (action.type === "copy") navigator.clipboard?.writeText(action.text);
  else if (action.type === "download") {
    const a = document.createElement("a");
    a.href = action.url; a.download = action.filename || ""; a.target = "_blank"; a.rel = "noopener";
    document.body.appendChild(a); a.click(); a.remove();
  }
  else if (action.type === "theme") {
    const light = action.mode === "light" || (action.mode === "toggle" && !document.body.classList.contains("light"));
    document.body.classList.toggle("light", light);
    localStorage.setItem("chatbot.theme", light ? "light" : "dark");
  }
  else if (action.type === "clear_chat") $("clearBtn").click();
  else if (action.type === "export_chat") $("exportBtn").click();
  else if (action.type === "new_chat") $("newChat").click();
  else if (action.type === "set_language") {
    document.documentElement.lang = action.lang;
    document.documentElement.dir = action.lang === "ar" ? "rtl" : "ltr";
    localStorage.setItem("chatbot.lang", action.lang);
  }
}

/* --- Markdown-lite (escape first: no HTML injection) --- */
const escapeHtml = s => s.replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
function markdown(src) {
  const blocks = escapeHtml(src).split(/\n{2,}/);
  return blocks.map(block => {
    if (block.startsWith("```")) return `<pre><code>${block.replace(/```\w*\n?|```$/g, "")}</code></pre>`;
    const lines = block.split("\n");
    const inline = s => s
      .replace(/`([^`]+)`/g, "<code>$1</code>")
      .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
      .replace(/(^|\W)\*([^*\n]+)\*/g, "$1<em>$2</em>")
      .replace(/\[([^\]]+)\]\((https?:[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>');
    if (lines.every(l => l.trim().startsWith("- ")))
      return `<ul>${lines.map(l => `<li>${inline(l.trim().slice(2))}</li>`).join("")}</ul>`;
    return `<p>${lines.map(inline).join("<br>")}</p>`;
  }).join("");
}

/* --- State: conversations in localStorage --- */
const $ = id => document.getElementById(id);
let store = JSON.parse(localStorage.getItem("chatbot.v2") || "null") || {conversations:[], activeId:null};
let liveBackend = false;
const save = () => localStorage.setItem("chatbot.v2", JSON.stringify(store));
const active = () => store.conversations.find(c => c.id === store.activeId);
function newConversation() {
  const c = {id: Date.now().toString(36), title:"New conversation", messages:[]};
  store.conversations.unshift(c); store.activeId = c.id; save(); render();
}
function render() {
  const c = active();
  $("chatTitle").textContent = c?.title || "New conversation";
  $("history").innerHTML = store.conversations.map(x =>
    `<button class="${x.id === store.activeId ? "active" : ""}" data-id="${x.id}">${escapeHtml(x.title)}</button>`).join("");
  $("history").querySelectorAll("button").forEach(b => b.onclick = () => {
    store.activeId = b.dataset.id; save(); render(); $("sidebar").classList.remove("open");
  });
  const box = $("messages"); box.innerHTML = "";
  if (!c || !c.messages.length)
    box.innerHTML = `<div class="hero"><h2>Ask the knowledge base</h2>
      <p>Retrieval-augmented answers with citations — running entirely in your browser, or against the FastAPI backend when available.</p></div>`;
  else c.messages.forEach(m => box.appendChild(messageEl(m.role, m.text, m.sources, m.confidence)));
  box.scrollTop = box.scrollHeight;
}
function messageEl(role, text, sources = [], confidence) {
  const el = document.createElement("div"); el.className = `msg ${role}`;
  const chips = (sources || []).map(s => `<span class="chip">${escapeHtml(s.title)} · ${Number(s.score).toFixed(2)}</span>`).join("");
  el.innerHTML = `<div class="avatar">${role === "user" ? "You"[0] : "◆"}</div>
    <div class="bubble"><div class="body">${markdown(text)}</div>
    ${role === "assistant" ? `<div class="meta">${chips}${confidence != null ? `<span>confidence ${Number(confidence).toFixed(2)}</span>` : ""}
      <button class="copy" title="Copy answer">Copy</button></div>` : ""}</div>`;
  const copy = el.querySelector(".copy");
  if (copy) copy.onclick = () => { navigator.clipboard?.writeText(text); copy.textContent = "Copied"; setTimeout(() => copy.textContent = "Copy", 1200); };
  return el;
}

/* --- Streaming: live SSE when backend present, simulated typing otherwise --- */
async function streamAnswer(message, bubbleBody) {
  if (liveBackend) {
    try {
      const res = await fetch("api/chat/stream", {method:"POST", headers:{"Content-Type":"application/json"},
        body: JSON.stringify({message, history: active().messages.slice(-10)})});
      if (!res.ok || !res.body) throw new Error("stream failed");
      const reader = res.body.getReader(), decoder = new TextDecoder();
      let buffer = "", text = "", meta = {};
      for (;;) {
        const {done, value} = await reader.read(); if (done) break;
        buffer += decoder.decode(value, {stream:true});
        const parts = buffer.split("\n\n"); buffer = parts.pop();
        for (const part of parts) {
          if (!part.startsWith("data:")) continue;
          const data = JSON.parse(part.slice(5));
          if (data.token) { text += data.token; bubbleBody.innerHTML = markdown(text); bubbleBody.classList.add("cursor"); }
          if (data.done) meta = data;
        }
        $("messages").scrollTop = $("messages").scrollHeight;
      }
      bubbleBody.classList.remove("cursor");
      executeAction(meta.action);
      return {text: text.trim(), sources: meta.sources || [], confidence: meta.confidence, action: meta.action};
    } catch { liveBackend = false; setMode(); /* fall through to demo */ }
  }
  const result = demoAnswer(message, (active()?.messages || []).slice(0, -1));
  executeAction(result.action);
  const words = result.text.split(" ");
  let shown = "";
  for (const word of words) {
    shown += (shown ? " " : "") + word;
    bubbleBody.innerHTML = markdown(shown); bubbleBody.classList.add("cursor");
    $("messages").scrollTop = $("messages").scrollHeight;
    await new Promise(r => setTimeout(r, 14 + Math.random() * 22));
  }
  bubbleBody.classList.remove("cursor");
  return result;
}

async function send(message) {
  message = message.trim(); if (!message) return;
  if (!active()) newConversation();
  const c = active();
  if (!c.messages.length) c.title = message.slice(0, 48);
  c.messages.push({role:"user", text:message}); save(); render();
  $("sendBtn").disabled = true;
  const pending = messageEl("assistant", ""); pending.querySelector(".body").innerHTML =
    `<span class="typing"><i></i><i></i><i></i></span>`;
  $("messages").appendChild(pending); $("messages").scrollTop = $("messages").scrollHeight;
  await new Promise(r => setTimeout(r, 350));
  const result = await streamAnswer(message, pending.querySelector(".body"));
  c.messages.push({role:"assistant", text:result.text, sources:result.sources, confidence:result.confidence});
  save(); render(); $("sendBtn").disabled = false; $("input").focus();
}

function setMode() {
  $("modeDot").classList.toggle("live", liveBackend);
  $("modeLabel").textContent = liveBackend ? "Live backend (FastAPI)" : "Demo engine (offline)";
}

/* --- Wiring --- */
$("suggestions").innerHTML = SUGGESTIONS.map(s => `<button type="button">${s}</button>`).join("");
$("suggestions").querySelectorAll("button").forEach(b => b.onclick = () => send(b.textContent));
$("composer").onsubmit = e => { e.preventDefault(); const v = $("input").value; $("input").value = ""; autosize(); send(v); };
$("input").addEventListener("keydown", e => {
  if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); $("composer").requestSubmit(); }
});
function autosize() { const i = $("input"); i.style.height = "auto"; i.style.height = Math.min(i.scrollHeight, 160) + "px"; }
$("input").addEventListener("input", autosize);
$("newChat").onclick = () => { newConversation(); $("sidebar").classList.remove("open"); };
$("clearBtn").onclick = () => { const c = active(); if (c) { c.messages = []; c.title = "New conversation"; save(); render(); } };
$("menuBtn").onclick = () => $("sidebar").classList.toggle("open");
$("exportBtn").onclick = () => {
  const c = active(); if (!c) return;
  const md = `# ${c.title}\n\n` + c.messages.map(m => `**${m.role === "user" ? "You" : "Chatbot"}:**\n\n${m.text}`).join("\n\n---\n\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([md], {type:"text/markdown"}));
  a.download = "conversation.md"; a.click(); URL.revokeObjectURL(a.href);
};

if (localStorage.getItem("chatbot.theme") === "light") document.body.classList.add("light");
if (localStorage.getItem("chatbot.lang") === "ar") { document.documentElement.lang = "ar"; document.documentElement.dir = "rtl"; }
if (!store.conversations.length) newConversation(); else render();
if (location.protocol.startsWith("http")) {
  fetch("api/health", {signal: AbortSignal.timeout(1500)})
    .then(r => { liveBackend = r.ok; setMode(); }).catch(() => setMode());
} else setMode();
