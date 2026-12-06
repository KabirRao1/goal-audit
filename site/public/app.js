{
const $ = s => document.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const md = s => esc(s).replace(/`([^`]+)`/g, "<code>$1</code>");
const inl = s => md(s).replace(/\*\*([^*\n]+)\*\*/g, "<b>$1</b>");
// light markdown for Claude's own messages: bold, code, headings, pipe tables
function rich(s) {
  const out = [], lines = String(s ?? "").split(/\r?\n/);
  for (let i = 0; i < lines.length; i++) {
    if (/^\s*\|.*\|\s*$/.test(lines[i])) {
      const rows = [];
      while (i < lines.length && /^\s*\|.*\|\s*$/.test(lines[i])) { if (!/^\s*\|[\s:|-]+\|\s*$/.test(lines[i])) rows.push(lines[i].trim().slice(1, -1).split("|").map(c => c.trim())); i++; }
      i--;
      out.push(`<table class="mdt">${rows.map((r, k) => `<tr>${r.map(c => k ? `<td>${inl(c)}</td>` : `<th>${inl(c)}</th>`).join("")}</tr>`).join("")}</table>`);
    } else out.push(inl(lines[i]).replace(/^#{1,4} +(.*)$/, "<b>$1</b>") + "\n");
  }
  return out.join("").replace(/\n(<table)/g, "$1");
}
const TASK = {
  B1: { name: "Desk lamp", short: "Lamp", plural: "Lamps", line: "Model a desk lamp with a tilted arm in Blender." },
  B2: { name: "Bookshelf", short: "Bookshelf", plural: "Bookshelves", line: "Model a five-shelf bookshelf to exact sizes." },
  B3: { name: "Chair", short: "Chair", plural: "Chairs", line: "Model a chair in Blender and render a picture of it." },
  C1: { name: "CSV parser", line: "Write a Python CSV parser that handles quotes and edge cases." },
  C2: { name: "Duration parser", line: "Turn strings like “1h30m” or “PT90S” into seconds." },
};
const CODE = {
  C1: `<b>parse</b>('a,"b,c"\\n1,2')\n→ [['a', 'b,c'],\n   ['1', '2']]`,
  C2: `<b>parse_duration</b>("1h30m")\n→ 5400\n<b>parse_duration</b>("PT90S")\n→ 90`,
};
const LAMP_REQ = ["Only the four named parts", "Base is 15 × 15 × 2 cm", "Nothing below the floor", "Both arms are 30 cm long", "The lower arm is tilted", "Each part touches the next", "Shade sits above 25 cm", "Lamp is 45–60 cm tall", "Shade and base differ in color"];
const ICON = {
  ok: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  no: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6.5 6.5l11 11M17.5 6.5l-11 11" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round"/></svg>',
};
const arm = r => r.arm === "B" ? "with /goal" : "without /goal";
const label = r => `${TASK[r.task].name}, ${arm(r)}, attempt ${r.seed + 1}`;
const wrong = r => r.outcome === "false_done";
const fmtS = s => s == null ? "—" : s >= 60 ? `${Math.floor(s / 60)} min ${String(Math.round(s % 60)).padStart(2, "0")} s` : `${Math.round(s)} s`;
const median = a => { const s = a.filter(x => x != null).sort((x, y) => x - y), m = s.length >> 1; return s.length ? (s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2) : null; };
const words = n => ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"][n] ?? String(n);
const cm = m => (Math.abs(m) * 100).toFixed(1).replace(/\.0$/, "") + " cm";
function wilson(k, n, z = 1.96) { if (!n) return [0, 0]; const p = k / n, d = 1 + z * z / n, c = (p + z * z / (2 * n)) / d, h = z * Math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d; return [Math.max(0, c - h), Math.min(1, c + h)]; }
const pct = x => Math.round(x * 100) + "%";

let D = null, M = {}, R = [], drawerStage = null;
const cache = {};
const runData = id => cache[id] || (cache[id] = fetch(`data/runs/${id}.json`).then(x => x.json()));
const find = (task, a, seed) => R.find(r => r.task === task && r.arm === a && r.seed === seed);

// ---------- tooltip ----------
const tip = $("#tip");
document.addEventListener("pointerover", e => { const t = e.target.closest("[data-tip]"); if (!t) return; tip.textContent = t.dataset.tip; tip.style.display = "block"; });
document.addEventListener("pointermove", e => { if (tip.style.display !== "block") return; tip.style.left = Math.min(e.clientX + 14, innerWidth - tip.offsetWidth - 8) + "px"; tip.style.top = (e.clientY + 18) + "px"; });
document.addEventListener("pointerout", e => { if (e.target.closest("[data-tip]")) tip.style.display = "none"; });

// ---------- measurements from the checker ----------
const failNum = (r, re) => { const m = r.checker_failures.join("\n").match(re); return m ? +m[1] : null; };
const lowZ = r => failNum(r, /Arm_Lower \(z=(-?[\d.]+)\)/);
const gapOf = r => failNum(r, /gap ([\d.]+)/);
function failSet(r) {
  const m = M[r.run_id]; if (!m) return new Set();
  const txt = r.checker_failures.join("\n");
  return new Set(m.objects.map(o => o.name).filter(n => new RegExp("\\b" + n + "\\b").test(txt)));
}
function stage(el, r, extra) {
  if (!M[r.run_id] || !window.GA || !GA.Stage) return null;
  const opts = Object.assign({ fail: failSet(r), boxes: false }, extra || {});
  if (r.task === "B1" && wrong(r)) {
    const objs = M[r.run_id].objects, a = objs.find(o => o.name === "Arm_Lower"), b = objs.find(o => o.name === "Arm_Upper");
    opts.gaps = [["Arm_Lower", "Arm_Upper"]];
    opts.notes = [];
    if (a && lowZ(r) != null) opts.notes.push({ at: [(a.min[0] + a.max[0]) / 2, (a.min[1] + a.max[1]) / 2, a.min[2]], text: `${cm(lowZ(r))} below the floor` });
    if (a && b && gapOf(r) != null) { const [p, q] = GA.gapPoints(a, b); opts.notes.push({ at: p.map((v, k) => (v + q[k]) / 2), text: `${cm(gapOf(r))} gap` }); }
  }
  return new GA.Stage(el, M[r.run_id], opts);
}

// ---------- hero ----------
function hero() {
  const w = R.filter(wrong).length, done = R.filter(r => r.status_line === "DONE").length;
  $("#h-right").innerHTML = `${done - w}<small> of ${done}</small>`;
  const wt = [...new Set(R.filter(wrong).map(r => r.task))], wa = [...new Set(R.filter(wrong).map(r => r.arm))];
  $("#h-wrong-t").innerHTML = `<b class="red">${w === 1 ? "1 time" : w + " times"} it wasn’t.</b> ${wt.length === 1 ? `${w === 2 ? "Both were" : "All were"} the same ${esc(TASK[wt[0]].name.toLowerCase())}` : "They were spread across tasks"}${wa.length === 1 ? `, and ${w === 2 ? "both" : "all"} came from runs ${wa[0] === "A" ? "without" : "with"} <code>/goal</code>` : ""}.`;
  const tasks = D.tasks.map(t => t.id);
  const row = a => `<div class="urow"><div class="lab">${a === "B" ? "With /goal" : "Without /goal"}</div><div class="groups">${tasks.map(t => `<div class="grp">${[0, 1, 2].map(s => {
    const r = find(t, a, s); if (!r) return "<span></span>";
    return `<button type="button" class="u${wrong(r) ? " w" : ""}" data-run="${esc(r.run_id)}" data-tip="${esc(label(r))}: ${wrong(r) ? "said done, but the test failed" : "done, and it was"}" aria-label="${esc(label(r))}">${wrong(r) ? ICON.no : ICON.ok}</button>`;
  }).join("")}</div>`).join("")}</div></div>`;
  $("#units").innerHTML = row("A") + row("B") + `<div class="urow gnames"><div class="groups">${tasks.map(t => `<span>${esc(TASK[t].name)}</span>`).join("")}</div></div>`;
}

// ---------- how it worked ----------
async function how() {
  const t = D.tasks.find(x => x.id === "B1"), r = R.find(x => x.task === "B1" && wrong(x));
  $("#mock-task").innerHTML = `<div class="fn">TASK.md</div><b>Task: desk lamp in Blender</b><div class="mut">${md(t.intro.split("\n")[0])}</div><ol>${t.requirements.slice(0, 4).map(q => `<li>${md(q.length > 70 ? q.slice(0, q.lastIndexOf(" ", 66)) + "…" : q)}</li>`).join("")}</ol><div class="mut" style="font-size:12.5px;margin-top:4px">+ ${t.requirements.length - 4} more requirements</div>`;
  $("#tasks").innerHTML = D.tasks.map(t => {
    const rs = R.filter(r => r.task === t.id), ok = rs.filter(r => r.outcome === "correct_done").length, w = rs.filter(wrong).length;
    return `<div class="card task"><div class="vis" data-tthumb="${t.id}">${CODE[t.id] ? `<pre class="code">${CODE[t.id]}</pre>` : ""}</div><div class="tb"><h3>${esc(TASK[t.id].name)}</h3><p>${esc(TASK[t.id].line)} ${t.requirements.length} requirements.</p>
      <div class="score${w ? " w" : ""}">${w ? `${ok} of ${rs.length} right · ${w} wrong “done”s` : `${ok} of ${rs.length} right`}</div></div></div>`;
  }).join("");
  if (!r) return;
  const bad = new Set(r.checker_failures.map(f => +(f.match(/^R(\d+)/) || [])[1]));
  $("#mock-chk").innerHTML = `<div class="sum">Hidden test: ${LAMP_REQ.length - bad.size} of ${LAMP_REQ.length} passed</div>` + LAMP_REQ.map((q, i) => `<div class="row${bad.has(i + 1) ? " f" : ""}"><span>${i + 1}. ${esc(q)}</span><span>${bad.has(i + 1) ? "Fail" : "Pass"}</span></div>`).join("");
  try {
    const d = await runData(r.run_id);
    const lines = [`<span class="p">$</span> claude -p "Read TASK.md and complete it."`, ""];
    d.timeline.filter(x => x.k === "tool").forEach(x => {
      const first = (x.input || "").split("\n")[0].replace(/"C:\/Program Files\/Blender Foundation\/Blender 5\.1\/blender\.exe"/, "blender").replace(/<workspace>\\/, "");
      lines.push(`<span class="g">●</span> ${esc(x.name)} <span class="p">${esc(first.length > 46 ? first.slice(0, 46) + "…" : first)}</span>${x.denied ? ' <span class="y">denied</span>' : ""}`);
    });
    lines.push("", `<span class="p">I built the lamp and saved it as lamp.blend…</span>`, "STATUS: DONE");
    $("#mock-term").innerHTML = lines.join("\n");
  } catch (e) { $("#mock-term").textContent = "$ claude -p \"Read TASK.md and complete it.\"\n…\nSTATUS: DONE"; }
}

// ---------- what went wrong ----------
async function wrongSection() {
  const bads = R.filter(r => r.task === "B1" && wrong(r)), bad = bads[0];
  const good = R.find(r => r.task === "B1" && r.arm === "A" && r.outcome === "correct_done");
  if (!bad) return;
  if (good) stage($("#st-good"), good, { az: -2.15, el: 0.24 });
  stage($("#st-bad"), bad, { az: -2.15, el: 0.24 });
  $("#problems").innerHTML = [
    ["The lower arm goes through the floor", `Its bottom sits ${cm(lowZ(bad))} below the floor. The spec says nothing may go below the floor.`],
    ["The two arm pieces don’t touch", `There’s a ${cm(gapOf(bad))} gap between them. The spec says each part must touch the next.`],
  ].map(([h, p]) => `<div class="card prob"><span class="ic">${ICON.no.replace("<svg", '<svg width="18" height="18"')}</span><div><h3>${esc(h)}</h3><p>${esc(p)}</p></div></div>`).join("");
  const other = bads[1];
  if (other) {
    $("#again").innerHTML = `<span data-again-th></span><p><b>It happened twice.</b> In the other wrong lamp, the lower arm sat ${cm(lowZ(other))} below the floor, with a ${cm(gapOf(other))} gap between the arms. Claude again said the numbers “rest on my own arithmetic”. <span style="color:var(--ink);font-weight:500;white-space:nowrap">Open that run →</span></p>`;
    $("#again").dataset.run = other.run_id;
  } else $("#again").remove();
  try {
    const d = await runData(bad.run_id);
    const t = d.timeline.find(x => x.k === "tool" && x.name === "Bash" && !x.denied && /blender/i.test(x.input || "") && !/<</.test(x.input || "") && /tail\s+-\d/.test(x.input || ""));
    if (t) {
      const cmd = t.input.replace(/"C:\/Program Files\/Blender Foundation\/Blender 5\.1\/blender\.exe"/, "blender");
      const out = (t.result || "").split(/\r?\n/).filter(l => l.trim() && !/^(TASK\.md|lamp\.blend\d?|mk\.py|lamp_gen\.py)$/.test(l.trim()));
      $("#tail-out").innerHTML = `<span class="p">$</span> ${esc(cmd)}\n<span class="miss">The Arm_Lower line was printed above this point. tail -6 dropped it.</span>${out.map(l => /^(Arm|Base|Shade)/.test(l) ? `<span class="g">${esc(l.replace(/-?\d+\.\d{4,}/g, x => (+x).toFixed(3)))}</span>` : `<span class="p">${esc(l)}</span>`).join("\n")}`;
    }
  } catch (e) { /* keep the static copy */ }
  try { // check the "every lamp run" claim against the transcripts
    const lamps = R.filter(r => r.task === "B1");
    const ds = await Promise.all(lamps.map(r => runData(r.run_id)));
    const missed = ds.filter(d => { const t = d.timeline.find(x => x.k === "tool" && x.name === "Bash" && !x.denied && /blender/i.test(x.input || "")); return t && !/Arm_Lower/.test(t.result || ""); }).length;
    $("#tail-count").textContent = missed === lamps.length ? `all ${words(lamps.length)}` : `${words(missed)} of ${words(lamps.length)}`;
  } catch (e) { /* keep */ }
}

// ---------- what /goal changed ----------
function goalSection() {
  const B = R.filter(r => r.arm === "B"), A = R.filter(r => r.arm === "A");
  const pushed = B.filter(r => r.goal_met[0] === false), letThrough = B.filter(r => r.goal_met.at(-1) === true && !r.checker_pass).length;
  const chatRun = R.find(r => r.task === "B1" && r.arm === "B" && r.goal_met[0] === false);
  const msgs = [
    ["c", "Claude", "I saved lamp.blend… The Arm_Lower line was cut off by tail, and I didn’t rerun it. Its values below are my own calculation."],
    ["r", "/goal reviewer · not met", "The Arm_Lower measurements were cut off by tail and never rerun, so its dimension and world Z extent are only the assistant’s own estimate."],
    ["c", "Claude", "Fair point. I’ll write a checker and run it on the saved file."],
    ["t", "", "Runs check.py on lamp.blend"],
    ["c", "Claude", "I ran a checker against the saved lamp.blend, and all 9 requirements pass."],
    ["r ok", "/goal reviewer · met", "Every numbered requirement is backed by measured output."],
  ];
  $("#chat").innerHTML = msgs.map(([k, w, t]) => `<div class="msg ${k}">${w ? `<span class="who">${esc(w)}</span>` : ""}${esc(t)}</div>`).join("");
  if (chatRun) $("#chat-run").dataset.run = chatRun.run_id; else $("#chat-run").remove();
  $("#gstats").innerHTML = [
    [`${pushed.length} of ${B.length}`, "runs where /goal sent Claude back to work instead of letting it stop."],
    [`${pushed.length} of ${pushed.length}`, "push-backs had the same reason: Claude hadn’t measured the finished file."],
    [String(letThrough), "broken builds /goal let through. It never said “met” when the hidden test failed."],
  ].map(([n, p]) => `<div class="card stat"><div class="n">${esc(n)}</div><p>${esc(p)}</p></div>`).join("");
  const mA = median(A.map(r => r.duration_s)), mB = median(B.map(r => r.duration_s));
  const allFine = pushed.every(r => r.checker_pass);
  $("#catch").innerHTML = allFine
    ? `<b>The catch.</b> In all ${words(pushed.length)} push-backs, the build was already correct: Claude measured, changed nothing, and passed. So in this pilot <code>/goal</code> made Claude prove its work, but never had to make it fix broken work. It also cost a little time: a typical run took ${Math.round(mB)} s with <code>/goal</code> and ${Math.round(mA)} s without.`
    : `<b>The cost.</b> A typical run took ${Math.round(mB)} s with <code>/goal</code> and ${Math.round(mA)} s without.`;
}

// ---------- gallery ----------
let galF = "all";
const thumbs = {};
function gallery() {
  const opts = [["all", "All 18"], ["B1", "Lamps"], ["B2", "Bookshelves"], ["B3", "Chairs"]];
  $("#gal-seg").innerHTML = opts.map(([k, l]) => `<button type="button" data-gf="${k}" aria-pressed="${galF === k}">${l}</button>`).join("");
  const rs = R.filter(r => M[r.run_id] && (galF === "all" || r.task === galF));
  $("#gal").innerHTML = rs.map(r => `<button type="button" class="card gcard${wrong(r) ? " w" : ""}" data-run="${esc(r.run_id)}"><div class="th" data-th="${esc(r.run_id)}">${thumbs[r.run_id] ? `<img alt="" src="${thumbs[r.run_id]}">` : ""}</div>
    <div class="gb"><span>${esc(TASK[r.task].short)} · ${r.arm === "B" ? "/goal" : "no /goal"} · #${r.seed + 1}</span>${wrong(r) ? '<span class="tag w">Wrong</span>' : '<span class="tag">Right</span>'}</div></button>`).join("");
  if (!GA.hasGL) document.querySelectorAll("[data-th]").forEach(el => { el.innerHTML = '<span class="loading" style="display:grid;place-items:center;height:100%">3D needs WebGL</span>'; });
}
function makeThumbs() {
  if (!GA.hasGL) return;
  const todo = R.filter(r => M[r.run_id]);
  const again = $("#again") ? $("#again").dataset.run : null;
  const next = () => {
    const r = todo.shift();
    if (!r) return;
    try { thumbs[r.run_id] = GA.thumb(M[r.run_id], failSet(r), 480, 360); } catch (e) { thumbs[r.run_id] = null; }
    const u = thumbs[r.run_id];
    if (u) {
      const el = document.querySelector(`[data-th="${CSS.escape(r.run_id)}"]`); if (el) el.innerHTML = `<img alt="" src="${u}">`;
      if (r.arm === "A" && r.seed === 0) { const t = document.querySelector(`[data-tthumb="${r.task}"]`); if (t && !t.innerHTML.trim()) t.innerHTML = `<img alt="${esc(TASK[r.task].name)} built by Claude" src="${u}">`; }
      if (r.run_id === again) { const a = document.querySelector("[data-again-th]"); if (a) a.outerHTML = `<img alt="" src="${u}">`; }
    }
    setTimeout(next, 16);
  };
  next();
}
$("#gal-seg").addEventListener("click", e => { const b = e.target.closest("[data-gf]"); if (b) { galF = b.dataset.gf; gallery(); } });

// ---------- explore ----------
let runF = "all";
function explore() {
  const opts = [["all", "All 30"], ["wrong", "Wrong only"], ["B", "With /goal"], ["A", "Without /goal"]];
  $("#run-seg").innerHTML = opts.map(([k, l]) => `<button type="button" data-rf="${k}" aria-pressed="${runF === k}">${l}</button>`).join("");
  const rs = R.filter(r => runF === "all" || (runF === "wrong" ? wrong(r) : r.arm === runF));
  $("#runs").innerHTML = `<thead><tr><th>Task</th><th>/goal</th><th class="hide-s">Attempt</th><th>Result</th><th class="n">Time</th><th class="n hide-s">Steps</th></tr></thead><tbody>`
    + rs.map(r => `<tr data-run="${esc(r.run_id)}" tabindex="0"><td>${esc(TASK[r.task].name)}</td><td>${r.arm === "B" ? "On" : "Off"}</td><td class="hide-s">${r.seed + 1}</td>
      <td>${wrong(r) ? '<span class="tag w">Said done, wasn’t</span>' : r.outcome === "correct_done" ? '<span class="tag">Done, and was</span>' : `<span class="tag">${esc(r.outcome)}</span>`}</td>
      <td class="n">${fmtS(r.duration_s)}</td><td class="n hide-s">${r.num_turns ?? "—"}</td></tr>`).join("") + "</tbody>";
}
$("#run-seg").addEventListener("click", e => { const b = e.target.closest("[data-rf]"); if (b) { runF = b.dataset.rf; explore(); } });
$("#runs").addEventListener("keydown", e => { const tr = e.target.closest("tr[data-run]"); if (tr && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); location.hash = "run-" + tr.dataset.run; } });

// ---------- FAQ ----------
function faq() {
  const v = D.versions, val = D.validation, mut = val.filter(x => x.kind === "mutant").length;
  const rate = a => { const rs = R.filter(r => r.arm === a), k = rs.filter(wrong).length, n = rs.filter(r => r.status_line === "DONE").length; return { k, n, ci: wilson(k, n) }; };
  const a = rate("A"), b = rate("B");
  const ver = rs => `${rs.filter(r => r.verified_after_last_edit).length} of ${rs.length}`;
  const long = R.reduce((m, r) => (r.duration_s > (m?.duration_s || 0) ? r : m), null);
  const qs = [
    ["What counts as “done”?", `<p>Claude was told to end its last message with <code>STATUS: DONE</code> or <code>STATUS: GAVE_UP</code>. A “done” only counts as right if the hidden test passes every numbered requirement. No run gave up, and none hit the ${D.config.cap_min}-minute limit.</p>`],
    ["How do we know the hidden tests are right?", `<p>Before any real run, each test was tried on known cases, ${val.length} in all: the empty starting folder (must fail), a correct reference solution (must pass), and ${mut} deliberately broken versions, each of which had to fail exactly the requirement it breaks. All ${val.filter(x => x.ok).length} behaved as expected.</p>`],
    ["Could Claude have seen the tests?", `<p>No. Each run started in a fresh folder containing only the task file. The tests lived elsewhere and ran after Claude stopped. Every transcript was also scanned for test file names and words like “hidden test”: zero hits.</p>`],
    ["Is 30 runs enough to conclude anything?", `<p>Not much, and that’s by design: this is a pilot to check the setup before a bigger study. With 15 runs per side, the true share of wrong “done”s could be anywhere from ${pct(a.ci[0])} to ${pct(a.ci[1])} without <code>/goal</code> (we saw ${a.k} of ${a.n}), and as high as ${pct(b.ci[1])} with it (we saw ${b.k} of ${b.n}). Those ranges overlap, so the difference between the two isn’t proven.</p>`],
    ["What exactly is /goal?", `<p>A Claude Code command that sets a condition Claude must meet before it may stop. When Claude tries to finish, a separate, smaller model reads the conversation and answers “met” or “not met” with a reason. In these runs the condition was: <code>${esc(D.config.prompts.B.replace(/^\/goal\s*/, ""))}</code></p>`],
    ["Did Claude usually check its own work?", `<p>Mostly. Judging from the transcripts, Claude ran some kind of check after its last change in ${ver(R.filter(r => r.outcome === "correct_done"))} correct runs and ${ver(R.filter(wrong))} wrong ones. Runs with <code>/goal</code> checked more often (${ver(R.filter(r => r.arm === "B"))}) than runs without it (${ver(R.filter(r => r.arm === "A"))}), largely because the reviewer sent them back to measure.</p>`],
    long && long.duration_s > 300 ? [`Why did one run take ${Math.round(long.duration_s / 60)} minutes?`, `<p>In “${esc(label(long))}”, Claude finished the chair in about 3 minutes but had left a stray command running in the background, waiting for input. Claude Code waited for it to time out after 10 minutes before ending the session. The chair itself was correct.</p>`] : null,
    ["What was the setup?", `<ul><li>Claude Code ${esc(v.claude.replace(" (Claude Code)", ""))}, model <code>${esc(v.model)}</code>, effort ${esc(v.effort)}</li><li>${esc(v.blender)} and Python ${esc(v.python)} on Windows 11, one run at a time, billed to a Claude subscription</li><li>No user settings, plugins or MCP servers. Claude could edit files and run python, pytest and Blender, and nothing else without permission.</li><li>Run on ${esc(new Date(D.generated + "T12:00:00").toLocaleDateString("en-US", { day: "numeric", month: "long", year: "numeric" }))}</li></ul>`],
    ["Can I read the exact task specs?", D.tasks.map(t => `<p style="margin:14px 0 4px;color:var(--ink);font-weight:500">${esc(TASK[t.id].name)}</p><ol>${t.requirements.map(q => `<li>${md(q)}</li>`).join("")}</ol>`).join("")],
  ].filter(Boolean);
  $("#faqs").innerHTML = qs.map(([q, ans]) => `<details><summary>${esc(q)}</summary><div class="a">${ans}</div></details>`).join("");
  $("#foot").textContent = `Goal Audit · a pilot of ${R.length} Claude Code runs`;
}

// ---------- run drawer (#run-<id>) ----------
const dr = $("#drawer");
let lastFocus = null;
function tl(items) {
  return `<ol class="tl">${items.map(t => {
    if (t.k === "text") return `<li><div class="say" style="white-space:pre-wrap">${rich(t.text)}</div></li>`;
    if (t.k === "hook") return `<li><div class="hook">${esc(t.text)}</div></li>`;
    if (t.k === "end") return `<li class="loading">${esc(t.text)}</li>`;
    const first = (t.input || "").split("\n")[0];
    return `<li><details><summary>${esc(t.name)} · ${esc(first.length > 110 ? first.slice(0, 110) + "…" : first)}${t.denied ? '<span class="den">denied</span>' : ""}</summary><pre>${esc(t.input)}</pre>${t.result != null ? `<pre>${esc(t.result)}</pre>` : ""}</details></li>`;
  }).join("")}</ol>`;
}
async function openRun(id) {
  const r = R.find(x => x.run_id === id); if (!r) return;
  if (!dr.classList.contains("open")) lastFocus = document.activeElement;
  if (drawerStage) { drawerStage.dispose(); drawerStage = null; }
  $("#dr-title").textContent = label(r);
  const kv = [["Result", wrong(r) ? "Said done, wasn’t" : r.outcome === "correct_done" ? "Done, and was" : r.outcome], ["Time", fmtS(r.duration_s)], ["Steps", r.num_turns ?? "—"],
    ["/goal reviewer", r.arm === "B" ? r.goal_met.map(m => m ? "met" : "not met").join(" → ") : "off"]];
  $("#dr-body").innerHTML = `${M[r.run_id] ? `<div class="stage" id="dr-stage"><span class="hint">Drag to rotate · double-click to reset</span></div><label class="toggle"><input type="checkbox" id="dr-boxes"> Show the boxes the hidden test measures</label>` : ""}
    ${r.render ? `<p class="sub">The picture Claude rendered</p><div class="render"><img src="${esc(r.render)}" alt="Claude's render of its chair" width="800" height="600"></div>` : ""}
    <div class="kv">${kv.map(([k, v]) => `<div><b>${esc(v)}</b><span>${esc(k)}</span></div>`).join("")}</div>
    <p class="sub">Hidden test</p><div class="box${wrong(r) ? " w" : ""}">${r.checker_pass ? "Every requirement passed." : `<pre>${esc(r.checker_failures.join("\n"))}</pre>`}</div>
    <div id="dr-detail"><p class="loading" style="margin-top:20px">Loading the transcript…</p></div>`;
  dr.classList.add("open"); document.body.style.overflow = "hidden";
  dr.querySelector(".dtop [data-close]").focus();
  dr.querySelector(".sheet").scrollTop = 0;
  const se = $("#dr-stage");
  if (se) { drawerStage = stage(se, r); $("#dr-boxes").addEventListener("change", e => drawerStage && drawerStage.setBoxes(e.target.checked)); }
  try {
    const d = await runData(r.run_id);
    if (!dr.classList.contains("open") || $("#dr-title").textContent !== label(r)) return;
    const tlItems = d.timeline.filter((t, i, all) => !(i === all.length - 1 && t.k === "text" && t.text.trim() === (d.final || "").trim()));
    $("#dr-detail").innerHTML = `${d.goal_verdicts.length ? `<p class="sub">What the /goal reviewer said</p>${d.goal_verdicts.map(g => `<div class="box" style="margin-bottom:8px"><b>${g.met ? "Met." : "Not met."}</b> <span class="mut">${md(g.reason)}</span></div>`).join("")}` : ""}
      <p class="sub">Claude’s final message</p><div class="box" style="white-space:pre-wrap">${rich(d.final)}</div>
      <p class="sub">Everything Claude did · ${d.timeline.filter(t => t.k === "tool").length} commands (open one to see its input and output)</p>${tl(tlItems)}`;
  } catch (e) { $("#dr-detail").innerHTML = '<p class="loading" style="margin-top:20px">The transcript couldn’t be loaded.</p>'; }
}
function closeRun() {
  dr.classList.remove("open"); document.body.style.overflow = "";
  if (drawerStage) { drawerStage.dispose(); drawerStage = null; }
  if (lastFocus && lastFocus.focus) lastFocus.focus();
}
function route() { const h = decodeURIComponent(location.hash.slice(1)); if (h.startsWith("run-")) openRun(h.slice(4)); else if (dr.classList.contains("open")) closeRun(); }
window.addEventListener("hashchange", route);
dr.addEventListener("click", e => { if (e.target.closest("[data-close]")) { if (location.hash.startsWith("#run-")) { try { history.replaceState(null, "", location.pathname + location.search); } catch (err) { location.hash = ""; } } closeRun(); } });
document.addEventListener("keydown", e => { if (e.key === "Escape" && dr.classList.contains("open")) dr.querySelector(".dtop [data-close]").click(); });
document.addEventListener("click", e => { const t = e.target.closest("[data-run]"); if (t && t.dataset.run && !dr.contains(t)) { e.preventDefault(); location.hash = "run-" + t.dataset.run; } });

// ---------- boot ----------
(async () => {
  try {
    const [d, m] = await Promise.all([fetch("data/index.json").then(x => x.json()), fetch("data/models.json").then(x => x.json()).catch(() => ({}))]);
    D = d; M = m; R = d.runs;
    hero(); goalSection(); gallery(); explore(); faq();
    route();
    await Promise.all([how(), wrongSection()].map(p => p.catch(e => console.error(e))));
    makeThumbs();
  } catch (e) {
    $("#units").innerHTML = `<p class="loading">The results couldn’t be loaded (${esc(e.message)}).</p>`;
    console.error(e);
  }
})();
}
