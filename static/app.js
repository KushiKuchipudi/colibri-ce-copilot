// CE Compliance Copilot: front end (vanilla JS, no build step).
const STORE_KEY = "ce-copilot-profile";
const MAX_STATES = 3;
const STATUS_LABEL = { complete: "Complete", on_track: "On track", at_risk: "At risk", overdue: "Overdue" };

const $ = (sel, root = document) => root.querySelector(sel);
const app = $("#app");

let meta = null;
let profile = null;   // { name, title, profession, licenses:[{state, expires_on}], credits:[] , presetId? }
let result = null;    // { analysis, plan }
let uploadErrors = [];
let draft = null;     // setup form state

// ---------- helpers ----------
function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
const fmtHours = h => `${+(+h).toFixed(2)} hr${+h === 1 ? "" : "s"}`;
function fmtDate(iso) {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(y, m - 1, d).toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
}
function daysText(n) {
  if (n < 0) return `${-n} day${n === -1 ? "" : "s"} overdue`;
  if (n === 0) return "due today";
  return `${n} day${n === 1 ? "" : "s"} left`;
}
const stateName = code => meta.state_names[code] || code;
const topicLabel = id => meta.topics[id] || id;
const professionLabel = p => meta.professions[p] || p;
const todayISO = () => new Date().toLocaleDateString("en-CA");

function toast(msg) {
  const t = $("#toast");
  t.textContent = msg;
  t.hidden = false;
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => (t.hidden = true), 2600);
}

async function api(path, options = {}) {
  const res = await fetch(path, { headers: { "Content-Type": "application/json" }, ...options });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try { const j = await res.json(); if (typeof j.detail === "string") detail = j.detail; } catch {}
    throw new Error(detail);
  }
  return res;
}

function save() {
  if (profile) localStorage.setItem(STORE_KEY, JSON.stringify(profile));
  else localStorage.removeItem(STORE_KEY);
}

function loadSaved() {
  try {
    const p = JSON.parse(localStorage.getItem(STORE_KEY) || "null");
    if (p && meta.professions[p.profession] && Array.isArray(p.licenses) && Array.isArray(p.credits)) return p;
  } catch {}
  return null;
}

// ---------- data flow ----------
async function refresh() {
  try {
    const res = await api("/api/analyze", {
      method: "POST",
      body: JSON.stringify({ profession: profile.profession, licenses: profile.licenses, credits: profile.credits }),
    });
    result = await res.json();
    renderDashboard();
  } catch (e) {
    app.innerHTML = `<div class="card own section"><h2>Something went wrong</h2><p>${esc(e.message)}</p>
      <button class="btn" id="err-reset">Start over</button></div>`;
    $("#err-reset").onclick = resetAll;
  }
}

function setProfile(p) {
  profile = p;
  uploadErrors = [];
  save();
  resetCopilot();
  refresh();
}

function resetAll() {
  profile = null;
  result = null;
  save();
  resetCopilot();
  closeCopilot();
  renderSetup();
}

// ---------- setup screen ----------
function newDraft(base) {
  const profession = base?.profession || "nursing";
  return {
    name: base?.name || "",
    profession,
    states: base ? base.licenses.map(l => l.state) : [],
    expiry: Object.fromEntries((base?.licenses || []).map(l => [l.state, l.expires_on])),
    credits: base?.credits || [],
    title: base?.title || "",
    editing: !!base,
    hint: "",
  };
}

function renderSetup(base = null) {
  draft = newDraft(base);
  $("#copilot-fab").hidden = true;
  $("#topbar-right").innerHTML = "";
  const presetCards = meta.presets.map(p => `
    <button class="card preset" data-preset="${esc(p.id)}">
      <div class="who">${esc(p.name)}, ${esc(p.title)}</div>
      <div class="what">${esc(p.blurb)}</div>
      <div class="tags">
        <span class="tag">${esc(professionLabel(p.profession))}</span>
        ${p.licenses.map(l => `<span class="tag">${esc(l.state)}</span>`).join("")}
        <span class="tag">${p.credits.length} credits</span>
      </div>
    </button>`).join("");

  app.innerHTML = `
    <section class="hero">
      <h1>${draft.editing ? "Edit your licenses" : "Know exactly where you stand in every state you're licensed."}</h1>
      <p>${draft.editing ? "Change your profession, states or renewal dates. Your credits are kept."
        : "Pick your states and load your completed CE. You'll instantly see your gaps, deadlines and the fastest way to close them."}</p>
    </section>
    ${draft.editing ? "" : `
    <section class="section">
      <div class="section-head"><h2>Try a sample profile</h2><span class="meta">One click, no typing</span></div>
      <div class="presets">${presetCards}</div>
    </section>`}
    <section class="section">
      <div class="section-head"><h2>${draft.editing ? "Your licenses" : "Or set up your own"}</h2></div>
      <div class="card own" id="own"></div>
    </section>`;

  app.querySelectorAll("[data-preset]").forEach(btn => {
    btn.onclick = () => {
      const p = meta.presets.find(x => x.id === btn.dataset.preset);
      setProfile({ presetId: p.id, name: p.name, title: p.title, profession: p.profession,
                   licenses: structuredClone(p.licenses), credits: structuredClone(p.credits) });
    };
  });
  renderOwnForm();
}

function renderOwnForm() {
  const states = meta.states_by_profession[draft.profession];
  const own = $("#own");
  own.innerHTML = `
    <label class="field-label" for="own-name">Your name</label>
    <input id="own-name" type="text" placeholder="e.g. Alex Morgan" value="${esc(draft.name)}" maxlength="60">

    <span class="field-label">Profession</span>
    <div class="segmented" role="group" aria-label="Profession">
      ${Object.entries(meta.professions).map(([id, label]) =>
        `<button type="button" data-prof="${id}" aria-pressed="${draft.profession === id}">${esc(label)}</button>`).join("")}
    </div>

    <span class="field-label">States you're licensed in <span class="muted">(up to ${MAX_STATES})</span></span>
    <div class="chips">
      ${states.map(s => `<button type="button" class="chip" data-state="${s}" aria-pressed="${draft.states.includes(s)}">${esc(stateName(s))}</button>`).join("")}
    </div>
    <div class="hint ${draft.hint ? "warn" : ""}">${esc(draft.hint)}</div>

    ${draft.states.length ? `
      <span class="field-label">License expiration dates</span>
      <div class="expiry-list">
        ${draft.states.map(s => `<div class="expiry-row"><span>${esc(stateName(s))}</span>
          <input type="date" data-expiry="${s}" value="${esc(draft.expiry[s] || meta.default_expiry[draft.profession][s])}"></div>`).join("")}
      </div>` : ""}

    <div class="own-actions">
      <button class="btn btn-primary" id="own-go" ${draft.states.length ? "" : "disabled"}>
        ${draft.editing ? "Save changes" : "Continue"}</button>
      ${draft.editing ? `<button class="btn btn-ghost" id="own-cancel">Cancel</button>` : ""}
    </div>`;

  $("#own-name").oninput = e => (draft.name = e.target.value);
  own.querySelectorAll("[data-prof]").forEach(b => b.onclick = () => {
    if (draft.profession === b.dataset.prof) return;
    draft.profession = b.dataset.prof;
    draft.states = [];
    draft.expiry = {};
    draft.credits = [];
    draft.hint = draft.editing ? "Switching profession clears your credits." : "";
    renderOwnForm();
  });
  own.querySelectorAll("[data-state]").forEach(b => b.onclick = () => {
    const s = b.dataset.state;
    draft.hint = "";
    if (draft.states.includes(s)) draft.states = draft.states.filter(x => x !== s);
    else if (draft.states.length >= MAX_STATES) draft.hint = `Up to ${MAX_STATES} states for now.`;
    else draft.states.push(s);
    renderOwnForm();
  });
  own.querySelectorAll("[data-expiry]").forEach(inp => inp.onchange = () => (draft.expiry[inp.dataset.expiry] = inp.value));
  if ($("#own-cancel")) $("#own-cancel").onclick = () => renderDashboard();
  $("#own-go").onclick = () => {
    const licenses = draft.states.map(s => ({ state: s, expires_on: draft.expiry[s] || meta.default_expiry[draft.profession][s] }));
    if (licenses.some(l => !l.expires_on)) { draft.hint = "Please enter an expiration date for each state."; return renderOwnForm(); }
    const sameProfession = draft.editing && draft.profession === profile?.profession;
    setProfile({ name: draft.name.trim() || "You",
                 title: sameProfession && draft.title ? draft.title : (draft.profession === "nursing" ? "RN" : "Agent"),
                 profession: draft.profession, licenses, credits: draft.credits });
  };
}

// ---------- dashboard ----------
function bannerHTML(analysis) {
  const { summary, states } = analysis;
  const overdue = states.filter(s => s.status === "overdue").length;
  const nxt = summary.next_deadline;
  if (summary.needs_action === 0) {
    return `<div class="banner ok"><span class="big">✓</span><div><strong>${summary.total === 1 ? "You're fully compliant." : `You're fully compliant in all ${summary.total} states.`}</strong>
      ${nxt ? `Next renewal: ${esc(nxt.state_name)} on ${fmtDate(nxt.date)}.` : ""}</div></div>`;
  }
  const kind = overdue ? "bad" : states.some(s => s.status === "at_risk") ? "warn" : "info";
  return `<div class="banner ${kind}"><span class="big">${kind === "info" ? "ⓘ" : "⚠"}</span><div>
    <strong>${summary.needs_action} of ${summary.total} license${summary.total === 1 ? "" : "s"} need${summary.needs_action === 1 ? "s" : ""} action.</strong>
    ${nxt ? ` Next deadline: <strong>${esc(nxt.state_name)}</strong>, ${fmtDate(nxt.date)} (${daysText(nxt.days_left)}).` : ""}</div></div>`;
}

function stateCardHTML(s) {
  const pct = Math.min(100, Math.round((s.hours_have / s.hours_required) * 100));
  const missing = s.topic_gaps.map(g => `<li><span class="x">✕</span><span>${esc(g.label)}</span><span class="hrs">${fmtHours(g.gap)} needed</span></li>`);
  if (s.total_gap > 0) missing.push(`<li><span class="x">✕</span><span>Total hours</span><span class="hrs">${fmtHours(s.total_gap)} short</span></li>`);
  const met = s.topics_met.map(t => `<li><span class="ok">✓</span><span>${esc(t.label)}</span><span class="hrs">${fmtHours(t.have)}</span></li>`).join("");
  return `
  <article class="card state-card ${s.status}">
    <div class="state-top">
      <div><div class="state-name">${esc(s.state_name)}</div><div class="state-license">${esc(s.license_label)}</div></div>
      <span class="pill ${s.status}">${STATUS_LABEL[s.status]}</span>
    </div>
    <div class="deadline">Renews <strong>${fmtDate(s.expires_on)}</strong> · ${daysText(s.days_left)}</div>
    <div>
      <div class="progress" role="progressbar" aria-valuenow="${pct}" aria-valuemin="0" aria-valuemax="100"><div style="width:${pct}%"></div></div>
      <div class="hours-line"><span>${+s.hours_have.toFixed(2)} of ${s.hours_required} hours</span><span>${pct}%</span></div>
    </div>
    ${missing.length ? `<div><div class="mini-title">Still needed</div><ul class="topic-list" style="margin-top:6px">${missing.join("")}</ul></div>`
      : `<div class="muted" style="font-size:14px">Nothing left to take this cycle.</div>`}
    ${met ? `<details class="met"><summary>✓ ${s.topics_met.length} required topic${s.topics_met.length === 1 ? "" : "s"} met</summary><ul class="topic-list">${met}</ul></details>` : ""}
  </article>`;
}

function planHTML(plan) {
  if (!plan.items.length) {
    return `<div class="card plan"><div class="plan-empty">🎉 No courses needed. You're covered everywhere.</div></div>`;
  }
  const rows = plan.items.map((item, i) => {
    const c = item.course;
    const closes = item.closes.map(x => x.topic_id ? `${x.state} ${x.label}` : `${x.state} hours`);
    return `
    <div class="plan-item">
      <div>
        <div class="plan-title">${esc(c.title)}</div>
        <div class="plan-meta">
          <span>${fmtHours(c.hours)}</span><span>·</span><span>$${c.price}</span><span>·</span><span>${esc(c.format)}</span>
          ${item.multi_state ? `<span class="badge-multi">★ Counts in ${item.states.length} states</span>` : ""}
        </div>
        <div class="plan-closes">Closes: ${esc([...new Set(closes)].join(" · "))}</div>
      </div>
      <div class="plan-actions">
        <button class="btn btn-sm" data-complete="${i}" title="Demo: pretend you finished this course">Mark done</button>
        <button class="btn btn-sm btn-primary" data-enroll="${i}">Enroll</button>
      </div>
    </div>`;
  }).join("");
  const leftover = plan.remaining_gaps.length
    ? `<div class="plan-empty">Some gaps can't be closed from the current catalog: ${esc(plan.remaining_gaps.map(g => `${g.state} ${g.topic_id ? topicLabel(g.topic_id) : "hours"}`).join(", "))}</div>` : "";
  return `<div class="card plan">${rows}${leftover}</div>`;
}

function creditsHTML(analysis) {
  const counted = new Map();
  const ignored = new Map();
  for (const s of analysis.states) {
    s.counted_credit_ids.forEach(id => counted.set(id, [...(counted.get(id) || []), s.state]));
    s.ignored_credits.forEach(x => ignored.set(x.id, [...(ignored.get(x.id) || []), `${s.state}: ${x.reason}`]));
  }
  if (!profile.credits.length) {
    return `<div class="card plan"><div class="plan-empty">No credits yet. Upload a file or add a course you've completed.</div></div>`;
  }
  const rows = [...profile.credits].sort((a, b) => b.completed_on.localeCompare(a.completed_on)).map(c => {
    const used = counted.get(c.id) || [];
    const note = used.length ? `Counts in ${used.join(", ")}` : (ignored.get(c.id) || []).join(" · ");
    return `<tr class="${used.length ? "" : "unused"}">
      <td><div>${esc(c.title)}</div><div class="credit-note">${esc(c.provider || "")}${c.provider ? " · " : ""}${esc(note)}</div></td>
      <td>${esc(c.topics.map(topicLabel).join(", "))}</td>
      <td>${fmtDate(c.completed_on)}</td>
      <td class="num">${fmtHours(c.hours)}</td>
      <td class="num"><button class="icon-btn" data-remove="${esc(c.id)}" aria-label="Remove ${esc(c.title)}">✕</button></td>
    </tr>`;
  }).join("");
  return `<div class="card table-wrap"><table>
    <thead><tr><th>Course</th><th>Topics</th><th>Completed</th><th class="num">Hours</th><th></th></tr></thead>
    <tbody>${rows}</tbody></table></div>`;
}

function renderDashboard() {
  if (!result) return;
  const { analysis, plan } = result;
  $("#copilot-fab").hidden = !$("#copilot").hidden;
  $("#topbar-right").innerHTML = `<span class="who">${esc(profile.name)}</span>
    <button class="btn btn-sm btn-ghost" id="reset-demo">Reset demo</button>`;
  $("#reset-demo").onclick = resetAll;

  const stateList = profile.licenses.map(l => stateName(l.state)).join(", ");
  app.innerHTML = `
    <section class="dash-head">
      <div>
        <h1>${esc(profile.name)}${profile.title ? `, ${esc(profile.title)}` : ""}</h1>
        <div class="sub">${esc(professionLabel(profile.profession))} · ${esc(stateList)}</div>
      </div>
      <div class="dash-actions"><button class="btn" id="edit-licenses">Edit licenses</button></div>
    </section>
    ${bannerHTML(analysis)}

    <section class="section">
      <div class="section-head"><h2>My licenses</h2><span class="meta">Sorted by deadline</span></div>
      <div class="states">${analysis.states.map(stateCardHTML).join("")}</div>
    </section>

    <section class="section">
      <div class="section-head">
        <h2>Your plan to get compliant</h2>
        <span class="meta">${plan.items.length ? `${plan.items.length} course${plan.items.length === 1 ? "" : "s"} · ${fmtHours(plan.total_hours)} · $${plan.total_price}` : ""}</span>
      </div>
      ${planHTML(plan)}
    </section>

    <section class="section">
      <div class="section-head">
        <h2>Credits on file <span class="muted">(${profile.credits.length})</span></h2>
        <div class="dash-actions">
          <a class="link" href="/api/sample.csv" style="align-self:center;font-size:14px">Sample CSV</a>
          <button class="btn" id="upload-btn">Upload credits</button>
          <button class="btn btn-primary" id="add-btn">+ Add course</button>
          <input type="file" id="upload-input" accept=".csv,.json,text/csv,application/json" hidden>
        </div>
      </div>
      ${uploadErrors.length ? `<div class="upload-errors"><strong>Some rows couldn't be imported:</strong><ul>${uploadErrors.map(e => `<li>${esc(e)}</li>`).join("")}</ul></div>` : ""}
      ${creditsHTML(analysis)}
    </section>

    <details class="card how">
      <summary>How we calculate</summary>
      <ul>
        <li>Only courses completed inside each license's current renewal cycle (and not in the future) count.</li>
        <li>A course counts in every state unless it's marked as state-specific (for example, Florida Laws &amp; Rules).</li>
        <li>Required topics are checked separately from total hours. You can have enough hours and still be missing a topic.</li>
        <li>A course covering several required topics counts its hours toward each of them.</li>
        <li>"At risk" means gaps remain and the deadline is within 90 days.</li>
        <li>Rules shown are illustrative sample data, not legal advice. Always verify with your state board.</li>
      </ul>
    </details>`;

  $("#edit-licenses").onclick = () => renderSetup(profile);
  $("#add-btn").onclick = openAddDialog;
  $("#upload-btn").onclick = () => $("#upload-input").click();
  $("#upload-input").onchange = e => uploadFile(e.target.files[0]);
  app.querySelectorAll("[data-remove]").forEach(b => b.onclick = () => {
    profile.credits = profile.credits.filter(c => c.id !== b.dataset.remove);
    save(); refresh();
  });
  app.querySelectorAll("[data-enroll]").forEach(b => b.onclick = () => {
    const c = plan.items[+b.dataset.enroll].course;
    toast(`Demo: "${c.title}" would open in the Colibri checkout.`);
  });
  app.querySelectorAll("[data-complete]").forEach(b => b.onclick = () => {
    const c = plan.items[+b.dataset.complete].course;
    const all = meta.states_by_profession[profile.profession];
    const statesValid = all.every(s => c.states_approved.includes(s)) ? "any" : c.states_approved;
    profile.credits.push({ id: `done-${Date.now()}`, title: c.title, provider: c.brand_line, completed_on: todayISO(),
                           hours: c.hours, topics: c.topics, states_valid: statesValid });
    save(); refresh();
    toast(`Marked "${c.title}" as completed.`);
  });
}

// ---------- credits input ----------
async function uploadFile(file) {
  if (!file) return;
  const form = new FormData();
  form.append("file", file);
  try {
    const res = await fetch("/api/parse-credits", { method: "POST", body: form });
    const data = await res.json();
    const stamp = Date.now();
    data.credits.forEach((c, i) => (c.id = `upl-${stamp}-${i}`));
    profile.credits.push(...data.credits);
    uploadErrors = data.errors;
    save();
    toast(`Imported ${data.credits.length} credit${data.credits.length === 1 ? "" : "s"}${data.errors.length ? `, ${data.errors.length} row(s) skipped` : ""}.`);
    refresh();
  } catch {
    toast("Upload failed. Please try a CSV or JSON file.");
  }
}

function openAddDialog() {
  const dlg = $("#add-dialog");
  const form = $("#add-form");
  form.reset();
  $("#add-error").textContent = "";
  form.completed_on.value = todayISO();
  form.completed_on.max = todayISO();
  const topics = new Set(["general"]);
  meta.rules.filter(r => r.profession === profile.profession).forEach(r => r.mandatory_topics.forEach(t => topics.add(t.topic_id)));
  $("#add-topics").innerHTML = [...topics].map(t =>
    `<label><input type="checkbox" name="topic" value="${esc(t)}" ${t === "general" ? "checked" : ""}> ${esc(topicLabel(t))}</label>`).join("");
  $("#add-states").innerHTML = `<label><input type="radio" name="valid" value="any" checked> All states</label>` +
    profile.licenses.map(l => `<label><input type="radio" name="valid" value="${esc(l.state)}"> ${esc(stateName(l.state))} only</label>`).join("");
  dlg.showModal();
}

$("#add-form").addEventListener("submit", e => {
  const form = e.target;
  if (e.submitter?.value !== "save") return;
  const hours = parseFloat(form.hours.value);
  const topics = [...form.querySelectorAll("input[name=topic]:checked")].map(i => i.value);
  let err = "";
  if (!form.title.value.trim()) err = "Please enter a course title.";
  else if (!(hours > 0)) err = "Hours must be more than 0.";
  else if (!form.completed_on.value || form.completed_on.value > todayISO()) err = "Completion date can't be in the future.";
  else if (!topics.length) err = "Pick at least one topic.";
  if (err) { e.preventDefault(); $("#add-error").textContent = err; return; }
  const valid = form.querySelector("input[name=valid]:checked").value;
  profile.credits.push({ id: `man-${Date.now()}`, title: form.title.value.trim(), provider: form.provider.value.trim() || "Self-reported",
                         completed_on: form.completed_on.value, hours, topics, states_valid: valid === "any" ? "any" : [valid] });
  save(); refresh();
  toast("Credit added.");
});

// ---------- copilot ----------
const messagesEl = $("#copilot-messages");
let asking = false;

function resetCopilot() {
  messagesEl.innerHTML = "";
  addMessage("bot", "Hi! I can see your licenses, credits and plan. Ask me anything about where you stand.");
  renderChips();
}

function renderChips() {
  $("#copilot-chips").innerHTML = meta.suggested_questions.map(q => `<button type="button">${esc(q)}</button>`).join("");
  $("#copilot-chips").querySelectorAll("button").forEach(b => (b.onclick = () => ask(b.textContent)));
}

function addMessage(role, text) {
  const div = document.createElement("div");
  div.className = `msg ${role}`;
  div.textContent = text;
  messagesEl.appendChild(div);
  messagesEl.scrollTop = messagesEl.scrollHeight;
  return div;
}

// Light formatting for Copilot answers: bold, italics and bullet lists. Text is escaped first.
function renderAnswer(text) {
  const inline = s => esc(s)
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/(^|[^*])\*([^*\s][^*]*?)\*(?!\*)/g, "$1<em>$2</em>");
  const out = [];
  let list = null;
  for (const line of text.split("\n")) {
    const item = line.match(/^\s*[-•]\s+(.*)$/);
    if (item) { (list ??= []).push(`<li>${inline(item[1])}</li>`); continue; }
    if (list) { out.push(`<ul>${list.join("")}</ul>`); list = null; }
    if (line.trim()) out.push(`<p>${inline(line)}</p>`);
  }
  if (list) out.push(`<ul>${list.join("")}</ul>`);
  return out.join("");
}

function setMode(live) {
  $("#copilot-mode").innerHTML = live
    ? `<span class="live">Live · Claude</span>`
    : `<span class="demo">Demo mode: simulated answers</span>`;
}

async function ask(question) {
  question = question.trim();
  if (!question || asking || !profile) return;
  asking = true;
  addMessage("user", question);
  const bubble = addMessage("bot", "");
  bubble.classList.add("typing");
  try {
    const res = await api("/api/copilot", {
      method: "POST",
      body: JSON.stringify({ question, profession: profile.profession, licenses: profile.licenses, credits: profile.credits }),
    });
    setMode(res.headers.get("X-Copilot-Mode") === "live");
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      bubble.textContent += decoder.decode(value, { stream: true });
      messagesEl.scrollTop = messagesEl.scrollHeight;
    }
    // The server says so when Claude couldn't answer and a built-in answer was used.
    if (bubble.textContent.startsWith("(Claude isn't reachable") || bubble.textContent.includes("(Connection to the AI service was interrupted")) setMode(false);
    if (!bubble.textContent.trim()) bubble.textContent = "Sorry, I couldn't come up with an answer. Try rephrasing?";
    else bubble.innerHTML = renderAnswer(bubble.textContent);
  } catch (e) {
    bubble.textContent = `Sorry, something went wrong: ${e.message}`;
  } finally {
    bubble.classList.remove("typing");
    asking = false;
  }
}

function openCopilot() {
  $("#copilot").hidden = false;
  $("#copilot-fab").hidden = true;
  $("#copilot-q").focus();
}
function closeCopilot() {
  $("#copilot").hidden = true;
  $("#copilot-fab").hidden = !profile;
}

$("#copilot-fab").onclick = openCopilot;
$("#copilot-close").onclick = closeCopilot;
$("#copilot-form").onsubmit = e => {
  e.preventDefault();
  const input = $("#copilot-q");
  ask(input.value);
  input.value = "";
};
document.addEventListener("keydown", e => { if (e.key === "Escape" && !$("#copilot").hidden) closeCopilot(); });
$("#brand-home").onclick = e => { e.preventDefault(); if (profile) renderDashboard(); };

// ---------- boot ----------
(async function boot() {
  try {
    meta = await (await api("/api/meta")).json();
  } catch (e) {
    app.innerHTML = `<p class="loading">Couldn't load the app: ${esc(e.message)}</p>`;
    return;
  }
  setMode(meta.copilot_live);
  resetCopilot();
  const saved = loadSaved();
  if (saved) { profile = saved; refresh(); }
  else renderSetup();
})();
