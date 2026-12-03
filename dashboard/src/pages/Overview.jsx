import React from "react";
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";
import { useApi } from "../api.js";
import { useMe } from "../auth.jsx";
import { Spark, Tip } from "../charts.jsx";
import { Async, Card, Empty, Num, Pill, StatusMix, StatusText } from "../components.jsx";
import { CUR, compactInr, fmt, int, monthLabel } from "../format.js";

const SENT = [["positive", "Positive", "var(--c5)"], ["neutral", "Neutral", "var(--faint)"], ["negative", "Negative", "var(--c3)"]];

function Sentiment({ share, rows, title = "What customers feel" }) {
  const data = SENT.map(([k, label, color]) => ({ k, label, color, v: share[k] ?? 0 }));
  return (
    <Card title={title} note={`${int(rows)} reviews analysed in this period`}>
      <div style={{ display: "grid", gridTemplateColumns: "minmax(150px, 200px) 1fr", gap: 16, alignItems: "center" }}>
        <div style={{ height: 190 }}>
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie data={data} dataKey="v" nameKey="label" innerRadius="62%" outerRadius="92%" paddingAngle={3} stroke="none" animationDuration={350}>
                {data.map((d) => <Cell key={d.k} fill={d.color} />)}
              </Pie>
              <Tooltip content={<Tip format={(v) => v + "%"} />} />
            </PieChart>
          </ResponsiveContainer>
        </div>
        <div className="legend" style={{ flexDirection: "column", fontSize: "0.95rem", gap: 10 }}>
          {data.map((d) => <span key={d.k}><span className="dot" style={{ background: d.color }} />{d.label} <b>{d.v}%</b></span>)}
        </div>
      </div>
    </Card>
  );
}

function Attention({ goto }) {
  const recs = useApi("/recommendations");
  return (
    <Card title="Needs attention now" icon="alerts" note="Top recommended fixes for this period" actions={<button className="btn" onClick={() => goto("issues")}>Open issues</button>}>
      <Async state={recs}>
        {(rs) => rs.length === 0 ? <Empty>No recommendations for this period.</Empty> : (
          <div style={{ display: "grid", gap: 10 }}>
            {rs.slice(0, 4).map((r) => (
              <div key={r.theme} style={{ display: "flex", gap: 12, alignItems: "flex-start", justifyContent: "space-between", flexWrap: "wrap" }}>
                <div style={{ minWidth: 0, flex: "1 1 320px" }}>
                  <strong>{r.label}</strong> {r.urgent && <Pill s="urgent">active alert</Pill>}
                  <div className="note" style={{ margin: "2px 0 0" }}>{r.department} · {r.action}</div>
                </div>
                <Pill s={r.status}>{({ pending: "Pending", in_process: "In process", resolved: "Resolved" })[r.status]}</Pill>
              </div>
            ))}
          </div>
        )}
      </Async>
    </Card>
  );
}

export default function Overview({ goto }) {
  const me = useMe();
  const s = useApi("/summary");
  return (
    <Async state={s} rows={3}>
      {(d) => {
        const dept = d.department;
        const open = (d.issue_counts.pending || 0) + (d.issue_counts.in_process || 0);
        return (
          <div style={{ display: "grid", gap: 18 }}>
            {!dept && d.headlines.length > 0 && (
              <div className="g-kpi">
                {d.headlines.map((h) => (
                  <div className="card kpi lift" key={h.kpi}>
                    <div className="glow" />
                    <div className="label">{h.label}</div>
                    <div className="value">{h.value == null ? "–" : <Num value={h.value} format={(v) => fmt(v, h.unit)} />}</div>
                    <StatusText status={h.status} />
                    {h.change != null && <span className="note"> {h.change > 0 ? "+" : ""}{h.unit === "percent" ? h.change.toFixed(1) + " pts" : fmt(h.change, h.unit)} vs previous month · {monthLabel(h.latest_month)}</span>}
                    <Spark values={h.spark} />
                  </div>
                ))}
              </div>
            )}
            {dept && (
              <div className="g-kpi">
                <div className="card kpi lift"><div className="glow" /><div className="label">Reviews on {dept} themes</div><div className="value"><Num value={d.feedback_rows} format={int} /></div><span className="note">in this period</span></div>
                <div className="card kpi lift"><div className="glow" /><div className="label">{CUR.riskLabel} / year</div><div className="value"><Num value={d.revenue_at_risk_total} format={compactInr} /></div><span className="note">from your department's issues</span></div>
                <div className="card kpi lift"><div className="glow" /><div className="label">Open issues</div><div className="value"><Num value={open} format={int} /></div><span className="note">{d.issue_counts.resolved || 0} resolved</span></div>
                <div className="card kpi lift"><div className="glow" /><div className="label">Surge alerts</div><div className="value"><Num value={d.alerts_in_window} format={int} /></div><span className="note">{d.urgent_recommendations} urgent</span></div>
              </div>
            )}
            <div className="g-main">
              <div style={{ display: "grid", gap: 18, alignContent: "start" }}>
                <div className="g-2">
                  <Card title="Money and risk" icon="priorities" note={CUR.exposure ? "Annual revenue exposed: run-rate value of the orders whose reviews raised an issue, in this period" : "Annual revenue at risk: run-rate of customers who raised the issue, in this period"}>
                    <div className="big"><Num value={d.revenue_at_risk_total} format={compactInr} /></div>
                    <p>Top priority: <strong>{d.top_priority ?? "–"}</strong></p>
                    <p>{d.urgent_recommendations} urgent recommendation(s) · {d.alerts_in_window} surge alert(s) in this period</p>
                    <button className="btn primary" onClick={() => goto("priorities")}>See priorities</button>
                  </Card>
                  <Sentiment share={d.sentiment_share} rows={d.feedback_rows} title={dept ? `Sentiment on ${dept} themes` : "What customers feel"} />
                </div>
                <Attention goto={goto} />
              </div>
              <Card title="Issue resolution" icon="issues" note={dept ? `${dept} department` : "All departments"}>
                <StatusMix counts={d.issue_counts} />
                <p className="note" style={{ marginTop: 14 }}>
                  {me.scopes.includes("resolve") ? "As department head you set the status of each issue on the Issues page." : "Department heads update these statuses; admins can see who resolved what."}
                </p>
                <button className="btn" onClick={() => goto("issues")}>Go to issues</button>
              </Card>
            </div>
          </div>
        );
      }}
    </Async>
  );
}
