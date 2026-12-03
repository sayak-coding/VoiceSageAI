import React, { useState } from "react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useApi } from "../api.js";
import { Async, Card, Empty, Field, Select, Table } from "../components.jsx";
import { Tip } from "../charts.jsx";
import { compactInr, inr, int } from "../format.js";
import { useDims } from "../state.jsx";

const noRange = { ranged: false };
const VERDICT = { clear: "Clear effect", weak: "Weak / uncertain" };

function Causal({ basis }) {
  const s = useApi("/decision/causal", {}, [], noRange);
  return (
    <Card title="Does the problem really cost repeat purchases?" lift={false}
      note="Customers who hit a problem are compared with similar customers who did not (same region, channel, category, order size and past behaviour). This is a measured difference, not just a correlation, but hidden factors can still bias it: the 'robustness' column says how strong a hidden factor would need to be to erase the result.">
      <Async state={s} rows={4}>
        {(d) => !d.available ? <Empty>Run the pipeline again to build this table.</Empty> : basis === "exposure" ? <Empty>This dataset has no repeat-purchase signal, so causal effects cannot be measured here.</Empty> : (
          <Table rows={d.rows} initialSort={{ key: "effect", dir: "desc" }} columns={[
            { key: "label", label: "Problem" },
            { key: "n_treated", label: "Orders affected", render: (r) => int(r.n_treated) },
            { key: "effect", label: "Lost repeat rate", render: (r) => r.effect == null ? "–" : `${(100 * r.effect).toFixed(1)} pts (${(100 * r.ci_low).toFixed(1)} to ${(100 * r.ci_high).toFixed(1)})` },
            { key: "evalue", label: "Robustness", render: (r) => r.evalue == null ? "–" : r.evalue.toFixed(1) },
            { key: "verdict", label: "Verdict", render: (r) => VERDICT[r.verdict] ?? r.verdict },
          ]} />
        )}
      </Async>
    </Card>
  );
}

function WhatIf({ themes }) {
  const [theme, setTheme] = useState(themes[0]?.theme ?? "");
  const [fix, setFix] = useState(0.5);
  const [reach, setReach] = useState(1);
  const [cost, setCost] = useState("");
  const w = useApi("/decision/whatif", { theme, fix, reach, ...(cost !== "" ? { cost } : {}) }, [theme, fix, reach, cost], noRange);
  return (
    <Card title="What if we fix this?" lift={false} note="Drag the sliders. The range shows the uncertainty in the measured effect (80% of simulated outcomes fall between the low and high figures).">
      <div className="row">
        <Field label="Problem"><Select value={theme} onChange={setTheme} options={themes.map((t) => ({ value: t.theme, label: t.label }))} /></Field>
        <Field label={`Share of affected orders fixed: ${Math.round(fix * 100)}%`}><input type="range" min="0" max="1" step="0.05" value={fix} onChange={(e) => setFix(+e.target.value)} /></Field>
        <Field label={`Reach multiplier: ${reach.toFixed(1)}×`}><input type="range" min="1" max="3" step="0.1" value={reach} onChange={(e) => setReach(+e.target.value)} /></Field>
        <Field label="Cost of the fix (optional)"><input type="number" min="0" value={cost} onChange={(e) => setCost(e.target.value)} /></Field>
      </div>
      <Async state={w} rows={2}>
        {(d) => (
          <div className="row">
            <div><div className="note">Revenue recovered per year</div><b style={{ fontSize: "1.6rem" }}>{compactInr(d.recovered_annual?.mean)}</b>
              <div className="note">Likely range {compactInr(d.recovered_annual?.p10)} to {compactInr(d.recovered_annual?.p90)}</div></div>
            {d.net_annual && <div><div className="note">After cost</div><b style={{ fontSize: "1.6rem" }}>{compactInr(d.net_annual.mean)}</b>
              <div className="note">{d.break_even_fix_share != null ? `Break-even at ${Math.round(100 * d.break_even_fix_share)}% fixed` : "Does not break even"}</div></div>}
            <p className="note" style={{ flex: 1 }}>{d.basis === "exposure" ? "Estimate based on the revenue currently exposed to this problem (no repeat-purchase data in this dataset)." : "Estimate based on the measured repeat-purchase loss for this problem."}</p>
          </div>
        )}
      </Async>
    </Card>
  );
}

function Forecast({ themes }) {
  const s = useApi("/decision/forecast", {}, [], noRange);
  const [sel, setSel] = useState("");
  const rows = s.data?.rows ?? [];
  const theme = sel || rows.find((r) => r.warning)?.theme || rows[0]?.theme || themes[0]?.theme || "";
  const ser = useApi("/decision/forecast/series", { theme }, [theme], noRange);
  const pts = (ser.data ?? []).map((p) => ({ w: p.week_start, actual: p.kind === "actual" ? p.value : null, forecast: p.kind === "forecast" ? p.value : null }));
  return (
    <Card title="What is coming" lift={false} note="Expected weekly volume of each problem over the next weeks. A warning appears only when a surge looks likely, not just possible. Forecasts cannot see a sudden new problem coming.">
      <Async state={s} rows={4}>
        {(d) => !d.available ? <Empty>Run the pipeline again to build forecasts.</Empty> : (
          <>
            <Table rows={d.rows} onRowClick={(r) => setSel(r.theme)} selected={(r) => r.theme === theme} initialSort={{ key: "change_pct", dir: "desc" }} columns={[
              { key: "label", label: "Problem" },
              { key: "recent_4w_avg", label: "Last 4 weeks (avg/wk)" },
              { key: "forecast_next4_avg", label: "Next 4 weeks (avg/wk)" },
              { key: "change_pct", label: "Change", render: (r) => `${r.change_pct > 0 ? "+" : ""}${r.change_pct}%` },
              { key: "warning", label: "Warning", render: (r) => r.warning ? "Surge likely" : r.trend },
            ]} />
            <ResponsiveContainer width="100%" height={220}>
              <LineChart data={pts}><CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="w" tick={{ fontSize: 11 }} minTickGap={30} /><YAxis width={36} /><Tooltip content={<Tip />} />
                <Line dataKey="actual" name="Actual" stroke="var(--c1)" dot={false} /><Line dataKey="forecast" name="Forecast" stroke="var(--c2)" strokeDasharray="5 4" dot={false} /></LineChart>
            </ResponsiveContainer>
          </>
        )}
      </Async>
    </Card>
  );
}

function RootCauses() {
  const s = useApi("/decision/rootcauses", {}, [], noRange);
  return (
    <Card title="Where the problem concentrates" lift={false} note="Places where a problem is far more common than elsewhere, such as one courier in two cities. This shows concentration, which is where to look first, not proof of cause.">
      <Async state={s} rows={4}>
        {(d) => !d.available || d.rows.length === 0 ? <Empty>No clear concentration found.</Empty> : (
          <ul>{d.rows.slice(0, 15).map((r, i) => <li key={i}><b>{r.label}</b>: {r.sentence}</li>)}</ul>
        )}
      </Async>
    </Card>
  );
}

function Quotes({ themes }) {
  const [q, setQ] = useState("");
  const [theme, setTheme] = useState("");
  const r = useApi("/decision/quotes", { ...(q ? { q } : {}), ...(theme ? { theme } : {}), sentiment: "negative", k: 5 }, [q, theme], noRange);
  return (
    <Card title="In customers' words" lift={false} note="A few different, representative reviews for what you ask or select. Personal data is already masked.">
      <div className="row">
        <Field label="Problem"><Select value={theme} onChange={setTheme} options={themes.map((t) => ({ value: t.theme, label: t.label }))} allLabel="Any" /></Field>
        <Field label="Ask or search"><input type="search" maxLength={200} value={q} onChange={(e) => setQ(e.target.value)} placeholder="e.g. parcel arrived damaged" /></Field>
      </div>
      <Async state={r} rows={3}>
        {(d) => (
          <>
            <p className="note">{int(d.matched)} matching reviews · matched by {d.method}</p>
            {d.quotes.length === 0 && <Empty>No reviews match.</Empty>}
            {d.quotes.map((x) => <blockquote key={x.feedback_id}><div lang={x.language} dir="auto">{x.text}</div><div className="note">{x.date} · {x.region ?? "–"} · {x.channel ?? "–"}</div></blockquote>)}
          </>
        )}
      </Async>
    </Card>
  );
}

function Impact() {
  const s = useApi("/decision/impact", {}, [], noRange);
  const WORD = { improved: "Improved", worse: "Got worse", no_clear_change: "No clear change", too_early: "Too early", too_few: "Too few mentions" };
  return (
    <Card title="Did past fixes work?" lift={false}
      note="For every issue marked In process or Resolved on the Issues page: mentions per 100 reviews in the weeks before the fix against the weeks after. This is a before-and-after comparison, not an experiment, so something else that changed at the same time can be mixed in.">
      <Async state={s} rows={3}>
        {(rows) => rows.length === 0 ? <Empty>No issue is In process or Resolved yet. Set a status on the Issues page, with the date the fix took effect.</Empty> : (
          <Table rows={rows} columns={[
            { key: "label", label: "Problem" },
            { key: "per100_before", label: "Before (per 100 reviews)" },
            { key: "per100_after", label: "After (per 100 reviews)" },
            { key: "verdict", label: "Verdict", render: (r) => WORD[r.verdict] ?? r.verdict },
            { key: "sentence", label: "What it means", render: (r) => r.sentence.split(": ").slice(1).join(": ") },
          ]} />
        )}
      </Async>
    </Card>
  );
}

export default function Decisions() {
  const dims = useDims();
  const c = useApi("/decision/causal", {}, [], noRange);
  const basis = c.data?.basis;
  return (
    <>
      <WhatIf themes={dims.themes} />
      <Causal basis={basis} />
      <Forecast themes={dims.themes} />
      <RootCauses />
      <Impact />
      <Quotes themes={dims.themes} />
    </>
  );
}
