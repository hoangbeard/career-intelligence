/* Career Intelligence dashboard: a read-only view of the workspace, served by
   `career ui`. Hash routes: #/dashboard, #/jobs[/<label>], #/job/<id>[/<tab>],
   #/companies, #/company/<slug>, #/profile, #/reports, #/doc/<path>. */
(function () {
  "use strict";

  const { render: md, esc } = window.Markdown;
  const main = document.getElementById("main");
  const state = { data: null, sort: "id", jobsFilter: "", focus: 0, jobCache: {} };
  const LOW_RECS = new Set(["Skip", "Low Priority"]);

  // --- data -------------------------------------------------------------------

  async function api(path) {
    const res = await fetch(path, { headers: { Accept: "application/json" } });
    if (!res.ok) throw new Error((await res.json().catch(() => ({}))).error || res.statusText);
    return res.json();
  }

  async function load() {
    state.data = await api("/api/snapshot");
    state.jobCache = {};
    const d = state.data;
    document.getElementById("workspace-name").textContent = d.name ? `${d.name} · ${d.root}` : d.root;
    document.getElementById("version").textContent = "v" + d.version;
    document.getElementById("count-jobs").textContent = d.stats.total || "";
    document.getElementById("count-companies").textContent = d.stats.companies || "";
    document.getElementById("count-reports").textContent = d.reports.length || "";
    document.getElementById("count-history").textContent = d.employers.length || "";
    document.getElementById("nav-labels").innerHTML = d.labels
      .filter((l) => l.count)
      .map((l) => `<a href="#/jobs/${l.name.toLowerCase()}" data-route="jobs/${l.name.toLowerCase()}"><span class="dot c-${l.color}"></span>${l.name}<span class="nav-count">${l.count}</span></a>`)
      .join("");
  }

  const byId = (id) => state.data.jobs.find((j) => j.id === id);
  const byPath = (path) => state.data.jobs.find((j) => j.path === path);
  const labelColor = (name) => (state.data.labels.find((l) => l.name === name) || { color: "unknown" }).color;

  // --- small pieces -----------------------------------------------------------

  function score(value, wide) {
    if (typeof value !== "number") return `<span class="muted">—</span>`;
    const cls = value >= 80 ? "hi" : value < 60 ? "lo" : "";
    return `<div class="score"><span class="num">${value}</span>${wide === false ? "" : `<div class="bar"><i class="${cls}" style="width:${Math.max(2, Math.min(100, value))}%"></i></div>`}</div>`;
  }
  const statusPill = (job) => `<span class="pill"><span class="dot c-${labelColor(job.label)}"></span>${esc(job.label)}</span>`;
  const recPill = (rec) => (rec ? `<span class="pill rec ${LOW_RECS.has(rec) ? "low" : ""}">${esc(rec)}</span>` : "");
  const nextOf = (job) => (job.blocker ? { text: job.blocker, blocker: true } : job.next_step ? { text: job.next_step, blocker: false } : null);
  const fmtDate = (s) => (s ? String(s).slice(0, 10) : "");

  // Turns a workspace path from a Markdown link into a dashboard route.
  function linkFor(path, anchor) {
    const tabs = { "README.md": "", "jd.md": "jd", "analysis.md": "analysis", "notes.md": "notes", "cv/cv.md": "cv", "job.yml": "data", "interview-prep.md": "interview-prep", "offer.md": "offer", "study-plan.md": "study-plan" };
    const job = state.data.jobs.find((j) => path === j.path || path.startsWith(j.path + "/"));
    if (job) {
      const rest = path.slice(job.path.length + 1);
      if (rest in tabs) return `#/job/${job.id}${tabs[rest] ? "/" + tabs[rest] : ""}`;
      if (rest.startsWith("messages")) return `#/job/${job.id}/messages`;
      if (/\.(pdf|png|jpe?g|webp)$/i.test(rest)) return "/files/" + encodeURI(path);
      if (rest.startsWith("cv")) return `#/job/${job.id}/cv`;
      return "#/doc/" + encodeURI(path);
    }
    let m = path.match(/^jobs\/([^/]+)\/(README\.md)?$/) || path.match(/^jobs\/([^/]+)$/);
    if (m && m[1] !== "README.md" && m[1] !== "index.json") return `#/company/${m[1]}`;
    if (/^jobs\/?(README\.md)?$/.test(path)) return "#/jobs";
    if (/^profile\/work-history\/?$/.test(path)) return "#/history";
    m = path.match(/^profile\/work-history\/([^_/][^/]*\.md)$/);
    if (m) return "#/history/" + encodeURIComponent(m[1]);
    if (/^profile(\/README\.md)?\/?$/.test(path)) return "#/profile";
    if (/^reports\/?(README\.md)?$/.test(path)) return "#/reports";
    if (/^README\.md$/.test(path) || path === "") return "#/dashboard";
    if (/\.(pdf|png|jpe?g|webp)$/i.test(path)) return "/files/" + encodeURI(path);
    return "#/doc/" + encodeURI(path) + (anchor ? "" : "");
  }
  const doc = (text, base) => `<div class="doc">${md(text, base, linkFor)}</div>`;

  function page(crumbs, title, subtitle, body, actions = "") {
    return `<div class="page"><div class="page-head"><div>${crumbs ? `<div class="crumbs">${crumbs}</div>` : ""}<h1 class="title">${title}</h1>${subtitle ? `<div class="subtitle">${subtitle}</div>` : ""}</div>${actions}</div>${body}</div>`;
  }

  // --- dashboard --------------------------------------------------------------

  function dashboard() {
    const d = state.data;
    const s = d.stats;
    const count = (name) => (d.labels.find((l) => l.name === name) || { count: 0 }).count;
    const kpi = (label, value, foot, gold) => `<div class="card kpi"><div class="kpi-label">${label}</div><div class="kpi-value ${gold ? "gold" : ""}">${value ?? "—"}</div><div class="kpi-foot">${foot || "&nbsp;"}</div></div>`;
    const total = s.total || 1;
    const pipeline = d.labels.filter((l) => l.count).map((l) => `<span class="c-${l.color}" style="width:${(l.count / total) * 100}%;background:var(--c)" title="${l.name}: ${l.count}"></span>`).join("");
    const legend = d.labels.map((l) => `<a href="#/jobs/${l.name.toLowerCase()}"><span class="dot c-${l.color}"></span>${l.name}<b>${l.count}</b></a>`).join("");

    const order = d.open_labels;
    const open = d.jobs.filter((j) => order.includes(j.label)).sort((a, b) => order.indexOf(a.label) - order.indexOf(b.label) || (b.blocker ? 1 : 0) - (a.blocker ? 1 : 0) || b.id.localeCompare(a.id));
    const next = open.filter((j) => nextOf(j)).slice(0, 8).map((j) => {
      const n = nextOf(j);
      return `<a class="next-item" href="#/job/${j.id}"><span class="dot c-${labelColor(j.label)}"></span><div><div class="what ${n.blocker ? "blocker" : ""}">${n.blocker ? "Blocker: " : ""}${esc(n.text)}</div><div class="who">${j.id} · ${esc(j.role || "")} · ${esc(j.company || "")}</div></div></a>`;
    }).join("") || `<div class="empty">No next steps recorded. Open jobs keep theirs in <code>next_step</code>.</div>`;

    const buckets = [["< 60", 0, 59], ["60–69", 60, 69], ["70–79", 70, 79], ["80–89", 80, 89], ["90+", 90, 100]].map(([name, lo, hi]) => ({ name, n: d.jobs.filter((j) => typeof j.match_score === "number" && j.match_score >= lo && j.match_score <= hi).length }));
    const most = Math.max(1, ...buckets.map((b) => b.n));
    const hist = `<div class="hist">${buckets.map((b) => `<div><b>${b.n}</b><i style="height:${(b.n / most) * 72}px"></i><span>${b.name}</span></div>`).join("")}</div>`;

    const domains = {};
    d.jobs.forEach((j) => (j.domains || []).forEach((t) => (domains[t] = (domains[t] || 0) + 1)));
    const tags = Object.entries(domains).sort((a, b) => b[1] - a[1]).slice(0, 18).map(([t, n]) => `<span class="tag">${esc(t)}<b>${n}</b></span>`).join("") || `<span class="muted">No domains yet.</span>`;

    const recent = [...d.jobs].sort((a, b) => String(b.status_changed_at || b.last_checked_at || b.parsed_at || "").localeCompare(String(a.status_changed_at || a.last_checked_at || a.parsed_at || ""))).slice(0, 8);

    const body = `
      <div class="grid kpis">
        ${kpi("Open jobs", s.open, `${s.total} in total`, true)}
        ${kpi("Applied", count("Applied"), "waiting for a reply")}
        ${kpi("Interviewing", count("Interview"), "in process")}
        ${kpi("Offers", count("Offer"), count("Accepted") ? `${count("Accepted")} accepted` : "")}
        ${kpi("Avg match (open)", s.avg_match_open, "Overall Match /100")}
        ${kpi("Companies", s.companies, `${s.employers} employers in your history`)}
      </div>
      <div class="grid cols-2">
        <div class="card"><div class="card-head"><span class="card-title">Pipeline</span><a class="muted" href="#/jobs">All jobs →</a></div>
          <div class="card-body"><div class="pipeline">${pipeline}</div><div class="legend">${legend}</div></div></div>
        <div class="card"><div class="card-head"><span class="card-title">Match score distribution</span></div><div class="card-body">${hist}</div></div>
        <div class="card"><div class="card-head"><span class="card-title">Next up</span><span class="muted">${open.length} open</span></div><div class="card-body">${next}</div></div>
        <div class="card"><div class="card-head"><span class="card-title">Recently updated</span></div>
          <div class="rows">${recent.map((j) => jobRow(j, true)).join("") || `<div class="empty">No jobs yet.</div>`}</div></div>
        <div class="card" style="grid-column: 1 / -1"><div class="card-head"><span class="card-title">Domains</span></div><div class="card-body"><div class="tags">${tags}</div></div></div>
      </div>`;
    const who = d.name ? `${esc(d.name)}'s job search` : "Your job search";
    return page("", "Dashboard", `${who} · updated ${esc(d.generated_on)}`, body);
  }

  // --- jobs -------------------------------------------------------------------

  function jobRow(j, compact) {
    if (compact) {
      return `<a class="row" style="grid-template-columns: 96px minmax(0,1fr) 120px" href="#/job/${j.id}"><span class="id">${j.id}</span><div class="main-cell"><div class="role">${esc(j.role || "")}</div><div class="sub">${esc(j.company || "")}</div></div>${statusPill(j)}</a>`;
    }
    const n = state.data.open_labels.includes(j.label) ? nextOf(j) : null;
    return `<a class="row" href="#/job/${j.id}" data-id="${j.id}"><span class="id">${j.id}</span>
      <div class="main-cell"><div class="role">${esc(j.role || "")}</div><div class="sub">${esc(j.company || "")}${n ? ` · <span class="${n.blocker ? "blocker" : ""}">${esc(n.text)}</span>` : ""}</div></div>
      <div>${statusPill(j)}</div><div>${score(j.match_score)}</div><div>${score(j.career_score)}</div><div>${recPill(j.recommendation)}</div></a>`;
  }

  function jobs(labelFilter) {
    const d = state.data;
    const label = labelFilter ? d.labels.find((l) => l.name.toLowerCase() === labelFilter) : null;
    const q = state.jobsFilter.trim().toLowerCase();
    let list = d.jobs.filter((j) => (!label || j.label === label.name) && (!q || [j.id, j.role, j.company, j.status, j.recommendation, ...(j.domains || [])].join(" ").toLowerCase().includes(q)));
    const sorters = {
      id: (a, b) => b.id.localeCompare(a.id),
      match: (a, b) => (b.match_score ?? -1) - (a.match_score ?? -1),
      career: (a, b) => (b.career_score ?? -1) - (a.career_score ?? -1),
    };
    list.sort(sorters[state.sort]);
    const chips = `<a class="chip ${label ? "" : "on"}" href="#/jobs">All <span class="n">${d.stats.total}</span></a>` + d.labels.filter((l) => l.count).map((l) => `<a class="chip ${label && label.name === l.name ? "on" : ""}" href="#/jobs/${l.name.toLowerCase()}"><span class="dot c-${l.color}"></span>${l.name} <span class="n">${l.count}</span></a>`).join("");
    const head = `<div class="row row-head"><span><button data-sort="id" class="${state.sort === "id" ? "on" : ""}">ID</button></span><span>Role · company · next step</span><span>Status</span><span><button data-sort="match" class="${state.sort === "match" ? "on" : ""}">Match</button></span><span><button data-sort="career" class="${state.sort === "career" ? "on" : ""}">Career</button></span><span>Recommendation</span></div>`;
    let rows;
    if (label || q || state.sort !== "id") {
      rows = list.map((j) => jobRow(j)).join("");
    } else {
      rows = d.labels.filter((l) => l.count).map((l) => {
        const group = list.filter((j) => j.label === l.name);
        return `<div class="group-title"><span class="dot c-${l.color}"></span>${l.name}<span class="count">${group.length}</span></div>` + group.map((j) => jobRow(j)).join("");
      }).join("");
    }
    const body = `<div class="toolbar">${chips}<input class="filter" id="jobs-filter" type="search" placeholder="Filter…" value="${esc(state.jobsFilter)}" /></div>
      <div class="card"><div class="rows" id="job-rows">${head}${rows || `<div class="empty">No jobs match.</div>`}</div></div>`;
    return page("", label ? label.name : "Jobs", label ? esc(label.meaning) : `${d.stats.total} jobs · ${d.stats.open} open`, body);
  }

  // --- one job ----------------------------------------------------------------

  async function job(id, tab) {
    const j = byId(id);
    if (!j) return page("", "Job not found", esc(id), "");
    const data = state.jobCache[id] || (state.jobCache[id] = await api("/api/job/" + encodeURIComponent(id)));
    const t = data.texts;
    const tabs = [
      ["", "Overview", "README.md"],
      ["jd", "Job description", "jd.md"],
      ["analysis", "Analysis", "analysis.md"],
      ["cv", "CV", null],
      ["messages", "Messages", null],
      ["interview-prep", "Interview prep", "interview-prep.md"],
      ["offer", "Offer", "offer.md"],
      ["study-plan", "Study plan", "study-plan.md"],
      ["notes", "Notes", "notes.md"],
      ["data", "Data", null],
    ].filter(([key, , file]) => (file ? t[file] : key === "cv" ? data.cv.length : key === "messages" ? data.messages.length + data.files.length : true));
    const current = tabs.find(([key]) => key === (tab || "")) || tabs[0];
    let content;
    if (current[0] === "cv") {
      content = await cvTab(j, data);
    } else if (current[0] === "messages") {
      const items = [...data.messages, ...data.files];
      content = `<div class="card list-plain">${items.map((p) => `<a class="item" href="${linkFor(p).startsWith("/files/") ? "/files/" + encodeURI(p) : "#/doc/" + encodeURI(p)}"><span class="grow">${esc(p.slice(j.path.length + 1))}</span></a>`).join("")}</div>`;
    } else if (current[0] === "data") {
      const rows = Object.entries(data.data || {}).map(([k, v]) => `<tr><th>${esc(k)}</th><td>${esc(Array.isArray(v) ? v.join("\n") : v ?? "null").replace(/\n/g, "<br />")}</td></tr>`).join("");
      content = `<div class="doc"><div class="table-wrap"><table><tbody>${rows}</tbody></table></div></div>`;
    } else {
      let text = t[current[2]];
      // The page header already shows the title and the Job ID line.
      if (current[0] === "") text = text.replace(/^# .*\n/, "").replace(/^> \*\*Job ID:\*\*.*\n/m, "");
      content = doc(text, j.path);
    }

    const company = data.company;
    const n = state.data.open_labels.includes(j.label) ? nextOf(j) : null; // closed jobs have no next step
    const links = [
      j.apply_url ? `<a class="btn primary" href="${esc(j.apply_url)}" target="_blank" rel="noopener noreferrer">Apply →</a>` : "",
      /^https?:/.test(j.source || "") ? `<a class="btn" href="${esc(j.source)}" target="_blank" rel="noopener noreferrer">Original posting</a>` : "",
      company ? `<a class="btn" href="#/company/${company.slug}">${esc(company.name)}</a>` : "",
    ].join("");
    const side = `<div class="card side"><div class="card-head"><span class="card-title">Details</span></div><div class="card-body"><dl>
      ${[["Status", `${esc(j.label)} <span class="muted">(${esc(j.status)})</span>`], ["Location", esc(j.location || "")], ["Work mode", esc(j.work_mode || "")], ["Seniority", esc(j.seniority || "")], ["Role mix", esc(j.role_mix || "")], ["Pay", esc(j.salary_range || "")], ["Contact", esc([j.contact_person, j.contact_channel].filter(Boolean).join(" · "))], ["Checked", fmtDate(j.last_checked_at)], ["Changed", fmtDate(j.status_changed_at)]]
        .filter(([, v]) => v && v !== "unknown").map(([k, v]) => `<dt>${k}</dt><dd>${v}</dd>`).join("")}
      </dl>${(j.domains || []).length ? `<div class="tags" style="margin-top:12px">${j.domains.map((t) => `<span class="tag">${esc(t)}</span>`).join("")}</div>` : ""}</div></div>`;

    const head = `<div class="job-head">${statusPill(j)}${recPill(j.recommendation)}<span class="muted">${esc(j.path)}</span></div>
      <div class="scores"><div><div class="label">Overall Match${j.match_band ? " · " + j.match_band : ""}</div>${score(j.match_score)}</div><div><div class="label">Career Acceleration${j.career_band ? " · " + j.career_band : ""}</div>${score(j.career_score)}</div></div>
      ${links ? `<div class="links">${links}</div>` : ""}
      ${n ? `<div class="callout ${n.blocker ? "warn" : ""}"><b>${n.blocker ? "Clear this first:" : "Next:"}</b>${esc(n.text)}</div>` : ""}
      <div class="tabs">${tabs.map(([key, name]) => `<a class="tab ${key === current[0] ? "on" : ""}" href="#/job/${j.id}${key ? "/" + key : ""}">${name}</a>`).join("")}</div>
      <div class="layout-2"><div>${content}</div>${side}</div>`;
    return page(`<a href="#/jobs">Jobs</a> / ${j.id}`, esc(j.role || j.id), esc(j.company || ""), head);
  }

  // --- CV: preview, PDF, export ---------------------------------------------

  async function cvTab(j, data) {
    const cvMd = data.cv.find((p) => /\/cv\.md$/.test(p));
    const pdfs = data.cv.filter((p) => p.endsWith(".pdf"));
    const recorded = data.data && data.data.cv_pdf ? j.path + "/" + data.data.cv_pdf : null;
    const pdf = recorded && pdfs.includes(recorded) ? recorded : null;
    const view = state.cvView || "preview";
    const action = pdf
      ? `<a class="btn primary" href="/files/${encodeURI(pdf)}?download=1">Download PDF</a>`
      : cvMd ? `<button class="btn primary" type="button" id="export-pdf" data-id="${j.id}">Export PDF</button>` : "";
    const views = [["preview", "Preview"], ...(pdfs.length ? [["pdf", "PDF"]] : []), ["markdown", "Markdown"]]
      .map(([key, name]) => `<button type="button" class="chip ${view === key ? "on" : ""}" data-cv-view="${key}">${name}</button>`).join("");
    const others = pdfs.filter((p) => p !== pdf).map((p) => `<a class="muted" href="/files/${encodeURI(p)}?download=1">${esc(p.split("/").pop())}</a>`).join(" · ");
    const bar = `<div class="toolbar cv-bar">${views}<span class="grow"></span>${action}</div>
      <div id="export-status"></div>${others ? `<div class="muted cv-others">Other files: ${others}</div>` : ""}`;
    if (!cvMd && !pdfs.length) return `<div class="callout">No CV yet. Ask the agent to "write the CV for ${j.id}".</div>`;
    if (view === "pdf" && pdfs.length) {
      return bar + `<iframe class="pdf" src="/files/${encodeURI(pdf || pdfs[0])}" title="CV PDF"></iframe>`;
    }
    const text = cvMd ? (await api("/api/text/" + encodeURI(cvMd))).text : "";
    if (view === "markdown") return bar + doc(text, j.path + "/cv");
    // The exact template, paginated like the PDF; plain Markdown when the PDF tools are missing.
    const probe = cvMd ? await fetch("/cv-preview/" + encodeURIComponent(j.id)) : null;
    if (probe && probe.ok) {
      return bar + `<iframe class="cv-frame" sandbox="allow-scripts" src="/cv-preview/${encodeURIComponent(j.id)}" title="CV preview"></iframe>`;
    }
    const why = probe ? (await probe.json().catch(() => ({}))).error || "" : "";
    return bar + `<div class="callout warn">Exact preview unavailable${why ? ": " + esc(why.split("\n").pop()) : ""}. Run <code>career setup-pdf</code> once for the template preview and PDF export.</div><div class="cv-paper">${doc(text, j.path + "/cv")}</div>`;
  }

  async function exportPdf(button) {
    const id = button.dataset.id;
    const status = document.getElementById("export-status");
    button.disabled = true;
    button.textContent = "Exporting…";
    status.innerHTML = `<div class="callout">Checking the CV against your work history, building the PDF, then saving it to the repository. This takes a few seconds.</div>`;
    try {
      const res = await fetch("/api/export/" + encodeURIComponent(id), { method: "POST", headers: { "X-Career-Token": state.data.token, "Content-Type": "application/json" }, body: "{}" });
      const out = await res.json();
      if (!out.ok) {
        status.innerHTML = `<div class="callout warn"><b>Not exported.</b> Fix the points below, or ask the agent.</div><pre class="log">${esc(out.log || out.error || "")}</pre>`;
        button.disabled = false;
        button.textContent = "Export PDF";
        return;
      }
      const a = document.createElement("a");
      a.href = "/files/" + encodeURI(out.pdf) + "?download=1";
      document.body.appendChild(a);
      a.click();
      a.remove();
      delete state.jobCache[id];
      await load();
      await route();
      const after = document.getElementById("export-status");
      if (after) after.innerHTML = out.saved
        ? `<div class="callout">PDF exported and saved to the repository.</div>`
        : `<div class="callout warn"><b>PDF exported, but not saved.</b> Run <code>career save</code> or ask the agent.</div><pre class="log">${esc(out.log)}</pre>`;
    } catch (error) {
      status.innerHTML = `<div class="callout warn">${esc(error.message)}</div>`;
      button.disabled = false;
      button.textContent = "Export PDF";
    }
  }

  // --- work history -------------------------------------------------------------

  function months(from, to) {
    const parse = (v) => (/^\d{4}-\d{2}/.test(String(v || "")) ? Number(String(v).slice(0, 4)) * 12 + Number(String(v).slice(5, 7)) - 1 : null);
    const a = parse(from);
    const now = new Date();
    const b = parse(to) ?? (a !== null ? now.getFullYear() * 12 + now.getMonth() : null);
    if (a === null || b === null || b < a) return "";
    const n = b - a + 1;
    const y = Math.floor(n / 12);
    const m = n % 12;
    return [y ? `${y} yr${y > 1 ? "s" : ""}` : "", m ? `${m} mo` : ""].filter(Boolean).join(" ");
  }

  function history() {
    const d = state.data;
    const items = d.employers.map((e) => {
      const verified = String(e.verified).toLowerCase() === "true";
      const titles = Array.isArray(e.titles) ? e.titles.join(" · ") : e.titles || "";
      return `<a class="item" href="#/history/${encodeURIComponent(e._file)}"><div class="grow"><div style="font-weight:500">${esc(e.company || e._file)}</div><div class="muted" style="font-size:12px">${esc(titles)}</div></div>
        <div class="muted" style="width:190px;font-size:12px">${esc(e.start || "?")} – ${esc(e.end || "now")}<br />${months(e.start, e.end)}</div>
        <span class="pill"><span class="dot c-${verified ? "accepted" : "rejected"}"></span>${verified ? "Verified" : "Not verified"}</span></a>`;
    }).join("");
    const notes = d.history_notes.map((n) => `<a class="item" href="#/doc/${encodeURI("profile/work-history/" + n)}"><span class="grow">${esc(n)}</span></a>`).join("");
    const body = `<div class="card list-plain">${items || `<div class="empty">Empty. Ask the agent to build it from your CV.</div>`}</div>
      ${notes ? `<h3 class="section-title">Notes</h3><div class="card list-plain">${notes}</div>` : ""}`;
    return page("", "Work history", `${d.employers.length} employers · the only evidence for scores and CVs`, body);
  }

  async function employer(file) {
    const e = state.data.employers.find((x) => x._file === file);
    const text = (await api("/api/text/" + encodeURI("profile/work-history/" + file))).text;
    if (!e) return page(`<a href="#/history">Work history</a>`, esc(file), "", doc(text, "profile/work-history"));
    const skip = new Set(["_file", "company", "slug"]);
    const rows = Object.entries(e).filter(([k, v]) => !skip.has(k) && v !== null && v !== "" && !(Array.isArray(v) && !v.length))
      .map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(Array.isArray(v) ? v.join(", ") : v)}</dd>`).join("");
    const side = `<div class="card side"><div class="card-head"><span class="card-title">Details</span></div><div class="card-body"><dl>${rows}<dt>Duration</dt><dd>${months(e.start, e.end)}</dd></dl></div></div>`;
    const body = `<div class="layout-2"><div class="card"><div class="card-body" style="padding-top:14px">${doc(text.replace(/^# .*$/m, ""), "profile/work-history")}</div></div>${side}</div>`;
    return page(`<a href="#/history">Work history</a>`, esc(e.company || file), esc(Array.isArray(e.titles) ? e.titles.join(" · ") : e.titles || ""), body);
  }

  // --- companies, profile, reports, documents ---------------------------------

  function companies() {
    const d = state.data;
    const items = d.companies.map((c) => {
      const mine = d.jobs.filter((j) => j.company_slug === c.slug);
      const open = mine.filter((j) => d.open_labels.includes(j.label)).length;
      const best = Math.max(-1, ...mine.map((j) => (typeof j.match_score === "number" ? j.match_score : -1)));
      return `<a class="item" href="#/company/${c.slug}"><div class="grow"><div style="font-weight:500">${esc(c.name)}</div><div class="muted" style="font-size:12px">${mine.length} job${mine.length === 1 ? "" : "s"}${open ? ` · ${open} open` : ""}</div></div><div style="width:160px">${best >= 0 ? score(best) : ""}</div></a>`;
    }).join("");
    return page("", "Companies", `${d.companies.length} companies · best Overall Match per company`, `<div class="card list-plain">${items || `<div class="empty">No companies yet.</div>`}</div>`);
  }

  async function company(slug) {
    const d = state.data;
    const c = d.companies.find((x) => x.slug === slug);
    if (!c) return page("", "Company not found", esc(slug), "");
    const text = (await api("/api/text/" + encodeURI(c.path))).text;
    const mine = d.jobs.filter((j) => j.company_slug === slug).sort((a, b) => b.id.localeCompare(a.id));
    const body = `<div class="layout-2"><div>${doc(text, "jobs/" + slug)}</div><div class="card"><div class="card-head"><span class="card-title">Jobs</span></div><div class="rows">${mine.map((j) => jobRow(j, true)).join("")}</div></div></div>`;
    return page(`<a href="#/companies">Companies</a>`, esc(c.name), "", body);
  }

  async function profile() {
    const d = state.data;
    const [readme, prof] = await Promise.all([
      api("/api/text/profile/README.md").catch(() => ({ text: "" })),
      api("/api/text/profile/career-profile.md").catch(() => ({ text: "" })),
    ]);
    const body = `<div class="layout-2"><div>${doc(prof.text, "profile")}</div><div class="card"><div class="card-body" style="padding-top:14px">${doc(readme.text.replace(/^# .*$/m, ""), "profile")}</div></div></div>`;
    return page("", "Profile", d.targets.length ? "Targets: " + d.targets.map(esc).join(" · ") : "", body);
  }

  function reports() {
    const d = state.data;
    const items = d.reports.map((r) => `<a class="item" href="#/doc/${encodeURI("reports/" + r.file)}"><span class="n" style="width:80px">${esc(r.date || "")}</span><span class="grow">${esc(r.title)}</span></a>`).join("");
    return page("", "Reports", "Comparisons and analyses across jobs", `<div class="card list-plain">${items || `<div class="empty">None yet. Ask the agent to "compare these jobs".</div>`}</div>`);
  }

  async function documentView(path) {
    const res = await api("/api/text/" + encodeURI(path));
    const base = path.split("/").slice(0, -1).join("/");
    const isMd = /\.md$/i.test(path);
    const body = isMd ? doc(res.text, base) : `<div class="doc"><pre><code>${esc(res.text)}</code></pre></div>`;
    const parts = path.split("/");
    const crumbs = parts.slice(0, -1).map((p, i) => `<a href="${linkFor(parts.slice(0, i + 1).join("/"))}">${esc(p)}</a>`).join(" / ");
    return page(crumbs, esc(parts[parts.length - 1]), "", `<div class="card"><div class="card-body" style="padding-top:16px">${body}</div></div>`);
  }

  // --- router -----------------------------------------------------------------

  async function route() {
    if (!state.data) await load();
    const hash = decodeURI(location.hash.replace(/^#\/?/, "")) || "dashboard";
    const [name, ...rest] = hash.split("/");
    document.querySelectorAll(".nav a").forEach((a) => {
      const r = a.dataset.route;
      a.classList.toggle("active", r === hash || (r === name && !["jobs"].includes(name)) || (r === "jobs" && name === "job") || (r === "jobs" && hash === "jobs"));
    });
    let html;
    try {
      if (name === "dashboard") html = dashboard();
      else if (name === "jobs") html = jobs(rest[0]);
      else if (name === "job") html = await job(rest[0], rest[1]);
      else if (name === "companies") html = companies();
      else if (name === "company") html = await company(rest[0]);
      else if (name === "profile") html = await profile();
      else if (name === "history") html = rest.length ? await employer(rest.join("/")) : history();
      else if (name === "reports") html = reports();
      else if (name === "doc") html = await documentView(rest.join("/"));
      else html = dashboard();
    } catch (error) {
      html = page("", "Something went wrong", esc(error.message), "");
    }
    main.innerHTML = html;
    main.scrollTop = 0;
    state.focus = -1;
    const filter = document.getElementById("jobs-filter");
    if (filter) {
      filter.addEventListener("input", () => {
        state.jobsFilter = filter.value;
        const pos = filter.selectionStart;
        route().then(() => {
          const f = document.getElementById("jobs-filter");
          f.focus();
          f.setSelectionRange(pos, pos);
        });
      });
    }
    main.querySelectorAll("[data-cv-view]").forEach((b) => b.addEventListener("click", () => {
      state.cvView = b.dataset.cvView;
      route();
    }));
    const exportButton = document.getElementById("export-pdf");
    if (exportButton) exportButton.addEventListener("click", () => exportPdf(exportButton));
    main.querySelectorAll("[data-sort]").forEach((b) => b.addEventListener("click", (e) => {
      e.preventDefault();
      state.sort = b.dataset.sort;
      route();
    }));
  }

  // --- search palette and keys --------------------------------------------------

  const palette = document.getElementById("palette");
  const pInput = document.getElementById("palette-input");
  const pList = document.getElementById("palette-list");
  let pIndex = 0;
  let pItems = [];

  function openPalette() {
    palette.hidden = false;
    pInput.value = "";
    drawPalette();
    pInput.focus();
  }
  function closePalette() {
    palette.hidden = true;
  }
  function drawPalette() {
    const q = pInput.value.trim().toLowerCase();
    pItems = state.data.jobs
      .filter((j) => !q || [j.id, j.role, j.company, j.status, ...(j.domains || [])].join(" ").toLowerCase().includes(q))
      .sort((a, b) => b.id.localeCompare(a.id))
      .slice(0, 40);
    pIndex = Math.min(pIndex, Math.max(0, pItems.length - 1));
    pList.innerHTML = pItems.map((j, i) => `<div class="palette-item ${i === pIndex ? "on" : ""}" data-i="${i}"><span class="id">${j.id}</span><span class="grow">${esc(j.role || "")} <span class="muted">· ${esc(j.company || "")}</span></span>${statusPill(j)}</div>`).join("") || `<div class="empty">Nothing found.</div>`;
  }
  pInput.addEventListener("input", () => {
    pIndex = 0;
    drawPalette();
  });
  pList.addEventListener("click", (e) => {
    const item = e.target.closest(".palette-item");
    if (item) {
      location.hash = "#/job/" + pItems[Number(item.dataset.i)].id;
      closePalette();
    }
  });
  palette.addEventListener("click", (e) => {
    if (e.target === palette) closePalette();
  });
  document.getElementById("search-trigger").addEventListener("click", openPalette);

  // Theme: light, dark or system (follows the operating system, the default).
  const MODES = ["light", "dark", "system"];
  const prefersLight = window.matchMedia("(prefers-color-scheme: light)");
  let mode = "system";
  function applyTheme() {
    document.documentElement.dataset.theme = mode === "system" ? (prefersLight.matches ? "light" : "dark") : mode;
    document.querySelectorAll("#theme-toggle [data-mode]").forEach((b) => {
      const on = b.dataset.mode === mode;
      b.classList.toggle("on", on);
      b.setAttribute("aria-pressed", String(on));
    });
  }
  function setTheme(next) {
    mode = MODES.includes(next) ? next : "system";
    try {
      localStorage.setItem("ci-theme", mode);
    } catch (e) { /* private mode */ }
    applyTheme();
  }
  document.querySelectorAll("#theme-toggle [data-mode]").forEach((b) => b.addEventListener("click", () => setTheme(b.dataset.mode)));
  prefersLight.addEventListener("change", applyTheme);
  try {
    mode = localStorage.getItem("ci-theme") || "system";
    if (!MODES.includes(mode)) mode = "system";
  } catch (e) { /* ignore */ }
  applyTheme();

  let lastKey = "";
  document.addEventListener("keydown", (e) => {
    if (!palette.hidden) {
      if (e.key === "Escape") closePalette();
      else if (e.key === "ArrowDown") { pIndex = Math.min(pItems.length - 1, pIndex + 1); drawPalette(); e.preventDefault(); }
      else if (e.key === "ArrowUp") { pIndex = Math.max(0, pIndex - 1); drawPalette(); e.preventDefault(); }
      else if (e.key === "Enter" && pItems[pIndex]) { location.hash = "#/job/" + pItems[pIndex].id; closePalette(); }
      return;
    }
    const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName);
    if (typing) {
      if (e.key === "Escape") document.activeElement.blur();
      return;
    }
    if (e.metaKey || e.ctrlKey || e.altKey) {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); openPalette(); }
      return;
    }
    const go = { d: "#/dashboard", j: "#/jobs", c: "#/companies", p: "#/profile", h: "#/history", r: "#/reports" };
    if (lastKey === "g" && go[e.key]) {
      location.hash = go[e.key];
      lastKey = "";
      return;
    }
    lastKey = e.key;
    if (e.key === "/") { e.preventDefault(); openPalette(); }
    else if (e.key === "t") setTheme(MODES[(MODES.indexOf(mode) + 1) % MODES.length]);
    else if (e.key === "Escape" && /^#\/job\//.test(location.hash)) history.back();
    else if (e.key === "j" || e.key === "k") {
      const rows = [...main.querySelectorAll("a.row[data-id]")];
      if (!rows.length) return;
      state.focus = Math.max(0, Math.min(rows.length - 1, state.focus + (e.key === "j" ? 1 : -1)));
      rows.forEach((r, i) => r.classList.toggle("focus", i === state.focus));
      rows[state.focus].scrollIntoView({ block: "nearest" });
    } else if (e.key === "Enter") {
      const row = main.querySelector("a.row.focus");
      if (row) location.hash = row.getAttribute("href");
    }
  });

  // Reload the data when the window comes back, so edits by the agent show up.
  window.addEventListener("focus", () => load().then(route).catch(() => {}));
  window.addEventListener("hashchange", route);
  route().catch((error) => (main.innerHTML = `<div class="page"><h1 class="title">Cannot load the workspace</h1><p class="muted">${esc(error.message)}</p></div>`));
})();
