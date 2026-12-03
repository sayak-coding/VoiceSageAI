import React, { Suspense, lazy, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ApiError, get, getDataset, getKey, login, logout, setDataset, setKey } from "./api.js";
import { Login, Me, ThemeButton, can } from "./auth.jsx";
import { Skeleton } from "./components.jsx";
import { applyDataset } from "./format.js";
import { Icon, Logo } from "./icons.jsx";
import RangeBar from "./RangeBar.jsx";
import { DataControls, useDataStatus } from "./refresh.jsx";
import { DimsCtx, RangeProvider, VersionCtx } from "./state.jsx";

const Overview = lazy(() => import("./pages/Overview.jsx"));
const Kpis = lazy(() => import("./pages/Kpis.jsx"));
const Themes = lazy(() => import("./pages/Themes.jsx"));
const Ask = lazy(() => import("./pages/Ask.jsx"));
const Decisions = lazy(() => import("./pages/Decisions.jsx"));
const Priorities = lazy(() => import("./pages/Priorities.jsx"));
const Alerts = lazy(() => import("./pages/Alerts.jsx"));
const Issues = lazy(() => import("./pages/Issues.jsx"));
const Segments = lazy(() => import("./pages/Segments.jsx"));
const Voices = lazy(() => import("./pages/Voices.jsx"));
const Users = lazy(() => import("./pages/Users.jsx"));
const Health = lazy(() => import("./pages/Health.jsx"));

// id, label, icon, scope needed, section, uses the date range, title/subtitle
const PAGES = [
  { id: "overview", label: "Overview", icon: "overview", scope: "metrics", section: "Insights", ranged: true, C: Overview, sub: "How customers feel, what it costs and what needs attention" },
  { id: "ask", label: "Ask", icon: "ask", scope: "metrics", section: "Insights", ranged: false, C: Ask, sub: "Ask a question in plain English" },
  { id: "kpis", label: "KPIs", icon: "kpis", scope: "company", section: "Insights", ranged: true, monthly: true, C: Kpis, sub: "Business KPIs from the semantic layer" },
  { id: "themes", label: "Themes", icon: "themes", scope: "metrics", section: "Insights", ranged: true, monthly: true, C: Themes, sub: "What customers talk about, and how it moves" },
  { id: "priorities", label: "Priorities", icon: "priorities", scope: "metrics", section: "Insights", ranged: true, C: Priorities, sub: "Which problem to fix first, and what it costs" },
  { id: "decisions", label: "Decisions", icon: "decisions", scope: "metrics", section: "Action", ranged: false, C: Decisions, sub: "What a fix would be worth, what is coming, and where the problem sits" },
  { id: "alerts", label: "Alerts", icon: "alerts", scope: "metrics", section: "Insights", ranged: true, C: Alerts, sub: "Issues that are surging faster than normal" },
  { id: "segments", label: "Segments", icon: "segments", scope: "company", section: "Insights", ranged: true, C: Segments, sub: "Who your customers are and who is exposed" },
  { id: "voices", label: "Voices", icon: "voices", scope: "text", section: "Insights", ranged: true, C: Voices, sub: "What customers actually wrote" },
  { id: "issues", label: "Issues", icon: "issues", scope: "metrics", section: "Action", ranged: true, C: Issues, sub: "Owners, actions and resolution status" },
  { id: "users", label: "Users", icon: "users", scope: "users", section: "Administration", C: Users, sub: "Create accounts and assign roles and departments" },
  { id: "health", label: "Health", icon: "health", scope: "admin", section: "Administration", C: Health, sub: "Pipeline, data and model checks, and the access log" },
];

// Single sign-on comes back to "/#sso_token=..." (or "#sso_error=..."). The fragment never reaches a server; take it and clear it.
const SSO_ERROR = (() => {
  const h = location.hash;
  let err = "";
  if (h.startsWith("#sso_token=")) setKey(decodeURIComponent(h.slice(11)));
  else if (h.startsWith("#sso_error=")) err = decodeURIComponent(h.slice(11));
  else return "";
  history.replaceState(null, "", location.pathname + location.search);
  return err;
})();

export default function App() {
  const [health, setHealth] = useState(null);
  const [me, setMe] = useState(null);
  const [dims, setDims] = useState(null);
  const [ds, setDs] = useState(null);  // { default, datasets, current }: which datasets exist and the one being shown
  const [loginError, setLoginError] = useState(SSO_ERROR);
  const [attempt, setAttempt] = useState(0);
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState(false);
  const [tab, setTab] = useState(() => location.hash.slice(1) || "overview");

  // Ask for everything the first screen needs at once (the answers are shared, so nothing is fetched twice).
  useEffect(() => {
    get("/dimensions").catch(() => {});
    get("/health").then(setHealth).catch(() => setHealth({ status: "down", auth: "open", tables_missing: [] }));
    // the lazily loaded page code is fetched while the first screen is being drawn
    const idle = window.requestIdleCallback || ((f) => setTimeout(f, 800));
    idle(() => { [import("./pages/Kpis.jsx"), import("./pages/Themes.jsx"), import("./pages/Priorities.jsx"), import("./pages/Alerts.jsx"), import("./pages/Segments.jsx"), import("./pages/Voices.jsx"), import("./pages/Issues.jsx")].forEach((p) => p.catch(() => {})); });
  }, []);

  const loadMe = useCallback((hadToken) => get("/me").then((m) => { setMe(m); setLoginError(""); }).catch((e) => {
    if (e instanceof ApiError && e.status === 401) { setKey(""); setMe(null); setLoginError((prev) => (hadToken ? "Your session has ended. Please sign in again." : prev)); }
    else setMe({ scopes: [], role: "error" });
  }), []);
  useEffect(() => { loadMe(!!getKey()); }, [loadMe]);
  useEffect(() => {
    if (!me || me.role === "error") { setDs(null); setDims(null); return; }
    // the dataset decides the currency, so it is known before any page is drawn
    get("/datasets").then((r) => {
      const current = r.datasets.find((d) => d.id === (getDataset() || r.default)) ?? r.datasets[0];
      applyDataset(current);
      setDs({ default: r.default, datasets: r.datasets, current });
    }).catch(() => setDs({ default: "", datasets: [], current: null }));
    get("/dimensions").then(setDims).catch(() => setDims({ error: true }));
  }, [me]);
  const switchDataset = (id) => { setDataset(id === ds.default ? "" : id); location.reload(); };
  useEffect(() => { location.hash = tab; }, [tab]);

  // Data status: the stamp, the refresh button, and a reload of every page when new data is published.
  const { status, poll } = useDataStatus(!!me && me.role !== "error");
  const seenRun = useRef(null);
  useEffect(() => {
    if (!status) return;
    if (seenRun.current && seenRun.current !== status.run_id) {
      get("/dimensions").then(setDims).catch(() => {});
    }
    seenRun.current = status.run_id;
  }, [status]);

  const signIn = (user, pw) => {
    setBusy(true); setLoginError("");
    login(user, pw)
      .then((s) => { setKey(s.token); return loadMe(false); })
      .catch((e) => { setLoginError(e.status === 429 ? `Too many wrong passwords. Try again in ${Math.ceil((+e.retryAfter || 900) / 60)} minutes.` : e.status === 401 ? "Wrong user name or password." : e.message); setAttempt((a) => a + 1); })
      .finally(() => setBusy(false));
  };
  const signOut = () => { logout(); setKey(""); setMe(null); setDims(null); seenRun.current = null; };

  const visible = useMemo(() => (me ? PAGES.filter((p) => can(me, p.scope)) : []), [me]);
  const page = visible.find((p) => p.id === tab) ?? visible[0];

  const orbs = <div className="orbs" aria-hidden="true"><i /><i /><i /></div>;

  if (!health) return <>{orbs}<div style={{ padding: 40 }}><Skeleton rows={2} /></div></>;
  if (health.auth === "login" && !me) return <>{orbs}<Login onSubmit={signIn} error={loginError} busy={busy} attempt={attempt} sso={!!health.sso} /></>;
  if (!me || !dims || !ds) return <>{orbs}<div style={{ padding: 40 }}><Skeleton rows={3} /></div></>;
  if (dims.error || !page) return <>{orbs}<div className="card" style={{ margin: 40 }}><h2>Cannot show the dashboard</h2><p className="err">{health.status === "down" ? "The API is not reachable." : `Data incomplete: ${(health.tables_missing || []).join(", ") || "no pages are available for your role"}`}</p><button className="btn" onClick={signOut}>Sign out</button></div></>;

  const Page = page.C;
  const sections = [...new Set(visible.map((p) => p.section))];
  const go = (id) => { setTab(id); setOpen(false); window.scrollTo({ top: 0, behavior: "smooth" }); };
  const who = me.role === "open" ? "Local (open mode)" : me.role_label + (me.department ? ` · ${me.department}` : "");

  return (
    <Me.Provider value={me}>
      <DimsCtx.Provider value={dims}>
        <VersionCtx.Provider value={status?.run_id ?? null}>
        <RangeProvider min={dims.date_min} max={dims.date_max}>
          {orbs}
          <div className="app">
            <div className={`scrim ${open ? "open" : ""}`} onClick={() => setOpen(false)} />
            <aside className={`side glass ${open ? "open" : ""}`} aria-label="Main navigation">
              <div className="brand"><span className="logo"><Logo /></span><span>VoiceSageAI<small>{ds.current ? ds.current.label.split(": ")[1] ?? ds.current.label : "InsightRetail India"}</small></span></div>
              {ds.datasets.length > 1 && (
                <div className="dataset">
                  <label htmlFor="ds-pick">Dataset</label>
                  <select id="ds-pick" value={ds.current.id} onChange={(e) => switchDataset(e.target.value)}>
                    {ds.datasets.map((d) => <option key={d.id} value={d.id}>{d.kind === "real" ? "Real" : "Simulated"} · {d.label.split(": ")[1] ?? d.label}</option>)}
                  </select>
                  <p>{ds.current.description}</p>
                  {ds.current.attribution && <p className="attrib">{ds.current.attribution}</p>}
                </div>
              )}
              <nav className="nav">
                {sections.map((s) => (
                  <React.Fragment key={s}>
                    <h6>{s}</h6>
                    {visible.filter((p) => p.section === s).map((p) => (
                      <button key={p.id} aria-current={page.id === p.id ? "page" : undefined} onClick={() => go(p.id)}><Icon name={p.icon} />{p.label}</button>
                    ))}
                  </React.Fragment>
                ))}
              </nav>
              <div className="who">
                <b title={me.full_name}>{me.full_name || me.name}</b>
                <span>{who}</span>
                {me.role !== "open" && <div className="row"><button className="btn" onClick={signOut}><Icon name="logout" size={16} /> Sign out</button></div>}
              </div>
            </aside>
            <div className="main">
              <header className="topbar glass">
                <button className="btn icon menu-btn" onClick={() => setOpen(true)} aria-label="Open menu"><Icon name="menu" /></button>
                <div className="grow"><h1>{page.label}{ds.current?.kind === "real" && <span className="pill real" title={ds.current.attribution}>Real data</span>}</h1><div className="sub">{page.sub}{me.department ? ` · ${me.department} department` : ""}</div></div>
                <DataControls status={status} poll={poll} canRefresh={can(me, "admin")} />
                <ThemeButton />
              </header>
              {page.ranged && <div style={{ marginTop: 14 }}><RangeBar monthly={page.monthly} /></div>}
              <main className="content" key={page.id}>
                <Suspense fallback={<Skeleton rows={3} />}><Page goto={go} /></Suspense>
              </main>
            </div>
          </div>
        </RangeProvider>
        </VersionCtx.Provider>
      </DimsCtx.Provider>
    </Me.Provider>
  );
}
