import React, { useEffect, useState } from "react";
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useApi } from "../api.js";
import { useMe } from "../auth.jsx";
import { GradientDefs, Tip } from "../charts.jsx";
import { Async, Card, Empty, Field, Segmented, Select, Table } from "../components.jsx";
import { monthLabel, pct } from "../format.js";
import { useDims } from "../state.jsx";

export default function Themes() {
  const me = useMe();
  const dims = useDims();
  const [polarity, setPolarity] = useState("negative");
  const [sel, setSel] = useState(null);
  const [dimension, setDimension] = useState("overall");
  const [member, setMember] = useState("All");
  const list = useApi("/themes", { polarity }, [polarity]);
  useEffect(() => { if (list.data?.length && !list.data.some((r) => r.theme === sel)) setSel(list.data[0].theme); }, [list.data, sel]);
  const trend = useApi(`/themes/${sel}/trend`, { dimension, member }, [sel, dimension, member]);
  const options = { region: dims.regions, channel: dims.channels, category: dims.categories }[dimension] ?? [];
  const label = list.data?.find((r) => r.theme === sel)?.label ?? "";
  return (
    <div className="g-2">
      <Card title="Themes in this period" icon="themes" note="Share of all feedback. Momentum compares with the same number of months just before (above 1 = growing)." lift={false}>
        {!me.department && <div className="row"><Field label="Type"><Segmented value={polarity} onChange={setPolarity} options={["negative", "positive", "neutral"]} label="Theme type" /></Field></div>}
        <Async state={list} rows={3}>
          {(rows) => (
            <Table initialSort={{ key: "share_pct", dir: "desc" }} rows={rows.map((r) => ({ ...r, id: r.theme }))} selected={(r) => r.theme === sel} onRowClick={(r) => setSel(r.theme)}
              columns={[
                { key: "label", label: "Theme" },
                { key: "share_pct", label: "Share", num: true, render: (r) => pct(r.share_pct, 2) },
                { key: "momentum", label: "Momentum", num: true, render: (r) => (r.momentum == null ? "–" : r.momentum.toFixed(2) + "×") },
                { key: "mentions", label: "Mentions", num: true },
              ]} />
          )}
        </Async>
      </Card>
      <Card title={label ? `Trend: ${label}` : "Trend"} icon="kpis" note="Click a theme on the left. Months with fewer than 30 reviews in the slice are hidden." lift={false}>
        <div className="row">
          <Field label="Slice"><Select value={dimension} onChange={(v) => { setDimension(v); setMember(v === "overall" ? "All" : ""); }} options={["overall", "region", "channel", "category"]} /></Field>
          {dimension !== "overall" && <Field label="Member"><Select value={member} onChange={setMember} options={options} allLabel="Choose…" /></Field>}
        </div>
        {!sel ? null : dimension !== "overall" && !member ? <p className="note">Choose a member.</p> : (
          <Async state={trend} h={320}>
            {(pts) => pts.length === 0 ? <Empty>No months of data in this period.</Empty> : (
              <div style={{ height: 330 }}>
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={pts.map((p) => ({ ...p, v: p.suppressed ? null : p.share_pct, m: monthLabel(p.year_month) }))} margin={{ left: 0, right: 16, top: 8 }}>
                    <GradientDefs id="th-fill" color="var(--c3)" />
                    <CartesianGrid stroke="var(--grid)" strokeDasharray="4 6" vertical={false} />
                    <XAxis dataKey="m" minTickGap={24} tickLine={false} axisLine={false} />
                    <YAxis width={46} unit="%" tickLine={false} axisLine={false} />
                    <Tooltip content={<Tip format={(v) => v + "%"} />} />
                    <Area type="monotone" dataKey="v" name="Share of feedback" stroke="var(--c3)" strokeWidth={3} fill="url(#th-fill)" animationDuration={350} dot={{ r: 3, fill: "var(--c3)", strokeWidth: 0 }} activeDot={{ r: 6 }} />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            )}
          </Async>
        )}
      </Card>
    </div>
  );
}
