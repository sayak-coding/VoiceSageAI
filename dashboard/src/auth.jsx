import React, { createContext, useContext, useEffect, useRef, useState } from "react";
import { downloadCsv } from "./api.js";
import { Icon, Logo } from "./icons.jsx";
import { store, useRange, useTheme } from "./state.jsx";

export const Me = createContext({ scopes: [], role: "open" });
export const useMe = () => useContext(Me);
export const can = (me, scope) => me.scopes.includes(scope);

export function ThemeButton({ className = "" }) {
  const { theme, toggle } = useTheme();
  return (
    <button className={`btn icon ${className}`} onClick={toggle} aria-label={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"} title={theme === "dark" ? "Light mode" : "Dark mode"}>
      <Icon name={theme === "dark" ? "sun" : "moon"} />
    </button>
  );
}

const LINES = ["Hear every customer.", "Find what to fix first.", "See the revenue at risk.", "Know who owns the fix."];

function useTyped(lines) {
  const [text, setText] = useState("");
  useEffect(() => {
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) { setText(lines[0]); return undefined; }
    let li = 0, ci = 0, del = false, t;
    const step = () => {
      const line = lines[li];
      ci += del ? -1 : 1;
      setText(line.slice(0, ci));
      let wait = del ? 28 : 55;
      if (!del && ci === line.length) { del = true; wait = 1500; }
      else if (del && ci === 0) { del = false; li = (li + 1) % lines.length; wait = 350; }
      t = setTimeout(step, wait);
    };
    t = setTimeout(step, 400);
    return () => clearTimeout(t);
  }, [lines]);
  return text;
}

export function Login({ onSubmit, error, busy, attempt, sso = false }) {
  const [user, setUser] = useState(() => store.get("vs_user") || "");
  const [pw, setPw] = useState("");
  const [show, setShow] = useState(false);
  const [remember, setRemember] = useState(() => !!store.get("vs_user"));
  const [caps, setCaps] = useState(false);
  const [shake, setShake] = useState(false);
  const card = useRef(null);
  const typed = useTyped(LINES);

  useEffect(() => { if (error) { setShake(true); const t = setTimeout(() => setShake(false), 500); return () => clearTimeout(t); } return undefined; }, [error, attempt]);

  const move = (e) => {
    const r = card.current?.getBoundingClientRect();
    if (r) { card.current.style.setProperty("--mx", `${e.clientX - r.left}px`); card.current.style.setProperty("--my", `${e.clientY - r.top}px`); }
    const x = (e.clientX / window.innerWidth - 0.5) * 2, y = (e.clientY / window.innerHeight - 0.5) * 2;
    document.documentElement.style.setProperty("--px", x.toFixed(3));
    document.documentElement.style.setProperty("--py", y.toFixed(3));
  };
  const submit = (e) => {
    e.preventDefault();
    if (remember) store.set("vs_user", user.trim()); else store.set("vs_user", "");
    onSubmit(user.trim(), pw);
  };

  return (
    <div className="login" onMouseMove={move}>
      <ThemeButton className="themebtn" />
      <section className="hero">
        <div className="brand"><span className="logo"><Logo /></span><span>VoiceSageAI<small>Customer Voice Intelligence</small></span></div>
        <h1>Turn customer words into <em>decisions</em> that pay back.</h1>
        <div className="typed" aria-live="off">{typed}</div>
        <svg className="wave" viewBox="0 0 560 120" aria-hidden="true">
          <defs><linearGradient id="wv" x1="0" x2="1"><stop offset="0" stopColor="#6366f1" /><stop offset="0.55" stopColor="#a855f7" /><stop offset="1" stopColor="#06b6d4" /></linearGradient></defs>
          <path d="M0 70 C40 70 50 20 90 20 S140 100 180 100 S230 30 270 30 S330 90 370 80 S430 10 470 40 S530 80 560 60" fill="none" stroke="url(#wv)" strokeWidth="5" strokeLinecap="round" />
        </svg>
        <div className="chips"><span className="glass">English · Hinglish · Hindi</span><span className="glass">Revenue at risk</span><span className="glass">Department issue tracking</span></div>
      </section>
      <section className="login-side">
        <div ref={card} className={`login-card glass ${shake ? "shake" : ""}`}>
          <h2>Welcome back</h2>
          <p className="note">Sign in with your user name and password.</p>
          <form onSubmit={submit} noValidate>
            <div className="float">
              <input id="u" type="text" autoComplete="username" autoFocus placeholder=" " value={user} onChange={(e) => setUser(e.target.value)} />
              <label htmlFor="u">User name</label>
            </div>
            <div className="float">
              <input id="p" type={show ? "text" : "password"} autoComplete="current-password" placeholder=" " value={pw} onChange={(e) => setPw(e.target.value)}
                     onKeyUp={(e) => setCaps(e.getModifierState?.("CapsLock") ?? false)} onBlur={() => setCaps(false)} style={{ paddingRight: 52 }} />
              <label htmlFor="p">Password</label>
              <button type="button" className="btn icon eye" onClick={() => setShow((s) => !s)} aria-label={show ? "Hide password" : "Show password"}><Icon name={show ? "eyeoff" : "eye"} /></button>
            </div>
            {caps && <div className="caps" role="status">Caps Lock is on</div>}
            <label className="hint"><input type="checkbox" checked={remember} onChange={(e) => setRemember(e.target.checked)} /> Remember my user name on this device</label>
            {error && <p className="err" role="alert" style={{ margin: 0 }}>{error}</p>}
            <button className="btn primary" type="submit" disabled={busy || !user.trim() || !pw} style={{ justifyContent: "center", padding: "12px 16px", fontSize: "1rem" }}>
              {busy ? <><span className="spin" /> Signing in…</> : "Sign in"}
            </button>
            {sso && <a className="btn" href="/api/v1/sso/login" style={{ justifyContent: "center", padding: "12px 16px", fontSize: "1rem" }}>Sign in with single sign-on</a>}
            <div className="hint"><Icon name="shield" size={16} /> Sessions last 8 hours. Five wrong passwords lock the account for 15 minutes.</div>
          </form>
        </div>
      </section>
    </div>
  );
}

/** A download button that appears only for roles allowed to export. It exports the data for the chosen date range. */
export function Download({ table, label = "Download CSV" }) {
  const me = useMe();
  const range = useRange();
  const [err, setErr] = useState("");
  if (!can(me, "export")) return null;
  return (
    <span>
      <button className="btn" onClick={() => downloadCsv(table, range ? { from: range.from, to: range.to } : {}).catch((e) => setErr(e.message))}><Icon name="download" /> {label}</button>
      {err && <span className="err"> {err}</span>}
    </span>
  );
}
