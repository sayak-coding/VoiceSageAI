import React from "react";
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useApi } from "../api.js";
import { Download } from "../auth.jsx";
import { Tip } from "../charts.jsx";
import { Async, Card, Empty, Table } from "../components.jsx";
import { CUR, inr, int, riskShort } from "../format.js";

const COLORS = ["var(--c1)", "var(--c6)", "var(--c2)", "var(--c3)", "var(--c4)"];

export default function Priorities() {
  const p = useApi("/priorities");
  const r = useApi("/risk");
  return (
    <>
      <Card title="Which problem first?" icon="priorities" note={`Priority = ${CUR.riskLabel.toLowerCase()} × negative rate × fixability, scaled to 100 within the period.`} lift={false}
            actions={<Download table="priority_scores" label="Priority scores CSV" />}>
        <Async state={p} rows={3}>
          {(rows) => rows.length === 0 ? <Empty>No complaint themes in this selection.</Empty> : (
            <div style={{ height: Math.max(280, rows.length * 34) }}>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart layout="vertical" data={rows} margin={{ left: 10, right: 30 }}>
                  <CartesianGrid horizontal={false} stroke="var(--grid)" strokeDasharray="4 6" />
                  <XAxis type="number" domain={[0, 100]} tickLine={false} axisLine={false} />
                  <YAxis type="category" dataKey="label" width={170} tickLine={false} axisLine={false} />
                  <Tooltip content={<Tip format={(v, pl) => `${v} (${pl?.payload?.department ?? ""})`} />} cursor={{ fill: "var(--grad-soft)" }} />
                  <Bar dataKey="priority_score" name="Priority score" radius={[0, 8, 8, 0]} animationDuration={350}>
                    {rows.map((x, i) => <Cell key={x.theme} fill={COLORS[i % COLORS.length]} />)}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </Async>
      </Card>
      <Card title={CUR.riskLabel} icon="kpis" lift={false} actions={<Download table="revenue_at_risk" label={`${CUR.riskLabel} CSV`} />}
            note={CUR.exposure ? "Annual run-rate value of the orders whose reviews raised the issue. Customers on this marketplace rarely buy twice (about 3%), so a repeat-purchase gap cannot be measured reliably; exposure is shown instead and no loss is claimed." : "Annual run-rate over the chosen period, with a 95% interval. The retention gap (measured on all history) is how much less likely a customer is to buy again within 90 days after raising the issue."}>
        <Async state={r}>
          {(rk) => (
            <Table initialSort={{ key: "rar_annual", dir: "desc" }} rows={rk.map((x) => ({ ...x, id: x.theme }))} columns={[
              { key: "label", label: "Theme" },
              { key: "department", label: "Department" },
              ...(CUR.exposure ? [] : [
                { key: "gap", label: "Retention gap", num: true, render: (x) => (x.gap == null ? "–" : (x.gap * 100).toFixed(1) + " pts") },
                { key: "ci", label: "95% interval", num: true, sortable: false, render: (x) => (x.ci_low == null ? "–" : `${(x.ci_low * 100).toFixed(0)}–${(x.ci_high * 100).toFixed(0)}`) },
              ]),
              { key: "orders_per_month", label: "Orders / month", num: true, render: (x) => int(x.orders_per_month) },
              { key: "rar_annual", label: `${riskShort()} / year`, num: true, render: (x) => inr(x.rar_annual) },
              ...(CUR.exposure ? [] : [{ key: "range", label: "Range", num: true, sortable: false, render: (x) => `${inr(x.rar_low)} – ${inr(x.rar_high)}` }]),
            ]} />
          )}
        </Async>
      </Card>
    </>
  );
}
