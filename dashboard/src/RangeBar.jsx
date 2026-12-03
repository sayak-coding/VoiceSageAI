import React, { useEffect, useState } from "react";
import { Icon } from "./icons.jsx";
import { PRESETS, longDate, useRange } from "./state.jsx";

export default function RangeBar({ monthly }) {
  const r = useRange();
  const [draft, setDraft] = useState({ from: r.from, to: r.to });
  const [err, setErr] = useState("");
  useEffect(() => { setDraft({ from: r.from, to: r.to }); }, [r.from, r.to]);

  const apply = () => {
    if (!draft.from || !draft.to) return setErr("Choose both dates.");
    if (draft.from > draft.to) return setErr("The start date must not be after the end date.");
    if (draft.from < r.min || draft.to > r.max) return setErr(`Data covers ${longDate(r.min)} to ${longDate(r.max)}.`);
    setErr("");
    r.setCustom(draft);
    r.setPreset("custom");
  };

  return (
    <div className="rangebar glass" role="region" aria-label="Date range">
      <span className="label"><Icon name="calendar" /> Period</span>
      <div className="seg" role="group" aria-label="Date range presets">
        {PRESETS.map((p) => (
          <button key={p.id} type="button" aria-pressed={r.preset === p.id} onClick={() => (p.id === "custom" ? r.setPreset("custom") : r.setPreset(p.id))}>{p.label}</button>
        ))}
      </div>
      <span className="span">{longDate(r.from)} → {longDate(r.to)} · {r.days.toLocaleString("en-IN")} days</span>
      {r.preset === "custom" && (
        <div className="custom">
          <label className="field">From<input type="date" value={draft.from} min={r.min} max={r.max} onChange={(e) => setDraft((d) => ({ ...d, from: e.target.value }))} /></label>
          <label className="field">To<input type="date" value={draft.to} min={r.min} max={r.max} onChange={(e) => setDraft((d) => ({ ...d, to: e.target.value }))} /></label>
          <button className="btn primary" onClick={apply}>Apply range</button>
          {err && <span className="err" role="alert">{err}</span>}
        </div>
      )}
      {r.days < 21 && <span className="warn">Short period: counts are small, so read trends with care.</span>}
      {monthly && <span className="note" style={{ margin: 0 }}>Trend charts are monthly: any month touching the period is included whole.</span>}
      <span className="note" style={{ margin: 0 }}>Periods are counted back from the newest data ({longDate(r.max)}).</span>
    </div>
  );
}
