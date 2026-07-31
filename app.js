/* ============================================================
   Justly — UI/UX prototype logic
   NOTE: This is a front-end flow mockup only. There is no
   backend, no real AI, and no data is stored or transmitted.
   The chatbot responses are scripted to demonstrate UX.
   ============================================================ */

const state = {
  fullName: "",
  email: "",
  phone: "",
  caseIsPI: null,
  accidentState: "",
  accidentDate: "",
  checklist: { story: false, where: false, injuries: false, report: false, insurance: false, docs: false },
};

const STEP_ORDER = ["intro", "eligibility", "retainer", "portal"];
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

/* ---------- Screen routing ---------- */
function goto(step) {
  $$(".screen").forEach(s => s.classList.remove("active"));
  $(`#screen-${step}`).classList.add("active");
  window.scrollTo({ top: 0, behavior: "instant" in window ? "instant" : "auto" });

  const rail = $("#progressRail");
  rail.hidden = step === "intro";
  const idx = STEP_ORDER.indexOf(step);
  $$("#progressRail .steps li").forEach(li => {
    const li_idx = STEP_ORDER.indexOf(li.dataset.step);
    li.classList.toggle("done", li_idx < idx);
    li.classList.toggle("current", li_idx === idx);
  });

  if (step === "portal") initPortal();
}
$$("[data-goto]").forEach(b => b.addEventListener("click", () => goto(b.dataset.goto)));

/* ============================================================
   SCREEN 1 — Signup
   ============================================================ */
$("#signupForm").addEventListener("submit", e => {
  e.preventDefault();
  const f = e.target;
  let ok = true;
  ["fullName", "email", "phone"].forEach(n => {
    const valid = f[n].value.trim().length > (n === "phone" ? 6 : 2);
    f[n].classList.toggle("invalid", !valid);
    if (!valid) ok = false;
  });
  if (!f.consentCreate.checked) { f.consentCreate.classList.add("invalid"); ok = false; }
  if (!ok) return;

  state.fullName = f.fullName.value.trim();
  state.email = f.email.value.trim();
  state.phone = f.phone.value.trim();
  goto("eligibility");
});

/* ============================================================
   SCREEN 2 — Eligibility (PI only)
   ============================================================ */
$("#caseGrid").addEventListener("click", e => {
  const tile = e.target.closest(".case-tile");
  if (!tile) return;
  $$(".case-tile").forEach(t => t.classList.remove("selected", "nonpi"));
  tile.classList.add("selected");

  const isPI = tile.dataset.pi === "true";
  state.caseIsPI = isPI;
  if (!isPI) tile.classList.add("nonpi");

  $("#nonPiNotice").hidden = isPI;
  $("#eligibilityActions").hidden = false;
  $("#eligibilityContinue").disabled = !isPI;
  $("#eligibilityContinue").style.opacity = isPI ? "1" : ".45";
  $("#eligibilityContinue").style.pointerEvents = isPI ? "auto" : "none";
});
$("#eligibilityContinue").addEventListener("click", () => {
  if (state.caseIsPI) goto("retainer");
});

/* ============================================================
   SCREEN 3 — Retainer
   ============================================================ */
// Populate states
const STATES = ["Alabama","Alaska","Arizona","Arkansas","California","Colorado","Connecticut","Delaware","Florida","Georgia","Hawaii","Idaho","Illinois","Indiana","Iowa","Kansas","Kentucky","Louisiana","Maine","Maryland","Massachusetts","Michigan","Minnesota","Mississippi","Missouri","Montana","Nebraska","Nevada","New Hampshire","New Jersey","New Mexico","New York","North Carolina","North Dakota","Ohio","Oklahoma","Oregon","Pennsylvania","Rhode Island","South Carolina","South Dakota","Tennessee","Texas","Utah","Vermont","Virginia","Washington","West Virginia","Wisconsin","Wyoming"];
const stateSel = $("#accidentState");
STATES.forEach(s => { const o = document.createElement("option"); o.value = s; o.textContent = s; stateSel.appendChild(o); });

// Signature date
$("#sigDate").textContent = "Date: " + new Date().toLocaleDateString(undefined, { year: "numeric", month: "long", day: "numeric" });

const dateInput = $("#accidentDate");
dateInput.max = new Date().toISOString().split("T")[0];

function checkDateWarning() {
  const warn = $("#dateWarn");
  if (!dateInput.value) { warn.hidden = true; return true; }
  const d = new Date(dateInput.value);
  const twoYrsAgo = new Date(); twoYrsAgo.setFullYear(twoYrsAgo.getFullYear() - 2);
  if (d < twoYrsAgo) {
    warn.hidden = false;
    warn.innerHTML = "<strong>Heads up — this date is more than 2 years ago.</strong> Your retainer includes a representation that the accident was within the last two years. Statute-of-limitations rules vary by state, and your case may be time-barred. Please double-check the date; a lawyer on our team should review this before you proceed.";
    return false;
  }
  warn.hidden = true;
  return true;
}
dateInput.addEventListener("change", () => { checkDateWarning(); refreshSignState(); });

// Enable signing only when everything is complete
const ackIds = ["ackPI", "ackFee", "ackSOL", "ackContact"];
function refreshSignState() {
  const allAcks = ackIds.every(id => $("#" + id).checked);
  const hasState = !!stateSel.value;
  const hasDate = !!dateInput.value;
  const dateOk = checkDateWarning();
  const signed = $("#signature").value.trim().length > 2;
  const ready = allAcks && hasState && hasDate && signed;
  $("#signBtn").disabled = !ready;

  const hint = $("#signHint");
  if (ready) hint.textContent = "You're all set — click to sign.";
  else if (!hasState || !hasDate) hint.textContent = "Add the state and date of your accident above.";
  else if (!allAcks) hint.textContent = "Please check each acknowledgment box.";
  else if (!signed) hint.textContent = "Type your full legal name to sign.";
  hint.style.color = (hasDate && !dateOk) ? "var(--amber)" : "";
}
[...ackIds.map(id => $("#" + id)), stateSel, $("#signature")].forEach(el =>
  el.addEventListener("input", refreshSignState)
);
stateSel.addEventListener("change", refreshSignState);

$("#signBtn").addEventListener("click", () => {
  state.accidentState = stateSel.value;
  state.accidentDate = dateInput.value;
  goto("portal");
});

/* ============================================================
   SCREEN 4 — Chatbot portal
   ============================================================ */
let portalInitialized = false;
const chatLog = () => $("#chatLog");

function initPortal() {
  // Fill case summary
  $("#sumName").textContent = state.fullName || "—";
  $("#sumState").textContent = state.accidentState || "—";
  $("#sumDate").textContent = state.accidentDate
    ? new Date(state.accidentDate + "T00:00").toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" })
    : "—";
  if (portalInitialized) return;
  portalInitialized = true;

  const first = (state.fullName || "there").split(" ")[0];
  botSay(
    `<p>Hi ${escapeHtml(first)} — welcome, and thank you for trusting Justly. Everything you tell me here is <strong>privileged and confidential</strong>.</p>
     <p>I'll walk you through a few things we need to build your case, but you can <strong>ask me anything about your personal-injury matter</strong> at any point. Let's start simple:</p>
     <p><strong>In your own words, what happened?</strong></p>`
  );
  renderSuggestions();
}

/* ----- Guided intake script ----- */
// Each guide step: key on the checklist, the prompt chip, and the bot's follow-up.
const GUIDE = [
  { key: "story",     chip: "Describe what happened",         follow: `<p>Thank you — I'm sorry you went through that. <strong>Where did the accident happen (city/state), and on what date?</strong> This helps us confirm the right deadlines for your claim.</p>` },
  { key: "where",     chip: "When & where it happened",       follow: `<p>Got it. <strong>Were you injured?</strong> Tell me about any injuries and whether you've seen a doctor, gone to the ER, or had any treatment.</p>` },
  { key: "injuries",  chip: "My injuries & treatment",        follow: `<p>That's really important for your case. <strong>Was there a police or incident report?</strong> If you have a report number or a copy, that's great — you can upload it with the 📎 button.</p>` },
  { key: "report",    chip: "The police / incident report",   follow: `<p>Perfect. <strong>Do you have insurance information</strong> — yours, and the other party's if you have it? You can type it here or upload the cards/letters.</p>` },
  { key: "insurance", chip: "Insurance information",          follow: `<p>Great, we're almost through the essentials. The last big one: <strong>please upload any documents you have</strong> — photos, medical bills, the police report, insurance letters. Tap 📎 to add them.</p>` },
];

let guideIndex = 0;

function renderSuggestions() {
  const box = $("#suggestions");
  box.innerHTML = "";
  // Next guided prompt (if any)
  if (guideIndex < GUIDE.length) {
    const g = GUIDE[guideIndex];
    box.appendChild(chip(g.chip, () => sendUser(g.chip), true));
  }
  // A couple of "ask anything" examples to show it's not a cage
  const asks = [
    "How long will my case take?",
    "What is my case worth?",
    "Do I have to go to court?",
  ];
  asks.forEach(a => box.appendChild(chip(a, () => sendUser(a))));
}

function chip(text, onClick, guide = false) {
  const b = document.createElement("button");
  b.className = "chip" + (guide ? " guide" : "");
  b.textContent = text;
  b.addEventListener("click", onClick);
  return b;
}

/* ----- Message rendering ----- */
function botSay(html, cls = "bot") {
  const div = document.createElement("div");
  div.className = "msg " + cls;
  div.innerHTML = html;
  chatLog().appendChild(div);
  scrollChat();
  return div;
}
function userSay(html) {
  const div = document.createElement("div");
  div.className = "msg user";
  div.innerHTML = html;
  chatLog().appendChild(div);
  scrollChat();
}
function systemSay(text) { botSay(text, "system"); }
function scrollChat() { const l = chatLog(); l.scrollTop = l.scrollHeight; }
function escapeHtml(s) { return s.replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }

function showTyping() {
  const t = document.createElement("div");
  t.className = "typing"; t.id = "typing";
  t.innerHTML = "<span></span><span></span><span></span>";
  chatLog().appendChild(t); scrollChat();
}
function hideTyping() { $("#typing")?.remove(); }

function botRespond(html, cls = "bot", delay = 850) {
  showTyping();
  setTimeout(() => { hideTyping(); botSay(html, cls); }, delay);
}

/* ----- Escalation logic -----
   Questions that need real attorney nuance trigger a handoff-style
   response instead of the bot pretending to give advice. */
const ESCALATION_TRIGGERS = [
  /worth|how much|value|payout|settle|settlement|offer/i,
  /should i (sue|sign|accept|take)/i,
  /liable|liability|at fault|fault|who.?s to blame/i,
  /court|sue|lawsuit|deadline|statute|too late|time.?barred/i,
  /guarantee|will i win|my chances|odds/i,
  /fire|drop|switch lawyer|malpractice/i,
];
function needsLawyer(text) { return ESCALATION_TRIGGERS.some(r => r.test(text)); }

function escalationMessage() {
  return `
    <div class="esc-head">🧑‍⚖️ This one's for a lawyer</div>
    <p>That's a great question — and it's exactly the kind that depends on the specific facts of your case, your state's law, and details I shouldn't guess at. I don't want to give you a number or an answer that turns out to be wrong.</p>
    <p>I've flagged this for the <strong>licensed attorney on your team</strong>, who can give you real advice on it. Want me to connect you now?</p>
    <div class="esc-actions">
      <button class="btn btn-human btn-sm" onclick="openHumanModal()">Connect me with my lawyer</button>
    </div>
    <p class="fineprint" style="margin-top:10px">In the meantime, we can keep gathering the facts that will help your attorney answer this well.</p>`;
}

/* ----- Handle a user turn ----- */
function sendUser(text) {
  text = text.trim();
  if (!text) return;
  userSay(escapeHtml(text));
  $("#chatInput").value = "";
  autoResize($("#chatInput"));

  if (needsLawyer(text)) {
    botRespond(escalationMessage(), "escalation", 900);
    renderSuggestions();
    return;
  }

  // Otherwise: advance the guided intake if we're mid-flow.
  advanceGuide();
}

function advanceGuide() {
  if (guideIndex < GUIDE.length) {
    const g = GUIDE[guideIndex];
    completeChecklist(g.key);
    botRespond(g.follow, "bot", 900);
    guideIndex++;
    setTimeout(renderSuggestions, 950);
  } else {
    // Past scripted intake — general acknowledgement + always allow more.
    botRespond(
      `<p>Thanks — I've added that to your file. Is there anything else about the accident you'd like to add, or any question I can help with? You can also upload more documents anytime with 📎.</p>`,
      "bot", 800
    );
    renderSuggestions();
  }
}

function completeChecklist(key) {
  state.checklist[key] = true;
  const li = $(`#checklist li[data-key="${key}"]`);
  if (li) li.classList.add("done");
}

/* ----- Composer ----- */
const input = $("#chatInput");
function autoResize(el) { el.style.height = "auto"; el.style.height = Math.min(el.scrollHeight, 130) + "px"; }
input.addEventListener("input", () => autoResize(input));
input.addEventListener("keydown", e => {
  if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendUser(input.value); }
});
$("#sendBtn").addEventListener("click", () => sendUser(input.value));

/* ----- File upload (mock) ----- */
$("#attachBtn").addEventListener("click", () => $("#fileInput").click());
$("#fileInput").addEventListener("change", e => {
  const files = [...e.target.files];
  if (!files.length) return;
  const chips = files.map(f => `<div class="file-chip">📄 ${escapeHtml(f.name)}</div>`).join("");
  userSay(`<p>Uploaded:</p>${chips}`);
  e.target.value = "";
  completeChecklist("docs");
  botRespond(
    `<p>Got them — <strong>${files.length} document${files.length > 1 ? "s" : ""} received and secured</strong>. Your legal team can now review these. I'll note what each appears to be, and flag anything we're still missing.</p>
     <p>Is there anything else you'd like to add or ask?</p>`,
    "bot", 1000
  );
  renderSuggestions();
});

/* ============================================================
   Human handoff modal
   ============================================================ */
function openHumanModal() {
  $("#humanModal").hidden = false;
  $("#callbackForm").hidden = true;
  $("#humanConfirm").hidden = true;
  $("#humanOptions").hidden = false;
}
window.openHumanModal = openHumanModal; // used by inline escalation button
$("#talkHumanBtn").addEventListener("click", openHumanModal);
$("#talkHumanBtnTop").addEventListener("click", openHumanModal);
$("#humanModalClose").addEventListener("click", () => $("#humanModal").hidden = true);
$("#humanModal").addEventListener("click", e => { if (e.target.id === "humanModal") $("#humanModal").hidden = true; });

$("#humanOptions").addEventListener("click", e => {
  const opt = e.target.closest(".human-opt");
  if (!opt) return;
  if (opt.dataset.mode === "callback") {
    $("#humanOptions").hidden = true;
    $("#cbPhone").value = state.phone || "";
    $("#callbackForm").hidden = false;
  } else {
    // live chat handoff
    $("#humanModal").hidden = true;
    systemSay("You're being connected to a member of your legal team…");
    botRespond(
      `<p>👋 Hi ${escapeHtml((state.fullName || "there").split(" ")[0])}, this is <strong>Maya from your Justly legal team</strong> (licensed attorney). I've read your file so far — thanks for the detail. I can take it from here. What's your biggest concern right now?</p>`,
      "bot", 1400
    );
  }
});

$("#callbackForm").addEventListener("submit", e => {
  e.preventDefault();
  const when = $("#cbWhen").value.toLowerCase();
  $("#humanOptions").hidden = true;
  $("#callbackForm").hidden = true;
  const confirm = $("#humanConfirm");
  confirm.hidden = false;
  confirm.innerHTML = `
    <div class="big-check">✅</div>
    <h3>Callback requested</h3>
    <p class="muted">A member of your legal team will call <strong>${escapeHtml($("#cbPhone").value || state.phone)}</strong> ${escapeHtml(when)}. We've added a note to your case file.</p>
    <button class="btn btn-primary btn-block" onclick="document.getElementById('humanModal').hidden=true">Done</button>`;
  systemSay(`📞 Callback requested — your legal team will reach out ${when}.`);
});

/* ============================================================
   DEV-SKIP · TEMPORARY screen navigator — REMOVE BEFORE LAUNCH
   Lets you jump between screens without filling out each step.
   To remove: delete this block, the #devSkip markup in
   index.html, and the .dev-skip CSS.
   ============================================================ */
(function () {
  const NAMES = { intro: "Welcome", eligibility: "Case type", retainer: "Retainer", portal: "Portal" };
  const label = $("#devScreenName");
  const current = () => {
    const s = document.querySelector(".screen.active");
    return s ? s.id.replace("screen-", "") : "intro";
  };
  const sync = () => { if (label) label.textContent = NAMES[current()] || "—"; };
  const jump = dir => {
    const i = STEP_ORDER.indexOf(current());
    // wrap around so Skip always advances (Portal -> Welcome, Welcome <- Portal)
    const n = (i + dir + STEP_ORDER.length) % STEP_ORDER.length;
    goto(STEP_ORDER[n]);
    sync();
  };
  $("#devNext")?.addEventListener("click", () => jump(1));
  $("#devPrev")?.addEventListener("click", () => jump(-1));
  sync();
})();
