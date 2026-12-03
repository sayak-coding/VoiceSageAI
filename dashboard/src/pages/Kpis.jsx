import React, { useState } from "react";
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useApi } from "../api.js";
import { GradientDefs, Tip } from "../charts.jsx";
import { Async, Card, Empty, Field, Select } from "../components.jsx";
import { fmt, monthLabel } from "../format.js";

export default function Kpis() {
  const metas = useApi("/kpis", {}, [], { ranged: false });
  const [kpi, setKpi] = useState("avg_rating");
  const [dimension, setDimension] = useState("overall");
  const [member, setMember] = useState("All");
  const members = useApi(`/kpis/${kpi}/members`, { dimension }, [kpi, dimension], { ranged: false });
  const series = useApi(`/kpis/${kpi}`, { dimension, member }, [kpi, dimension, member]);
  return (
    <Async state={metas}>
      {(ms) => {
        const meta = ms.find((m) => m.kpi === kpi) ?? ms[0];
        return (
          <Card title="KPI explorer" icon="kpis" note="Every number comes from the KPI semantic layer. Months with fewer than 30 observations are hidden, not guessed." lift={false}>
            <div className="row">
              <Field label="KPI"><Select value={kpi} onChange={(v) => { setKpi(v); setDimension("overall"); setMember("All"); }} options={ms.map((m) => ({ value: m.kpi, label: m.label }))} /></Field>
              <Field label="Break down by"><Select value={dimension} onChange={(v) => { setDimension(v); setMember(v === "overall" ? "All" : ""); }} options={meta.dimensions} /></Field>
              {dimension !== "overall" && (
                <Field label="Member"><Async state={members}>{(m) => <Select value={member} onChange={setMember} options={m} allLabel="Choose…" />}</Async></Field>
              )}
            </div>
            {dimension !== "overall" && !member ? <p className="note">Choose a member to see its trend.</p> : (
              <Async state={series} h={360}>
                {(s) => s.points.length === 0 ? <Empty>No months of data fall in this period.</Empty> : (
                  <div style={{ height: 380 }}>
                    <ResponsiveContainer width="100%" height="100%">
                      <AreaChart data={s.points.map((p) => ({ ...p, v: p.suppressed ? null : p.value, m: monthLabel(p.year_month) }))} margin={{ left: 0, right: 16, top: 10 }}>
                        <GradientDefs id="kpi-fill" />
                        <CartesianGrid stroke="var(--grid)" strokeDasharray="4 6" vertical={false} />
                        <XAxis dataKey="m" interval="preserveStartEnd" minTickGap={24} tickLine={false} axisLine={false} />
                        <YAxis width={60} domain={["auto", "auto"]} tickFormatter={(v) => fmt(v, s.unit)} tickLine={false} axisLine={false} />
                        <Tooltip content={<Tip format={(v) => fmt(v, s.unit)} />} />
                        <Area type="monotone" dataKey="v" name={s.label} stroke="var(--c1)" strokeWidth={3} fill="url(#kpi-fill)" connectNulls={false} animationDuration={350} dot={{ r: 3, fill: "var(--c1)", strokeWidth: 0 }} activeDot={{ r: 6 }} />
                      </AreaChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </Async>
            )}
          </Card>
        );
      }}
    </Async>
  );
}
