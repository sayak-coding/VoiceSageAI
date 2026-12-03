import React, { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";

/* ---------------- light / dark theme ---------------- */
const ThemeCtx = createContext({ theme: "light", toggle: () => {} });
export const useTheme = () => useContext(ThemeCtx);
const store = {
  get: (k) => { try { return localStorage.getItem(k); } catch { return null; } },
  set: (k, v) => { try { localStorage.setItem(k, v); } catch { /* private mode */ } },
};
export { store };

export function ThemeProvider({ children }) {
  const [theme, setTheme] = useState(() => store.get("vs_theme") || (window.matchMedia?.("(prefers-color-scheme: dark)").matches ? "dark" : "light"));
  useEffect(() => { document.documentElement.dataset.theme = theme; store.set("vs_theme", theme); }, [theme]);
  const toggle = useCallback(() => setTheme((t) => (t === "dark" ? "light" : "dark")), []);
  return <ThemeCtx.Provider value={{ theme, toggle }}>{children}</ThemeCtx.Provider>;
}

/* ---------------- toasts ---------------- */
const ToastCtx = createContext(() => {});
export const useToast = () => useContext(ToastCtx);
export function ToastProvider({ children }) {
  const [items, setItems] = useState([]);
  const id = useRef(0);
  const push = useCallback((message, type = "ok") => {
    const n = ++id.current;
    setItems((x) => [...x, { n, message, type }]);
    setTimeout(() => setItems((x) => x.filter((t) => t.n !== n)), 4200);
  }, []);
  return (
    <ToastCtx.Provider value={push}>
      {children}
      <div className="toasts" role="status" aria-live="polite">
        {items.map((t) => <div key={t.n} className={`toast glass ${t.type === "error" ? "error" : ""}`}>{t.message}</div>)}
      </div>
    </ToastCtx.Provider>
  );
}

/* ---------------- date range ---------------- */
const iso = (d) => d.toISOString().slice(0, 10);
const parse = (s) => new Date(s + "T00:00:00Z");
const addDays = (d, n) => { const x = new Date(d); x.setUTCDate(x.getUTCDate() + n); return x; };
const addMonths = (d, n) => { const x = new Date(d); const day = x.getUTCDate(); x.setUTCDate(1); x.setUTCMonth(x.getUTCMonth() + n); const last = new Date(Date.UTC(x.getUTCFullYear(), x.getUTCMonth() + 1, 0)).getUTCDate(); x.setUTCDate(Math.min(day, last)); return x; };

export const PRESETS = [
  { id: "30d", label: "Last 30 days" },
  { id: "6m", label: "Last 6 months" },
  { id: "1y", label: "Last 1 year" },
  { id: "all", label: "All time" },
  { id: "custom", label: "Custom" },
];

/** Presets are relative to the newest data (the data is historic), not to today's date. */
export function resolveRange(preset, custom, min, max) {
  const end = parse(max);
  const clamp = (d) => (iso(d) < min ? parse(min) : d);
  if (preset === "30d") return { from: iso(clamp(addDays(end, -29))), to: max };
  if (preset === "6m") return { from: iso(clamp(addDays(addMonths(end, -6), 1))), to: max };
  if (preset === "1y") return { from: iso(clamp(addDays(addMonths(end, -12), 1))), to: max };
  if (preset === "custom" && custom?.from && custom?.to) return { from: custom.from, to: custom.to };
  return { from: min, to: max };
}

const RangeCtx = createContext(null);
export const useRange = () => useContext(RangeCtx);

export function RangeProvider({ min, max, children }) {
  const [preset, setPreset] = useState(() => { const p = store.get("vs_range"); return PRESETS.some((x) => x.id === p) && p !== "custom" ? p : "6m"; });
  const [custom, setCustom] = useState({ from: min, to: max });
  const value = useMemo(() => {
    const r = resolveRange(preset, custom, min, max);
    const days = Math.round((parse(r.to) - parse(r.from)) / 86400000) + 1;
    return { preset, custom, setPreset: (p) => { setPreset(p); if (p !== "custom") store.set("vs_range", p); }, setCustom, min, max, ...r, days };
  }, [preset, custom, min, max]);
  return <RangeCtx.Provider value={value}>{children}</RangeCtx.Provider>;
}

export const longDate = (s) => (s ? new Date(s + "T00:00:00Z").toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" }) : "");

/* ---------------- dimensions (filters, data bounds) ---------------- */
export const DimsCtx = createContext(null);
export const useDims = () => useContext(DimsCtx);

/* ---------------- data version (changes when a refresh publishes new data, so every page reloads) ---------------- */
export const VersionCtx = createContext(null);
export const useVersion = () => useContext(VersionCtx);
