import React from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useApi } from "../api.js";
import { Tip } from "../charts.jsx";
import { Async, Card, Empty, Table } from "../components.jsx";
import { CUR, compactInr, inr, int } from "../format.js";

function Bars({ data, x, y, color, id }) {
  if (!data.length) return <Empty>No customers active in this period.</Empty>;
  return (
    <div style={{ height: 300 }}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ left: 0, right: 10 }}>
          <CartesianGrid vertical={false} stroke="var(--grid)" strokeDasharray="4 6" />
          <XAxis dataKey={x} interval={0} angle={-25} textAnchor="end" height={64} tickLine={false} axisLine={false} />
          <YAxis width={84} tickFormatter={compactInr} tickLine={false} axisLine={false} />
          <Tooltip content={<Tip format={(v) => inr(v)} />} cursor={{ fill: "var(--grad-soft)" }} />
          <Bar dataKey={y} name={CUR.symbol} fill={color} fillOpacity={0.9} radius={[8, 8, 0, 0]} isAnimationActive={false} maxBarSize={90} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export default function Segments() {
  const seg = useApi("/segments");
  const rk = useApi("/risk/segments");
  return (
    <Async state={seg} rows={3}>
      {(d) => (
        <div style={{ display: "grid", gap: 18 }}>
          <div className="g-2">
            <Card title="Revenue by RFM segment" icon="segments" note="Customers who ordered in this period, grouped by their recency / frequency / monetary segment."><Bars id="sg1" data={d.rfm} x="segment" y="revenue" color="var(--c2)" /></Card>
            <Card title={`${CUR.riskLabel} by segment`} icon="priorities" note="Which customers are most exposed to the open problems."><Async state={rk}>{(r) => <Bars id="sg2" data={r} x="segment" y="rar_annual" color="var(--c3)" />}</Async></Card>
          </div>
          <div style={{ height: 18 }} />
          <Card title="Behavioural clusters" note="k-means on order frequency, basket size, discount use, returns and category mix. Revenue and orders are for the period; return rate is the customers' lifetime rate." lift={false}>
            <Table initialSort={{ key: "revenue", dir: "desc" }} rows={d.clusters.map((c) => ({ ...c, id: c.segment }))} columns={[
              { key: "segment", label: "Cluster" }, { key: "customers", label: "Customers", num: true, render: (c) => int(c.customers) },
              { key: "orders", label: "Orders each", num: true }, { key: "aov", label: "Avg order", num: true, render: (c) => inr(c.aov) },
              { key: "revenue", label: "Revenue", num: true, render: (c) => compactInr(c.revenue) }, { key: "return_rate_pct", label: "Return rate", num: true, render: (c) => c.return_rate_pct + "%" },
            ]} />
          </Card>
        </div>
      )}
    </Async>
  );
}
