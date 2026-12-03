import React, { useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Icon } from "./icons.jsx";

export function Skeleton({ rows = 1, h }) {
  return <div className="grid-sk" style={{ display: "grid", gap: 14 }}>{Array.from({ length: rows }, (_, i) => <div key={i} className="sk" style={h ? { height: h } : undefined} />)}</div>;
}

/** Shows a skeleton on first load, keeps the old data (dimmed) while a new range loads, and explains errors. */
export function Async({ state, children, rows = 1, h }) {
  if (state.data == null && state.loading) return <Skeleton rows={rows} h={h} />;
  if (state.error && state.data == null) return <div className="err" role="alert">Could not load data: {String(state.error.message)}</div>;
  return (
    <div className={state.loading ? "refreshing" : undefined} aria-busy={state.loading}>
      {state.loading && <div className="bar-loading" />}
      {children(state.data)}
    </div>
  );
}

export function Card({ title, note, children, className = "", actions, lift = true, icon }) {
  return (
    <section className={`card ${lift ? "lift" : ""} ${className}`}>
      {(title || actions) && (
        <div style={{ display: "flex", alignItems: "center", gap: 10, justifyContent: "space-between", flexWrap: "wrap" }}>
          {title && <h2>{icon && <Icon name={icon} size={18} />}{title}</h2>}
          {actions}
        </div>
      )}
      {note && <p className="note">{note}</p>}
      {children}
    </section>
  );
}

export function Field({ label, children }) {
  return <label className="field">{label}{children}</label>;
}

export function Select({ value, onChange, options, allLabel, ...rest }) {
  return (
    <select value={value ?? ""} onChange={(e) => onChange(e.target.value || undefined)} {...rest}>
      {allLabel !== undefined && <option value="">{allLabel}</option>}
      {options.map((o) => (typeof o === "string" ? <option key={o} value={o}>{o}</option> : <option key={o.value} value={o.value}>{o.label}</option>))}
    </select>
  );
}

export function Segmented({ value, onChange, options, label }) {
  return (
    <div className="seg" role="group" aria-label={label}>
      {options.map((o) => {
        const v = typeof o === "string" ? o : o.value;
        return <button key={v} type="button" aria-pressed={value === v} onClick={() => onChange(v)}>{typeof o === "string" ? o : o.label}</button>;
      })}
    </div>
  );
}

export const Pill = ({ s, children }) => <span className={`pill ${s}`}>{children ?? s}</span>;

const WORD = { better: "▲ better", worse: "▼ worse", flat: "● steady", unknown: "" };
export const StatusText = ({ status }) => <span className={`delta ${status}`}>{WORD[status]}</span>;

export function Empty({ children = "Nothing to show for this selection.", icon = "empty" }) {
  return <div className="empty"><Icon name={icon} size={38} /><p>{children}</p></div>;
}

/** Counts up to the new value (skipped for people who prefer reduced motion). */
export function useCountUp(target, ms = 450) {
  const [v, setV] = useState(target);
  const from = useRef(target);
  useEffect(() => {
    if (target == null || Number.isNaN(target) || window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) { setV(target); from.current = target; return undefined; }
    const start = performance.now(), a = from.current ?? 0;
    let raf;
    const tick = (t) => {
      const p = Math.min(1, (t - start) / ms), e = 1 - Math.pow(1 - p, 3);
      setV(a + (target - a) * e);
      if (p < 1) raf = requestAnimationFrame(tick); else from.current = target;
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [target, ms]);
  return v;
}
export function Num({ value, format }) { const v = useCountUp(value); return <>{format(v)}</>; }

export function Table({ columns, rows, onRowClick, selected, empty = "No rows.", initialSort, maxHeight }) {
  const [sort, setSort] = useState(initialSort ?? null);
  const sorted = useMemo(() => {
    if (!sort) return rows;
    const col = columns.find((c) => c.key === sort.key);
    const val = (r) => (col?.sortValue ? col.sortValue(r) : r[sort.key]);
    return [...rows].sort((a, b) => {
      const x = val(a), y = val(b);
      if (x == null) return 1;
      if (y == null) return -1;
      return (x < y ? -1 : x > y ? 1 : 0) * (sort.dir === "desc" ? -1 : 1);
    });
  }, [rows, sort, columns]);
  if (!rows.length) return <Empty>{empty}</Empty>;
  const toggle = (c) => setSort((s) => (s && s.key === c.key ? { key: c.key, dir: s.dir === "asc" ? "desc" : "asc" } : { key: c.key, dir: c.num ? "desc" : "asc" }));
  return (
    <div className="tablewrap" style={maxHeight ? { maxHeight } : undefined}>
      <table>
        <thead>
          <tr>
            {columns.map((c) => (
              <th key={c.key} className={`${c.num ? "num" : ""} ${c.sortable === false ? "" : "sortable"}`} onClick={c.sortable === false ? undefined : () => toggle(c)}
                  aria-sort={sort?.key === c.key ? (sort.dir === "asc" ? "ascending" : "descending") : undefined}>
                {c.label}{sort?.key === c.key ? (sort.dir === "asc" ? " ▲" : " ▼") : ""}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {sorted.map((r, i) => (
            <tr key={r.id ?? i} className={`${onRowClick ? "click" : ""} ${selected && selected(r) ? "sel" : ""}`} onClick={onRowClick ? () => onRowClick(r) : undefined}
                tabIndex={onRowClick ? 0 : undefined} onKeyDown={onRowClick ? (e) => (e.key === "Enter" || e.key === " ") && onRowClick(r) : undefined}>
              {columns.map((c) => <td key={c.key} className={c.num ? "num" : ""}>{c.render ? c.render(r) : r[c.key]}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Modal({ title, onClose, children }) {
  useEffect(() => {
    const k = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [onClose]);
  // Drawn at the page root: a blurred parent (the top bar) would otherwise become the box a "fixed" dialog is fitted to.
  return createPortal(
    <div className="modal-bg" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="modal" role="dialog" aria-modal="true" aria-label={title}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
          <h2 style={{ fontSize: "1.25rem" }}>{title}</h2>
          <button className="btn icon" onClick={onClose} aria-label="Close"><Icon name="close" /></button>
        </div>
        {children}
      </div>
    </div>,
    document.body,
  );
}

export const STATUS = [
  { value: "pending", label: "Pending" },
  { value: "in_process", label: "In process" },
  { value: "resolved", label: "Resolved" },
];

export function StatusBar({ value, onChange, disabled, busy }) {
  return (
    <div className="statusbar" role="group" aria-label="Issue status">
      {STATUS.map((s) => (
        <button key={s.value} type="button" className={s.value} aria-pressed={value === s.value} disabled={disabled || busy} onClick={() => value !== s.value && onChange(s.value)}>{s.label}</button>
      ))}
    </div>
  );
}

export function StatusMix({ counts }) {
  const total = (counts.pending || 0) + (counts.in_process || 0) + (counts.resolved || 0) || 1;
  const parts = [["pending", "Pending", "var(--pending)"], ["in_process", "In process", "var(--process)"], ["resolved", "Resolved", "var(--resolved)"]];
  return (
    <>
      <div className="progress" role="img" aria-label={parts.map(([k, l]) => `${counts[k] || 0} ${l}`).join(", ")}>
        {parts.map(([k, , c]) => <i key={k} style={{ width: `${((counts[k] || 0) / total) * 100}%`, background: c }} />)}
      </div>
      <div className="legend">{parts.map(([k, l, c]) => <span key={k}><span className="dot" style={{ background: c }} />{l} <b>{counts[k] || 0}</b></span>)}</div>
    </>
  );
}

export const dateTime = (s) => (s ? new Date(s).toLocaleString("en-IN", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" }) : "–");
