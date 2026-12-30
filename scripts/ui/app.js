/* Career Intelligence dashboard: a read-only view of the workspace, served by
   `career ui`. Hash routes: #/dashboard, #/jobs[/<label>][?show=open&month=&applied=&role=&sort=], #/job/<id>[/<tab>],
   #/companies, #/company/<slug>, #/profile[/history[/<file>]|/preferences|/files],
   #/reports, #/doc/<path>. The shell is fixed: sidebar (can shrink to icons), a header with
   the page's breadcrumbs, title, subtitle and actions, and a footer with the plugin; only the
   page body scrolls. Every page is built from page() (head + body), section() for titled
   blocks, cards, rows and lists. */
(function () {
  "use strict";

  const { render: md, esc } = window.Markdown;
  const main = document.getElementById("main");
  const state = { data: null, sort: "id", jobsFilter: "", companiesFilter: "", companiesView: "all", unfolded: {}, focus: 0, jobCache: {}, contact: {}, open: new Set() };
  const LOW_RECS = new Set(["Skip", "Low Priority"]);
  // The Data tab lists job.yml in one order, whatever order a file was written in.
  const DATA_ORDER = ["schema", "id", "name", "company", "company_slug", "role", "status", "status_changed_at", "status_history", "recommendation", "match_score", "career_score", "role_mix", "priority", "next_step", "blocker", "location", "work_mode", "seniority", "salary_range", "domains", "source", "source_type", "apply_url", "source_urls", "parsed_at", "last_checked_at", "contact_month", "date_source", "contact_channel", "contact_person", "contacted_at", "contact_history", "conversation_history", "cv_used", "cv_pdf", "notes"];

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
    document.getElementById("count-jobs").textContent = d.stats.total || "";
    document.getElementById("count-companies").textContent = d.stats.companies || "";
    document.getElementById("count-reports").textContent = d.reports.length || "";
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
  const isOpen = (job) => state.data.open_labels.includes(job.label);
  const nextOf = (job) => (!isOpen(job) ? null : job.blocker ? { text: job.blocker, blocker: true } : job.next_step ? { text: job.next_step, blocker: false } : null);
  const fmtDate = (s) => (s ? String(s).slice(0, 10) : "");
  const plural = (n, word, many) => `${n} ${n === 1 ? word : many || word + "s"}`;
  const host = (url) => { try { return new URL(url).hostname.replace(/^www\./, ""); } catch (e) { return url; } };
  const today = () => new Date().toISOString().slice(0, 10);
  const daysBetween = (a, b) => Math.round((Date.parse(b) - Date.parse(a)) / 86400000);
  const ext = (url, text, cls = "btn") => `<a class="${cls}" href="${esc(url)}" target="_blank" rel="noopener noreferrer">${text}<span class="ext" aria-hidden="true">↗</span></a>`;
  const companyLink = (j) => (j.company_slug && state.data.companies.some((c) => c.slug === j.company_slug) ? `<a class="link" href="#/company/${j.company_slug}">${esc(j.company || j.company_slug)}</a>` : esc(j.company || ""));
  const empty = (text) => `<div class="empty">${text}</div>`;
  const ask = (text) => `<div class="empty-state"><div class="empty-title">Nothing here yet</div><div class="muted">Ask the agent: <code>${esc(text)}</code></div></div>`;

  // Turns a workspace path from a Markdown link into a dashboard route.
  function linkFor(path) {
    const tabs = { "README.md": "", "jd.md": "jd", "analysis.md": "analysis", "notes.md": "notes", "cv/cv.md": "cv", "job.yml": "data", "interview.md": "interview", "interview-prep.md": "interview", "offer.md": "offer", "study-guide.md": "study", "study-plan.md": "study" };
    const job = state.data.jobs.find((j) => path === j.path || path.startsWith(j.path + "/"));
    if (job) {
      const rest = path.slice(job.path.length + 1);
      if (rest in tabs) return `#/job/${job.id}${tabs[rest] ? "/" + tabs[rest] : ""}`;
      if (/\.(pdf|png|jpe?g|webp)$/i.test(rest)) return "/files/" + encodeURI(path);
      if (rest.startsWith("messages") || rest.startsWith("files")) return "#/doc/" + encodeURI(path);
      if (rest.startsWith("cv")) return `#/job/${job.id}/cv`;
      return "#/doc/" + encodeURI(path);
    }
    let m = path.match(/^jobs\/([^/]+)\/(README\.md)?$/) || path.match(/^jobs\/([^/]+)$/);
    if (m && m[1] !== "README.md" && m[1] !== "index.json") return `#/company/${m[1]}`;
    if (/^jobs\/?(README\.md)?$/.test(path)) return "#/jobs";
    if (/^profile\/work-history\/?(_index\.md)?$/.test(path)) return "#/profile/history";
    m = path.match(/^profile\/work-history\/([^_/][^/]*\.md)$/);
    if (m) return "#/profile/history/" + encodeURIComponent(m[1]);
    if (/^profile\/career-profile\.md$/.test(path)) return "#/profile/preferences";
    if (/^profile(\/README\.md)?\/?$/.test(path)) return "#/profile";
    if (/^profile\/[^/]+\/?$/.test(path) && !/\.\w+$/.test(path)) return "#/profile/files";
    if (/^reports\/?(README\.md)?$/.test(path)) return "#/reports";
    if (/^README\.md$/.test(path) || path === "") return "#/dashboard";
    if (/\.(pdf|png|jpe?g|webp|gif|svg)$/i.test(path)) return "/files/" + encodeURI(path);
    return "#/doc/" + encodeURI(path);
  }
  const doc = (text, base) => `<div class="doc">${md(text, base, linkFor)}</div>`;

  // The footer, the same on every page: the plugin this dashboard belongs to.
  function statusbar() {
    const p = state.data && state.data.plugin;
    if (!p) return "";
    const author = p.author && p.author.name ? `by ${p.author.url ? `<a class="link" href="${esc(p.author.url)}" target="_blank" rel="noopener noreferrer">${esc(p.author.name)}</a>` : esc(p.author.name)}` : "";
    const links = [
      p.repository && ext(p.repository, "GitHub", "link"),
      p.license && `${esc(p.license)} license`,
      author,
    ].filter(Boolean).join(" · ");
    return `<div class="bar-in"><div><b>${esc(p.name)}</b> plugin v${esc(p.version)} · ${links}</div>
      <div class="bar-note">Works with Claude Code, Codex and Cursor · read-only view of your workspace: ask your agent to change anything.</div></div>`;
  }

  // Every page is a head (breadcrumbs, title, subtitle on the left, actions on the right),
  // shown in the fixed header, and a body, the only part that scrolls.
  function page(crumbs, title, subtitle, body, actions = "") {
    return { head: { crumbs, title, subtitle, actions }, html: `<div class="page">${body}</div>` };
  }
  const topbar = document.getElementById("topbar");
  function drawHead(head) {
    topbar.hidden = !head;
    if (!head) return;
    topbar.innerHTML = `<div class="bar-in"><div class="page-title">${head.crumbs ? `<nav class="crumbs">${head.crumbs}</nav>` : ""}<h1 class="title">${head.title}</h1>${head.subtitle ? `<div class="subtitle">${head.subtitle}</div>` : ""}</div>${head.actions ? `<div class="page-actions">${head.actions}</div>` : ""}</div>`;
    topbar.querySelectorAll(".title, .subtitle").forEach((e) => (e.title = e.textContent)); // the full text when cut short
  }
  // Header and footer span the page, so they leave room for the scrollbar of the body.
  function fitBars() {
    document.getElementById("shell").style.setProperty("--sbw", main.offsetWidth - main.clientWidth + "px");
  }
  // A titled block of a page; `meta` sits next to the title, `action` on the right.
  function section(title, body, meta = "", action = "", cls = "") {
    return `<section class="section ${cls}"><div class="section-head"><h2>${title}</h2>${meta ? `<span class="section-meta">${meta}</span>` : ""}${action ? `<span class="section-action">${action}</span>` : ""}</div>${body}</section>`;
  }
  const subTabs = (items, current, base) => `<nav class="tabs">${items.map(([key, name, dim]) => `<a class="tab ${key === current ? "on" : ""} ${dim ? "dim" : ""}" href="${base}${key ? "/" + key : ""}">${name}</a>`).join("")}</nav>`;

  // The lifecycle of a job: the main path Analyzed → Applied → Interview →
  // Offer → Accepted, and a closing status (Declined, Rejected, Skipped) that
  // branches off below the furthest stage the job really reached.
  function stepper(j, compact) {
    const flow = j.flow;
    if (!flow) return "";
    const date = (d) => (!compact && d ? `<span class="step-date">${esc(d)}</span>` : "");
    const end = flow.end;
    const nodes = flow.steps.map((s, i) => {
      const branch = end && end.after === i
        ? `<div class="branch c-${end.key}"><span class="branch-line"></span><div class="branch-node"><span class="node"></span><span class="step-label">${esc(end.label)}</span>${date(end.date)}</div></div>`
        : "";
      return `<li class="step ${s.state} c-${s.key}${branch ? " has-branch" : ""}"><span class="node"></span><span class="step-label">${esc(s.label)}</span>${s.state !== "off" ? date(s.date) : ""}${branch}</li>`;
    });
    const title = end ? `Lifecycle: ${flow.steps.filter((s) => s.state !== "off").map((s) => s.label).join(" → ")} → ${end.label}` : "Lifecycle";
    return `<ol class="stepper ${compact ? "compact" : ""} ${end ? "branched" : ""}" aria-label="${esc(title)}">${nodes.join("")}</ol>`;
  }

  // --- dashboard --------------------------------------------------------------

  function dueOf(text) {
    // The last date in the text is the deadline ("email 2026-12-03; after 2026-12-17 follow up").
    const all = String(text || "").match(/\b20\d\d-\d\d-\d\d\b/g);
    return all ? all[all.length - 1] : null;
  }

  function dashboard() {
    const d = state.data;
    const s = d.stats;
    const now = today();
    const jobsAll = d.jobs;
    const count = (name) => (d.labels.find((l) => l.name === name) || { count: 0 }).count;
    const open = jobsAll.filter(isOpen);

    // Where you stand
    const applied = jobsAll.map((j) => j.applied_on).filter(Boolean).sort();
    const lastApplied = applied[applied.length - 1];
    const months = jobsAll.map((j) => j.month).filter(Boolean).sort();
    const thisMonth = now.slice(0, 7);
    const analyzedThisMonth = jobsAll.filter((j) => j.month === thisMonth).length;
    const active = ["Applied", "Interview", "Offer"].map((n) => [n, count(n)]).filter(([, n]) => n);
    const standing = active.length ? active.map(([n, c]) => `<a href="#/jobs/${n.toLowerCase()}"><b>${c}</b> ${n.toLowerCase()}</a>`).join(" · ") : "No application in progress";
    const facts = [
      ["Open jobs", s.open, `${s.total} analyzed in total`, jobsLink({ show: "open" })],
      ["Last application", lastApplied ? `${daysBetween(lastApplied, now)}d ago` : "—", lastApplied || "no date recorded", lastApplied && jobsLink({ applied: lastApplied })],
      ["Analyzed this month", analyzedThisMonth, `${jobsAll.filter((j) => j.month && j.month >= thisMonth.slice(0, 4)).length} this year`, jobsLink({ month: thisMonth })],
      ["Avg match (open)", s.avg_match_open ?? "—", "Overall Match /100", jobsLink({ show: "open", sort: "match" })],
    ].map(([k, v, f, href]) => `<${href ? `a href="${href}"` : "div"} class="fact"><div class="fact-label">${k}</div><div class="fact-value">${v}</div><div class="fact-foot">${esc(f)}</div></${href ? "a" : "div"}>`).join("");
    const hero = `<div class="card hero"><div class="hero-main"><div class="hero-kicker">Where you stand</div><div class="hero-line">${standing}</div>
        <div class="hero-targets">${d.targets.length ? d.targets.slice(0, 4).map((t) => `<a class="tag" href="${jobsLink({ role: t })}" title="Jobs with this role">${esc(t)}</a>`).join("") : `<span class="muted">No target roles yet. <a class="link" href="#/profile/preferences">Set them in Preferences</a>.</span>`}</div></div>
        <div class="hero-facts">${facts}</div></div>`;

    // Funnel: how far jobs got
    const reached = (i) => jobsAll.filter((j) => j.flow && j.flow.reached >= i).length;
    const funnelSteps = d.stages.map((name, i) => ({ name, n: reached(i) }));
    const top = Math.max(1, funnelSteps[0].n);
    const funnel = `<div class="funnel">${funnelSteps.map((f, i) => {
      const prev = i ? funnelSteps[i - 1].n : 0;
      const rate = i && prev ? Math.round((f.n / prev) * 100) + "%" : "";
      return `<div class="funnel-step"><div class="funnel-top"><span>${f.name}</span><b>${f.n}</b></div><div class="funnel-bar"><i style="width:${Math.max(f.n ? 3 : 0, (f.n / top) * 100)}%"></i></div><div class="funnel-rate">${rate ? `${rate} of ${d.stages[i - 1].toLowerCase()}` : "every job analyzed"}</div></div>`;
    }).join("")}</div>`;

    // Needs attention: blockers, then next steps by date
    const todo = open.filter((j) => nextOf(j)).map((j) => ({ j, n: nextOf(j), due: dueOf(nextOf(j).text) }))
      .sort((a, b) => (b.n.blocker ? 1 : 0) - (a.n.blocker ? 1 : 0) || (a.due || "9999").localeCompare(b.due || "9999"));
    const attention = todo.length ? `<div class="list">${todo.slice(0, 8).map(({ j, n, due }) => {
      const days = due ? daysBetween(now, due) : null;
      const badge = n.blocker ? `<span class="badge warn">Blocker</span>` : days === null ? "" : days < 0 ? `<span class="badge warn">${-days}d overdue</span>` : `<span class="badge">${days === 0 ? "today" : "in " + days + "d"}</span>`;
      return `<a class="list-item" href="#/job/${j.id}"><span class="dot c-${labelColor(j.label)}"></span><div class="grow"><div class="li-title">${esc(n.text)}</div><div class="li-sub">${j.id} · ${esc(j.role || "")} · ${esc(j.company || "")}</div></div>${badge}</a>`;
    }).join("")}</div>` : empty("No next steps. Open jobs keep theirs in <code>next_step</code>.");

    // Active pipeline: open jobs by stage
    const board = d.open_labels.slice().reverse().map((name) => {
      const items = open.filter((j) => j.label === name);
      return `<div class="lane"><div class="lane-head"><span class="dot c-${labelColor(name)}"></span>${name}<span class="muted">${items.length}</span></div>${items.map((j) => {
        const since = j.status_changed_at ? daysBetween(fmtDate(j.status_changed_at), now) : null;
        return `<a class="lane-card" href="#/job/${j.id}"><div class="li-title">${esc(j.role || "")}</div><div class="li-sub">${esc(j.company || "")}</div><div class="lane-foot">${typeof j.match_score === "number" ? `<span>Match <b>${j.match_score}</b></span>` : ""}${since !== null ? `<span>${since}d in stage</span>` : ""}</div></a>`;
      }).join("") || `<div class="lane-empty">—</div>`}</div>`;
    }).join("");

    // Activity: analyzed and applied per month, last 6 months
    const lastMonths = [];
    for (let k = 5; k >= 0; k--) {
      const dt = new Date(Date.UTC(Number(now.slice(0, 4)), Number(now.slice(5, 7)) - 1 - k, 1));
      lastMonths.push(dt.toISOString().slice(0, 7));
    }
    const per = lastMonths.map((m) => ({ m, a: jobsAll.filter((j) => j.month === m).length, p: jobsAll.filter((j) => (j.applied_on || "").slice(0, 7) === m).length }));
    const most = Math.max(1, ...per.map((x) => x.a));
    const activity = `<div class="cols">${per.map((x) => `<div class="col"><div class="col-bars"><i class="a" style="height:${(x.a / most) * 100}%" title="${x.a} analyzed"></i><i class="p" style="height:${(x.p / most) * 100}%" title="${x.p} applied"></i></div><div class="col-n">${x.a}<span>/${x.p}</span></div><div class="col-label">${x.m.slice(2).replace("-", "/")}</div></div>`).join("")}</div>
      <div class="legend-inline"><span><i class="sw a"></i>Analyzed</span><span><i class="sw p"></i>Applied</span></div>`;

    // Where you fit: domains of recent jobs with their average match
    const recent = jobsAll.filter((j) => j.month && j.month >= lastMonths[0]);
    const dom = {};
    recent.forEach((j) => (j.domains || []).forEach((t) => {
      dom[t] = dom[t] || { n: 0, sum: 0, scored: 0 };
      dom[t].n++;
      if (typeof j.match_score === "number") { dom[t].sum += j.match_score; dom[t].scored++; }
    }));
    const domRows = Object.entries(dom).sort((a, b) => b[1].n - a[1].n).slice(0, 8);
    const fit = domRows.length ? `<div class="list">${domRows.map(([t, v]) => {
      const avg = v.scored ? Math.round(v.sum / v.scored) : null;
      return `<div class="list-item static"><div class="grow"><div class="li-title">${esc(t)}</div><div class="li-sub">${plural(v.n, "job")}</div></div><div style="width:150px">${score(avg)}</div></div>`;
    }).join("")}</div>` : empty("No jobs in the last 6 months.");

    const body = `${hero}
      ${section("Funnel", `<div class="card pad">${funnel}</div>`, "how far your jobs got", `<a class="link" href="#/jobs">All jobs →</a>`)}
      ${section("Active pipeline", `<div class="board">${board}</div>`, plural(open.length, "open job"))}
      <div class="grid cols-2">
        ${section("Needs attention", `<div class="card">${attention}</div>`, `${todo.length} open with a next step`)}
        ${section("Activity", `<div class="card pad activity">${activity}</div>`, "last 6 months")}
      </div>
      ${section("Where you fit", `<div class="card">${fit}</div>`, "domains of jobs from the last 6 months · average Overall Match")}`;
    const who = d.name ? esc(d.name) : "Your job search";
    return page("", "Dashboard", `${who} · updated ${esc(d.generated_on)}`, body);
  }

  // --- jobs -------------------------------------------------------------------

  const JOB_COLS = "grid-template-columns: 104px minmax(0,1fr) 120px 120px 120px 140px";

  function jobRow(j) {
    const n = nextOf(j);
    return `<a class="row" style="${JOB_COLS}" href="#/job/${j.id}" data-id="${j.id}"><span class="id">${j.id}</span>
      <div class="main-cell"><div class="role">${esc(j.role || "")}</div><div class="sub">${esc(j.company || "")}${n ? ` · <span class="${n.blocker ? "blocker" : ""}">${esc(n.text)}</span>` : ""}</div></div>
      <div>${statusPill(j)}</div><div>${score(j.match_score)}</div><div>${score(j.career_score)}</div><div>${recPill(j.recommendation)}</div></a>`;
  }

  const jobsLink = (query) => "#/jobs?" + new URLSearchParams(query);

  // Every word of a target role is in the job title; "A / B" means either.
  function hasRole(job, role) {
    const title = String(job.role || "").toLowerCase();
    return role.toLowerCase().replace(/\s*\/\s*/g, "/").split(/\s+/).filter(Boolean).every((word) => word.split("/").some((w) => title.includes(w)));
  }

  // The filters a link may carry: show=open, month, applied (date) and role.
  function queryFilters(query) {
    const out = [];
    if (query.get("show") === "open") out.push(["Open jobs", isOpen]);
    const month = query.get("month");
    if (month) out.push([`Analyzed in ${month}`, (j) => j.month === month]);
    const applied = query.get("applied");
    if (applied) out.push([`Applied on ${applied}`, (j) => j.applied_on === applied]);
    const role = query.get("role");
    if (role) out.push([`Role: ${role}`, (j) => hasRole(j, role)]);
    return out;
  }

  function jobs(labelFilter, query) {
    const d = state.data;
    const label = labelFilter ? d.labels.find((l) => l.name.toLowerCase() === labelFilter) : null;
    const q = state.jobsFilter.trim().toLowerCase();
    const filters = queryFilters(query);
    const list = d.jobs.filter((j) => (!label || j.label === label.name) && filters.every(([, keep]) => keep(j)) && (!q || [j.id, j.role, j.company, j.status, j.recommendation, ...(j.domains || [])].join(" ").toLowerCase().includes(q)));
    const sorters = {
      id: (a, b) => b.id.localeCompare(a.id),
      match: (a, b) => (b.match_score ?? -1) - (a.match_score ?? -1),
      career: (a, b) => (b.career_score ?? -1) - (a.career_score ?? -1),
    };
    list.sort(sorters[state.sort]);
    const applied = filters.map(([name]) => `<a class="chip on" href="#/jobs" title="Remove this filter">${esc(name)} <span class="n">${list.length}</span> ✕</a>`).join("");
    const chips = applied + `<a class="chip ${label || filters.length ? "" : "on"}" href="#/jobs">All <span class="n">${d.stats.total}</span></a>` + d.labels.filter((l) => l.count).map((l) => `<a class="chip ${label && label.name === l.name ? "on" : ""}" href="#/jobs/${l.name.toLowerCase()}"><span class="dot c-${l.color}"></span>${l.name} <span class="n">${l.count}</span></a>`).join("");
    const sortBtn = (key, name) => `<button type="button" data-sort="${key}" class="${state.sort === key ? "on" : ""}">${name}${state.sort === key ? " ↓" : ""}</button>`;
    const head = `<div class="row row-head" style="${JOB_COLS}"><span>${sortBtn("id", "ID")}</span><span>Role · company · next step</span><span>Status</span><span>${sortBtn("match", "Match")}</span><span>${sortBtn("career", "Career")}</span><span>Recommendation</span></div>`;
    const toolbar = `<div class="toolbar">${chips}<span class="grow"></span><input class="filter" id="jobs-filter" type="search" placeholder="Filter by role, company, domain…" value="${esc(state.jobsFilter)}" /></div>`;
    let body;
    if (label || q || filters.length) {
      body = `<div class="card table">${head}${list.map(jobRow).join("") || empty("No jobs match.")}</div>`;
    } else {
      // One block per status, open ones first; closed ones fold away.
      body = d.labels.filter((l) => l.count).map((l) => {
        const group = list.filter((j) => j.label === l.name);
        const openGroup = d.open_labels.includes(l.name);
        const shown = openGroup || state.unfolded[l.name];
        return `<section class="group ${shown ? "" : "folded"}"><button type="button" class="group-head" data-fold="${l.name}" aria-expanded="${shown}"><span class="chev">${shown ? "▾" : "▸"}</span><span class="dot c-${l.color}"></span><h2>${l.name}</h2><span class="section-meta">${group.length} · ${esc(l.meaning)}</span></button>
          ${shown ? `<div class="card table">${head}${group.map(jobRow).join("")}</div>` : ""}</section>`;
      }).join("");
    }
    return page("", label ? label.name : "Jobs", label ? esc(label.meaning) : `${plural(d.stats.total, "job")} · ${d.stats.open} open`, toolbar + body);
  }

  // --- messages and shared knowledge ----------------------------------------

  const DIRECTIONS = { sent: "Sent", received: "Received", draft: "Draft", note: "Note" };
  // A block that stays closed until clicked, and stays open across reloads.
  const fold = (key, summary, body, cls) => `<details class="${cls}" data-key="${esc(key)}"${state.open.has(key) ? " open" : ""}><summary>${summary}</summary>${body}</details>`;

  // The messages of a job as bubbles on a timeline, newest on top: one tab per
  // person who wrote about the job, the one you work with first.
  function chat(j, data) {
    const people = data.contacts || [];
    const loose = data.thread.filter((m) => !m.contact).length;
    const tabs = [
      ...people.map((c) => ({ key: c.name, name: c.name, count: c.count, person: c })),
      ...(people.length && loose ? [{ key: "-other", name: "Other", count: loose }] : []),
    ];
    if (tabs.length > 1) tabs.push({ key: "-all", name: "All", count: data.thread.length });
    const current = tabs.find((x) => x.key === state.contact[j.id]) || tabs[0];
    const shown = !current || current.key === "-all" ? data.thread : data.thread.filter((m) => m.contact === (current.person ? current.key : ""));
    if (!data.thread.length && !people.length) return "";

    const tabBar = tabs.length > 1 ? `<div class="contacts" role="tablist" aria-label="Contacts">${tabs.map((x) => {
      const on = x.key === current.key;
      const main = x.person && x.person.main;
      return `<button type="button" role="tab" aria-selected="${on}" class="contact ${on ? "on" : ""} ${main ? "is-main" : ""}" data-contact="${esc(x.key)}" data-job="${esc(j.id)}"><span class="contact-name">${main ? `<span class="star" aria-hidden="true">★</span>` : ""}${esc(x.name)}<span class="n">${x.count}</span></span><span class="contact-kind">${main ? "Working with" : x.person ? "Also reached out" : x.key === "-all" ? "Everyone" : "No contact named"}</span></button>`;
    }).join("")}</div>` : "";

    const c = current && current.person;
    const about = c ? `<div class="contact-card ${c.main ? "is-main" : ""}">
        <div class="contact-title"><b>${esc(c.name)}</b>${c.main ? `<span class="badge is-main">★ Main contact</span>` : `<span class="badge">Also reached out</span>`}</div>
        <div class="muted">${[c.role, c.channels.join(", "), c.first && "first message " + c.first, c.last && c.last !== c.first && "latest " + c.last].filter(Boolean).map(esc).join(" · ") || "No message saved yet"}</div>
      </div>` : "";

    const items = shown.map((m) => {
      const key = `${m.path}#${m.index}`;
      const meta = [m.time, m.channel, m.subject].filter(Boolean).map(esc).join(" · ");
      // Say who a message of yours went to. With everyone on one timeline, also
      // when the file does not name them.
      const mine = m.direction === "sent" || m.direction === "draft";
      const peer = mine ? m.to || (current && current.key === "-all" ? m.contact : "") : "";
      const to = peer ? ` → ${peer}` : "";
      const summary = `<span class="msg-head"><b>${esc((m.from || (m.direction === "received" ? m.contact || j.contact_person || "Them" : "You")) + to)}</b><span class="badge ${m.direction}">${DIRECTIONS[m.direction]}</span><span class="msg-meta">${meta}</span></span><span class="msg-preview">${esc(m.preview)}</span>`;
      const note = m.note ? `<div class="msg-note">${md(m.note, j.path + "/messages", linkFor)}</div>` : "";
      const body = `<div class="msg-body">${note}${doc(m.body, j.path + "/messages")}<a class="msg-file" href="${linkFor(m.path)}">${esc(m.path.split("/").pop())}</a></div>`;
      return `<li class="msg ${m.direction}"><span class="msg-date">${esc(m.date || "No date")}</span>${fold(key, summary, body, "bubble")}</li>`;
    }).join("");
    const bar = `<div class="toolbar"><span class="muted">${plural(shown.length, "message")} · newest first</span><span class="grow"></span><button type="button" class="chip" data-fold-all="open">Show all</button><button type="button" class="chip" data-fold-all="">Hide all</button></div>`;
    return tabBar + about + (shown.length ? bar + `<ol class="chat">${items}</ol>` : "");
  }

  function fileList(j, paths) {
    return `<div class="card list">${paths.map((p) => {
      const name = p.slice(j.path.length + 1);
      return `<a class="list-item" href="${linkFor(p)}"><span class="file-icon">${/\.pdf$/i.test(p) ? "PDF" : /\.md$/i.test(p) ? "MD" : "FILE"}</span><div class="grow"><div class="li-title">${esc(name.split("/").pop())}</div><div class="li-sub">${esc(name.split("/")[0])}</div></div></a>`;
    }).join("")}</div>`;
  }

  // Topics of the knowledge library that this tab links to.
  function sharedTopics(list) {
    if (!list.length) return "";
    const cards = list.map((t) => fold("topic:" + t.id, `<span class="topic-title">${esc(t.title)}</span><code>${esc(t.id)}</code>`, doc(t.text.replace(/^---\n[\s\S]*?\n---\n/, "").replace(/^\s*# .*\n/, ""), "knowledge"), "topic")).join("");
    return section("Shared topics", cards, `${plural(list.length, "topic")} · written once, used by every job that links it`);
  }

  // --- one job ----------------------------------------------------------------

  // The README without what the page header already shows (title, decision
  // line, posting links, next step) and without its file list: the tabs are
  // the way to the other files here.
  function overviewText(text, j) {
    text = text.replace(/^# .*\n/, "").replace(/^> \*\*Job ID:\*\*.*\n/m, "");
    const first = text.search(/^## /m);
    let headBlock = first >= 0 ? text.slice(0, first) : text;
    const rest = first >= 0 ? text.slice(first) : "";
    const words = (t) => new Set(String(t || "").toLowerCase().match(/[\p{L}\d-]{3,}/gu) || []);
    const nextWords = words(j.next_step);
    headBlock = headBlock.split("\n").filter((line) => {
      const t = line.trim();
      if (!t) return true;
      if (/\bMatch \*\*|\bStatus \*\*/.test(t)) return false; // decision line
      const bare = t.replace(/\[[^\]]*\]\([^)]*\)/g, "").replace(/\b\d{4}-\d{2}-\d{2}\b/g, "").replace(/[*·|]/g, "").trim();
      if (/\]\(https?:/.test(t) && bare.length < 40) return false; // posting links
      if (j.role && t.startsWith(j.role)) return false; // role · location line
      if (/^>\s*⚠️|Clear this first/i.test(t) && j.blocker) return false;
      if (/^\*\*[^*]+:\*\*/.test(t) && nextWords.size) {
        const w = words(t);
        const shared = [...nextWords].filter((x) => w.has(x)).length;
        if (/^\*\*(Next|Việc tiếp theo)/i.test(t) || shared / nextWords.size > 0.4) return false; // next step
      }
      return true;
    }).join("\n");
    const sections = rest.split(/^(?=## )/m).filter((sec) => {
      const links = (sec.match(/\]\((?:\.\.\/README|analysis|jd|notes|job)\.(?:md|yml)\)/g) || []).length;
      return links < 2; // the "Files" table
    });
    return (headBlock.trim() ? headBlock.trim() + "\n\n" : "") + sections.join("");
  }

  // The job description tab: "Job at a glance" (the agent's short facts) above
  // "Original job description" (the posting word for word), clearly apart. A
  // file from before the markers has neither part and is shown as it is.
  function jdTab(j, jd, text) {
    const warn = ((jd && jd.problems) || []).filter((p) => p.kind !== "legacy").map((p) => `<div class="callout warn"><b>Check:</b>${esc(p.message)}</div>`).join("");
    if (!jd || jd.kind !== "marked") {
      // Markers that do not pair up are a repair job, not an older file.
      const note = warn ? "" : `<div class="jd-note">Older format: this file has no marked original posting, so it may be a rewrite of the JD. New jobs keep the posting word for word.</div>`;
      return warn + doc(text, j.path) + note;
    }
    const glance = `<section class="jd-part jd-glance"><div class="jd-part-head"><h2>Job at a glance</h2><span class="jd-tag">Facts from the JD, written by your agent</span></div>${doc(jd.glance, j.path)}</section>`;
    const originals = jd.blocks.map((b, i) => `<section class="jd-part jd-original">
        <div class="jd-part-head"><h2>${i ? esc("Also on: " + (b.label || "another copy")) : "Original job description"}</h2><span class="jd-tag">Word for word</span></div>
        ${b.source ? `<div class="jd-source">${doc("**Source:** " + b.source, j.path)}</div>` : ""}
        <div class="jd-text">${doc(b.text, j.path)}</div></section>`).join("");
    return warn + glance + originals;
  }

  async function job(id, tab) {
    const j = byId(id);
    if (!j) return page(`<a href="#/jobs">Jobs</a>`, "Job not found", esc(id), "");
    const data = state.jobCache[id] || (state.jobCache[id] = await api("/api/job/" + encodeURIComponent(id)));
    const t = data.texts;
    const hasOffer = t["offer.md"] || ["Offer", "Accepted", "Declined"].includes(j.label);
    const filled = (k, file) => (k === "cv" ? data.cv.length : k === "messages" ? data.messages.length + data.files.length : k === "data" ? true : !!t[file]);
    const tabs = state.data.job_tabs.filter((x) => x.key !== "offer" || hasOffer);
    const current = tabs.find((x) => x.key === (tab || "")) || tabs[0];
    const prompts = {
      jd: `save the job description for ${j.id}`,
      analysis: `analyze ${j.id} again`,
      study: `write the study guide for ${j.id}`,
      interview: `prepare me for the interview for ${j.id}`,
      offer: `review the offer for ${j.id}`,
      notes: `add a note to ${j.id}: …`,
      messages: `draft a reply to the recruiter for ${j.id}`,
      "": `analyze ${j.id}`,
    };
    let content;
    if (current.key === "cv") {
      content = await cvTab(j, data);
    } else if (current.key === "messages") {
      // Anything that is not a readable message (a PDF, an image) stays a file.
      const shown = new Set(data.thread.map((m) => m.path));
      const others = [...data.messages.filter((p) => !shown.has(p)), ...data.files];
      content = chat(j, data) + (others.length ? section("Files", fileList(j, others), plural(others.length, "file")) : "") || ask(prompts.messages);
    } else if (current.key === "data") {
      const rank = (k) => (DATA_ORDER.indexOf(k) + 1) || DATA_ORDER.length + 1;
      const rows = Object.entries(data.data || {}).sort(([a], [b]) => rank(a) - rank(b)).map(([k, v]) => `<tr><th>${esc(k)}</th><td>${esc(Array.isArray(v) ? v.join("\n") : v ?? "null").replace(/\n/g, "<br />")}</td></tr>`).join("");
      content = `<div class="doc"><div class="table-wrap"><table class="facts"><tbody>${rows}</tbody></table></div></div>`;
    } else {
      let text = t[current.file];
      if (!text) content = ask(prompts[current.key] || `fill ${current.label} for ${j.id}`);
      else {
        if (current.key === "") text = overviewText(text, j);
        else text = text.replace(/^# .*\n/, "").replace(/^> \*\*Job ID:\*\*.*\n/m, "");
        content = (current.key === "jd" ? jdTab(j, data.jd, text) : doc(text, j.path)) + sharedTopics((data.topics && data.topics[current.key]) || []);
      }
    }

    const n = nextOf(j);
    const applyUrl = j.apply_url || (/^https?:/.test(j.source || "") ? j.source : null);
    const postingUrl = /^https?:/.test(j.source || "") && j.source !== applyUrl ? j.source : null;
    const actions = [
      postingUrl ? ext(postingUrl, "Posting") : "",
      applyUrl ? ext(applyUrl, isOpen(j) && ["Analyzed", "Following"].includes(j.label) ? "Apply" : "Apply page", `btn ${isOpen(j) && ["Analyzed", "Following"].includes(j.label) ? "primary" : ""}`) : "",
    ].join("");
    const where = [companyLink(j), esc(j.location && j.location !== "unknown" ? j.location : ""), esc(j.work_mode && j.work_mode !== "unknown" ? j.work_mode : "")].filter(Boolean).join(" · ");

    const status = `<div class="card job-status">
        ${stepper(j)}
        <div class="verdict">
          <div class="verdict-item"><div class="label">Recommendation</div>${recPill(j.recommendation) || `<span class="muted">—</span>`}</div>
          <div class="verdict-item"><div class="label">Overall Match${j.match_band ? " · " + j.match_band : ""}</div>${score(j.match_score)}</div>
          <div class="verdict-item"><div class="label">Career Acceleration${j.career_band ? " · " + j.career_band : ""}</div>${score(j.career_score)}</div>
          ${j.role_mix && j.role_mix !== "unknown" ? `<div class="verdict-item"><div class="label">Role mix</div><div class="num-text">${esc(j.role_mix)}</div></div>` : ""}
        </div>
      </div>
      ${n ? `<div class="callout ${n.blocker ? "warn" : ""}"><b>${n.blocker ? "Clear this first:" : "Next:"}</b>${esc(n.text)}</div>` : ""}`;

    const facts = [
      ["Location", j.location], ["Work mode", j.work_mode], ["Seniority", j.seniority], ["Pay", j.salary_range],
      ["Contact", [j.contact_person, j.contact_channel].filter(Boolean).join(" · ")],
      ["Analyzed", fmtDate(j.parsed_at)], ["Applied", j.applied_on], ["Status changed", fmtDate(j.status_changed_at)], ["Checked", fmtDate(j.last_checked_at)],
    ].filter(([, v]) => v && v !== "unknown").map(([k, v]) => `<dt>${k}</dt><dd>${esc(v)}</dd>`).join("");
    const urls = [...new Set([j.apply_url, j.source, ...(j.source_urls || [])].filter((u) => /^https?:/.test(u || "")))];
    const linkRows = urls.map((u) => `<a class="side-link" href="${esc(u)}" target="_blank" rel="noopener noreferrer"><span>${u === j.apply_url ? "Apply page" : u === j.source ? "Posting" : "Also on"}</span><span class="muted">${esc(host(u))} ↗</span></a>`).join("");
    const side = `<aside class="side">
        <div class="card"><div class="card-head"><span class="card-title">Details</span></div><div class="card-body"><dl>${facts}</dl></div></div>
        ${linkRows ? `<div class="card"><div class="card-head"><span class="card-title">Links</span></div><div class="card-body">${linkRows}</div></div>` : ""}
        ${(j.domains || []).length ? `<div class="card"><div class="card-head"><span class="card-title">Domains</span></div><div class="card-body"><div class="tags">${j.domains.map((x) => `<span class="tag">${esc(x)}</span>`).join("")}</div></div></div>` : ""}
      </aside>`;

    const tabBar = subTabs(tabs.map((x) => [x.key, x.label, !filled(x.key, x.file)]), current.key, `#/job/${j.id}`);
    const body = `${status}${tabBar}<div class="layout-2"><div class="tab-body">${content}</div>${side}</div>`;
    return page(`<a href="#/jobs">Jobs</a> / ${j.id}`, esc(j.role || j.id), where, body, actions);
  }

  // --- CV: preview, PDF, export ---------------------------------------------

  // A frame address that changes only with the file's content, so a refresh
  // reloads the frame when there is something new to show. Reads the whole
  // response: an unread one is cancelled by the browser.
  async function versioned(url, res) {
    let hash = 0;
    for (const byte of new Uint8Array(await res.arrayBuffer())) hash = (Math.imul(hash, 31) + byte) >>> 0;
    return `${url}?v=${hash.toString(36)}`;
  }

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
    if (!cvMd && !pdfs.length) return ask(`write the CV for ${j.id}`);
    if (view === "pdf" && pdfs.length) {
      const url = "/files/" + encodeURI(pdf || pdfs[0]);
      return bar + `<iframe class="pdf" src="${await versioned(url, await fetch(url))}" title="CV PDF"></iframe>`;
    }
    const text = cvMd ? (await api("/api/text/" + encodeURI(cvMd))).text : "";
    if (view === "markdown") return bar + doc(text, j.path + "/cv");
    // The exact template, paginated like the PDF; plain Markdown when the PDF tools are missing.
    const url = "/cv-preview/" + encodeURIComponent(j.id);
    const probe = cvMd ? await fetch(url) : null;
    if (probe && probe.ok) {
      return bar + `<iframe class="cv-frame" sandbox="allow-scripts" src="${await versioned(url, probe)}" title="CV preview"></iframe>`;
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

  // --- profile: overview, work history, preferences, files ---------------------

  function monthsOf(from, to) {
    const parse = (v) => (/^\d{4}-\d{2}/.test(String(v || "")) ? Number(String(v).slice(0, 4)) * 12 + Number(String(v).slice(5, 7)) - 1 : null);
    const a = parse(from);
    const now = new Date();
    const b = parse(to) ?? (a !== null ? now.getFullYear() * 12 + now.getMonth() : null);
    return a === null || b === null || b < a ? 0 : b - a + 1;
  }
  function duration(n) {
    const y = Math.floor(n / 12);
    const m = n % 12;
    return [y ? `${y} yr${y > 1 ? "s" : ""}` : "", m ? `${m} mo` : ""].filter(Boolean).join(" ");
  }
  const titlesOf = (e) => (Array.isArray(e.titles) ? e.titles.join(" · ") : e.titles || "");
  const verified = (e) => String(e.verified).toLowerCase() === "true";

  function timeline(employers) {
    return `<ol class="timeline">${employers.map((e) => `<li><a href="#/profile/history/${encodeURIComponent(e._file)}">
        <div class="tl-when">${esc(e.start || "?")} – ${esc(e.end || "now")}<span>${duration(monthsOf(e.start, e.end))}</span></div>
        <div class="tl-what"><div class="li-title">${esc(e.company || e._file)}</div><div class="li-sub">${esc(titlesOf(e))}</div></div>
        <span class="pill"><span class="dot c-${verified(e) ? "accepted" : "rejected"}"></span>${verified(e) ? "Verified" : "Not verified"}</span></a></li>`).join("")}</ol>`;
  }

  async function profile(tab, rest) {
    const d = state.data;
    if (tab === "history" && rest) return employer(rest);
    const tabs = [["", "Overview"], ["history", "Work history"], ["preferences", "Preferences"], ["files", "Files"]];
    const current = tabs.some(([k]) => k === (tab || "")) ? tab || "" : "";
    const files = d.profile_files.reduce((n, g) => n + g.files.length, 0);
    let body;
    if (current === "history") {
      const notes = d.history_notes.map((n) => `<a class="list-item" href="#/doc/${encodeURI("profile/work-history/" + n)}"><span class="file-icon">MD</span><div class="grow"><div class="li-title">${esc(n)}</div></div></a>`).join("");
      body = section("Employers", d.employers.length ? `<div class="card">${timeline(d.employers)}</div>` : ask("build my work history from my CV"), "newest first · the only evidence for scores and CVs")
        + (notes ? section("Notes", `<div class="card list">${notes}</div>`, "files starting with _ are notes, not employers") : "");
    } else if (current === "preferences") {
      const text = (await api("/api/text/profile/career-profile.md").catch(() => ({ text: "" }))).text;
      body = text ? `<div class="card pad">${doc(text.replace(/^# .*\n/m, ""), "profile")}</div>` : ask("set me up");
    } else if (current === "files") {
      body = d.profile_files.length ? d.profile_files.map((g) => section(g.folder ? esc(g.folder) + "/" : "Other files", `<div class="card list">${g.files.map((p) => {
        const name = p.split("/").slice(g.folder ? 2 : 1).join("/");
        return `<a class="list-item" href="${linkFor(p)}"><span class="file-icon">${(p.split(".").pop() || "").slice(0, 4).toUpperCase()}</span><div class="grow"><div class="li-title">${esc(name)}</div></div></a>`;
      }).join("")}</div>`, plural(g.files.length, "file"))).join("") : empty("No other files in <code>profile/</code>.");
    } else {
      const p = d.profile || {};
      const total = d.employers.reduce((n, e) => n + monthsOf(e.start, e.end), 0);
      const checked = d.employers.filter(verified).length;
      const facts = [["Name", d.name], ["Location", p.location], ["Language", p.language], ["Timezone", p.timezone], ["Currency", p.currency], ["Evidence window", p.evidence_window_months ? p.evidence_window_months + " months" : ""]]
        .filter(([, v]) => v && !String(v).includes("<")).map(([k, v]) => `<dt>${k}</dt><dd>${esc(v)}</dd>`).join("");
      const mix = d.role_mix.length ? `<div class="mix">${d.role_mix.map((r) => `<div class="mix-row"><span>${esc(r.dimension)}</span><div class="bar"><i style="width:${r.target}%"></i></div><b>${r.target}%</b></div>`).join("")}</div>` : `<span class="muted">Not set.</span>`;
      body = `<div class="grid cols-2">
          ${section("You", `<div class="card pad"><dl class="dl">${facts}</dl></div>`, "", `<a class="link" href="#/profile/preferences">Preferences →</a>`)}
          ${section("Targets", `<div class="card pad"><div class="tags">${d.targets.map((t) => `<span class="tag">${esc(t)}</span>`).join("") || `<span class="muted">No target roles yet.</span>`}</div><div class="sub-title">Role mix</div>${mix}</div>`)}
        </div>
        ${section("Experience", d.employers.length ? `<div class="card">${timeline(d.employers)}</div>` : ask("build my work history from my CV"), `${duration(total)} across ${plural(d.employers.length, "employer")} · ${checked === d.employers.length ? "all verified" : `${checked} of ${d.employers.length} verified`}`, `<a class="link" href="#/profile/history">Work history →</a>`)}
        ${files ? section("Files", `<div class="card list">${d.profile_files.map((g) => `<a class="list-item" href="#/profile/files"><span class="file-icon">DIR</span><div class="grow"><div class="li-title">${esc(g.folder ? g.folder + "/" : "profile/")}</div></div><span class="muted">${plural(g.files.length, "file")}</span></a>`).join("")}</div>`, "kept in profile/") : ""}`;
    }
    const subtitle = current === "preferences" ? "What you want: targets, role mix, preferences, scoring rules · <code>profile/career-profile.md</code>"
      : current === "history" ? "One file per employer in <code>profile/work-history/</code>"
      : current === "files" ? "Everything else you keep in <code>profile/</code>"
      : "Who you are and what you are looking for";
    return page("", "Profile", subtitle, subTabs(tabs.map(([k, n]) => [k, n]), current, "#/profile") + `<div class="tab-body">${body}</div>`);
  }

  async function employer(file) {
    const e = state.data.employers.find((x) => x._file === file);
    const text = (await api("/api/text/" + encodeURI("profile/work-history/" + file))).text;
    const crumbs = `<a href="#/profile">Profile</a> / <a href="#/profile/history">Work history</a>`;
    if (!e) return page(crumbs, esc(file), "", `<div class="card pad">${doc(text, "profile/work-history")}</div>`);
    const skip = new Set(["_file", "company", "slug"]);
    const rows = Object.entries(e).filter(([k, v]) => !skip.has(k) && v !== null && v !== "" && !(Array.isArray(v) && !v.length))
      .map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(Array.isArray(v) ? v.join(", ") : v)}</dd>`).join("");
    const side = `<aside class="side"><div class="card"><div class="card-head"><span class="card-title">Details</span></div><div class="card-body"><dl>${rows}<dt>Duration</dt><dd>${duration(monthsOf(e.start, e.end))}</dd></dl></div></div></aside>`;
    const body = `<div class="layout-2"><div class="card pad">${doc(text.replace(/^---\n[\s\S]*?\n---\n/, "").replace(/^# .*$/m, ""), "profile/work-history")}</div>${side}</div>`;
    return page(crumbs, esc(e.company || file), esc(titlesOf(e)), body);
  }

  // --- companies, reports, documents ---------------------------------------------

  const COMPANY_COLS = "grid-template-columns: minmax(0,1fr) 70px 70px 130px 120px 90px";

  function companies() {
    const d = state.data;
    const q = state.companiesFilter.trim().toLowerCase();
    const rows = d.companies.map((c) => {
      const mine = d.jobs.filter((j) => j.company_slug === c.slug).sort((a, b) => b.id.localeCompare(a.id));
      const best = mine.reduce((m, j) => (typeof j.match_score === "number" && j.match_score > m ? j.match_score : m), -1);
      return { c, mine, open: mine.filter(isOpen).length, best, last: mine[0] };
    }).filter((r) => (!q || r.c.name.toLowerCase().includes(q)) && (state.companiesView === "all" || (state.companiesView === "open" ? r.open : !r.mine.length)));
    rows.sort((a, b) => b.open - a.open || String(b.last ? b.last.month : "").localeCompare(String(a.last ? a.last.month : "")) || a.c.name.localeCompare(b.c.name));
    const all = d.companies.length;
    const withOpen = d.companies.filter((c) => d.jobs.some((j) => j.company_slug === c.slug && isOpen(j))).length;
    const noJobs = d.companies.filter((c) => !d.jobs.some((j) => j.company_slug === c.slug)).length;
    const chip = (key, name, n) => `<button type="button" class="chip ${state.companiesView === key ? "on" : ""}" data-companies="${key}">${name} <span class="n">${n}</span></button>`;
    const toolbar = `<div class="toolbar">${chip("all", "All", all)}${chip("open", "With open jobs", withOpen)}${noJobs ? chip("none", "No jobs yet", noJobs) : ""}<span class="grow"></span><input class="filter" id="companies-filter" type="search" placeholder="Filter companies…" value="${esc(state.companiesFilter)}" /></div>`;
    const head = `<div class="row row-head" style="${COMPANY_COLS}"><span>Company</span><span>Jobs</span><span>Open</span><span>Latest status</span><span>Best match</span><span>Last job</span></div>`;
    const list = rows.map(({ c, mine, open, best, last }) => `<a class="row" style="${COMPANY_COLS}" href="#/company/${c.slug}"><div class="main-cell"><div class="role">${esc(c.name)}</div><div class="sub">${last ? esc(last.role || "") : "No job yet"}</div></div>
        <span class="num-text">${mine.length}</span><span class="num-text">${open || `<span class="muted">0</span>`}</span><div>${last ? statusPill(last) : ""}</div><div>${best >= 0 ? score(best) : `<span class="muted">—</span>`}</div><span class="muted num-text">${last ? esc(last.month || "") : ""}</span></a>`).join("");
    return page("", "Companies", `${plural(all, "company", "companies")} · ${withOpen} with open jobs`, toolbar + `<div class="card table">${head}${list || empty("No companies match.")}</div>`);
  }

  async function company(slug) {
    const d = state.data;
    const c = d.companies.find((x) => x.slug === slug);
    if (!c) return page(`<a href="#/companies">Companies</a>`, "Company not found", esc(slug), "");
    const text = (await api("/api/text/" + encodeURI(c.path))).text;
    const mine = d.jobs.filter((j) => j.company_slug === slug).sort((a, b) => b.id.localeCompare(a.id));
    const open = mine.filter(isOpen).length;
    // The page title is the company name: drop the profile's own H1 and front matter.
    const body_ = text.replace(/^---\n[\s\S]*?\n---\n/, "").replace(/^# .*\n/m, "");
    const jobsCard = `<div class="card"><div class="card-head"><span class="card-title">Jobs here</span><span class="muted">${mine.length}</span></div>
      <div class="list">${mine.map((j) => `<a class="list-item" href="#/job/${j.id}"><div class="grow"><div class="li-title">${esc(j.role || "")}</div><div class="li-sub">${j.id} · ${esc(j.month || "")}${typeof j.match_score === "number" ? ` · Match ${j.match_score}` : ""}</div></div>${statusPill(j)}</a>`).join("") || empty("No job yet.")}</div></div>`;
    const body = `<div class="layout-2"><div class="card pad">${doc(body_, "jobs/" + slug)}</div><aside class="side">${jobsCard}</aside></div>`;
    return page(`<a href="#/companies">Companies</a>`, esc(c.name), `${plural(mine.length, "job")}${open ? ` · ${open} open` : ""}`, body);
  }

  function reports() {
    const d = state.data;
    const kinds = [
      ["comparison", "Comparisons", "Several jobs side by side, ranked, with one recommendation."],
      ["activity", "Activity reports", "What you did in a period: jobs found, applications, contacts, results."],
      ["other", "Other", "Other documents about several jobs."],
    ];
    const body = d.reports.length ? kinds.map(([kind, name, meta]) => {
      const items = d.reports.filter((r) => (r.kind || "other") === kind);
      return items.length ? section(name, `<div class="card list">${items.map((r) => `<a class="list-item" href="#/doc/${encodeURI("reports/" + r.file)}"><span class="date">${esc(r.date || "")}</span><div class="grow"><div class="li-title">${esc(r.title)}</div></div></a>`).join("")}</div>`, meta) : "";
    }).join("") : ask("compare JOB-… and JOB-…");
    return page("", "Reports", "Documents about several jobs at once. A document about one job lives in its tabs; your own files live in Profile.", body);
  }

  async function documentView(path) {
    const res = await api("/api/text/" + encodeURI(path));
    const base = path.split("/").slice(0, -1).join("/");
    const isMd = /\.md$/i.test(path);
    const parts = path.split("/");
    const job = state.data.jobs.find((j) => path.startsWith(j.path + "/"));
    let crumbs;
    if (job) crumbs = `<a href="#/jobs">Jobs</a> / <a href="#/job/${job.id}">${job.id}</a> / <a href="#/job/${job.id}/messages">${esc(parts[parts.length - 2])}</a>`;
    else if (parts[0] === "profile") crumbs = `<a href="#/profile">Profile</a> / <a href="#/profile/files">Files</a>`;
    else if (parts[0] === "reports") crumbs = `<a href="#/reports">Reports</a>`;
    else if (parts[0] === "knowledge") crumbs = "Knowledge";
    else crumbs = parts.slice(0, -1).map((p, i) => `<a href="${linkFor(parts.slice(0, i + 1).join("/"))}">${esc(p)}</a>`).join(" / ");
    let title = parts[parts.length - 1];
    let text = res.text.replace(/^---\n[\s\S]*?\n---\n/, "");
    const h1 = isMd && text.match(/^# (.*)$/m);
    if (h1) { title = h1[1]; text = text.replace(/^# .*\n/m, ""); }
    // The page drops the front matter of a message or round record: say what it holds.
    let about = "";
    if (job && parts[parts.length - 2] === "messages") {
      const meta = res.meta || {};
      if (!h1 && meta.subject) title = meta.subject;
      about = [meta.date, meta.time, meta.channel, meta.contact || meta.from].filter(Boolean).map(esc).join(" · ");
    }
    const body = isMd ? doc(text, base) : `<div class="doc"><pre><code>${esc(text)}</code></pre></div>`;
    return page(crumbs, esc(title), `${about ? about + " · " : ""}<code>${esc(path)}</code>`, `<div class="card pad">${body}</div>`);
  }

  // --- router -----------------------------------------------------------------

  // `refresh` redraws only when the page changed: replacing the same page makes
  // the CV frames blink and lose their scroll position.
  async function route({ refresh = false } = {}) {
    if (!state.data) await load();
    const [rawPath, ...rawQuery] = location.hash.replace(/^#\/?/, "").split("?");
    const query = new URLSearchParams(rawQuery.join("?"));
    let hash = decodeURI(rawPath) || "dashboard";
    if (hash.startsWith("history")) hash = "profile/" + hash; // older links
    const [name, ...rest] = hash.split("/");
    const address = `${hash}?${query}`;
    // Arriving from a link: its filter and order apply, not what was typed before.
    if (name === "jobs" && state.lastHash !== address && (rest[0] || rawQuery.length)) {
      state.jobsFilter = "";
      if (["id", "match", "career"].includes(query.get("sort"))) state.sort = query.get("sort");
    }
    const section_ = { job: "jobs", company: "companies", doc: (rest[0] || "") === "reports" ? "reports" : rest[0] === "profile" ? "profile" : "" }[name] || name;
    document.querySelectorAll(".nav a").forEach((a) => a.classList.toggle("active", a.dataset.route === section_));
    let view;
    try {
      if (name === "dashboard") view = dashboard();
      else if (name === "jobs") view = jobs(rest[0], query);
      else if (name === "job") view = await job(rest[0], rest[1]);
      else if (name === "companies") view = companies();
      else if (name === "company") view = await company(rest[0]);
      else if (name === "profile") view = await profile(rest[0], rest.slice(1).join("/"));
      else if (name === "reports") view = reports();
      else if (name === "doc") view = await documentView(rest.join("/"));
      else view = dashboard();
    } catch (error) {
      view = page("", "Something went wrong", esc(error.message), "");
    }
    const drawn = JSON.stringify(view);
    if (refresh && drawn === state.drawn) return;
    state.drawn = drawn;
    drawHead(view.head);
    document.getElementById("statusbar").innerHTML = statusbar();
    main.innerHTML = view.html;
    fitBars();
    if (state.lastHash !== address) main.scrollTop = 0;
    state.lastHash = address;
    state.focus = -1;
    for (const [id, key] of [["jobs-filter", "jobsFilter"], ["companies-filter", "companiesFilter"]]) {
      const filter = document.getElementById(id);
      if (!filter) continue;
      filter.addEventListener("input", () => {
        state[key] = filter.value;
        const pos = filter.selectionStart;
        route().then(() => {
          const f = document.getElementById(id);
          f.focus();
          f.setSelectionRange(pos, pos);
        });
      });
    }
    main.querySelectorAll("[data-cv-view]").forEach((b) => b.addEventListener("click", () => {
      state.cvView = b.dataset.cvView;
      route();
    }));
    main.querySelectorAll("[data-fold]").forEach((b) => b.addEventListener("click", () => {
      state.unfolded[b.dataset.fold] = !state.unfolded[b.dataset.fold];
      route();
    }));
    main.querySelectorAll("[data-contact]").forEach((b) => b.addEventListener("click", () => {
      state.contact[b.dataset.job] = b.dataset.contact;
      route();
    }));
    main.querySelectorAll("[data-companies]").forEach((b) => b.addEventListener("click", () => {
      state.companiesView = b.dataset.companies;
      route();
    }));
    main.querySelectorAll("details[data-key]").forEach((d) => d.addEventListener("toggle", () => {
      state.open[d.open ? "add" : "delete"](d.dataset.key);
    }));
    main.querySelectorAll("[data-fold-all]").forEach((b) => b.addEventListener("click", () => {
      main.querySelectorAll("details.bubble").forEach((d) => (d.open = b.dataset.foldAll === "open"));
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

  // Sidebar: full, or only icons. The choice is kept for the next visit.
  const app = document.getElementById("app");
  const sideToggle = document.getElementById("sidebar-toggle");
  function setSidebar(collapsed, keep = true) {
    app.classList.toggle("collapsed", collapsed);
    sideToggle.setAttribute("aria-expanded", String(!collapsed));
    sideToggle.title = collapsed ? "Expand sidebar ([)" : "Collapse sidebar ([)";
    if (keep) try { localStorage.setItem("ci-sidebar", collapsed ? "collapsed" : "full"); } catch (e) { /* private mode */ }
    fitBars();
  }
  sideToggle.addEventListener("click", () => setSidebar(!app.classList.contains("collapsed")));
  try { setSidebar(localStorage.getItem("ci-sidebar") === "collapsed", false); } catch (e) { /* ignore */ }
  window.addEventListener("resize", fitBars);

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
    const go = { d: "#/dashboard", j: "#/jobs", c: "#/companies", p: "#/profile", h: "#/profile/history", r: "#/reports" };
    if (lastKey === "g" && go[e.key]) {
      location.hash = go[e.key];
      lastKey = "";
      return;
    }
    lastKey = e.key;
    if (e.key === "/") { e.preventDefault(); openPalette(); }
    else if (e.key === "[") setSidebar(!app.classList.contains("collapsed"));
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
  window.addEventListener("focus", () => load().then(() => route({ refresh: true })).catch(() => {}));
  window.addEventListener("hashchange", () => route());
  route().catch((error) => (main.innerHTML = `<div class="page"><h1 class="title">Cannot load the workspace</h1><p class="muted">${esc(error.message)}</p></div>`));
})();
