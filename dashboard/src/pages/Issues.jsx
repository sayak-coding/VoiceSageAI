import React, { useMemo, useState } from "react";
import { post, useApi } from "../api.js";
import { Download, useMe } from "../auth.jsx";
import { Async, Card, Empty, Field, Pill, Segmented, Select, StatusBar, StatusMix, Table, dateTime } from "../components.jsx";
import { CUR, inr } from "../format.js";
import { useToast } from "../state.jsx";

const LABEL = { pending: "Pending", in_process: "In process", resolved: "Resolved" };

const VERDICT = { improved: ["resolved", "Improved"], worse: ["urgent", "Got worse"], no_clear_change: ["pending", "No clear change"], too_early: ["pending", "Too early"], too_few: ["pending", "Too few mentions"] };

function Issue({ x, rec, impact, onChange }) {
  const [note, setNote] = useState("");
  const [eff, setEff] = useState("");
  const [busy, setBusy] = useState(false);
  const change = async (status) => {
    setBusy(true);
    try { await onChange(x, status, note, eff); setNote(""); setEff(""); } finally { setBusy(false); }
  };
  return (
    <Card className="issue" lift>
      <h3>
        <span>{x.rank}. {x.label}</span>
        <Pill s={x.status}>{LABEL[x.status]}</Pill>
        <Pill s="role">{x.department}</Pill>
        {rec?.urgent && <Pill s="urgent">active alert</Pill>}
        <span className="note" style={{ margin: 0 }}>priority {x.priority_score}</span>
      </h3>
      <div className="meta"><span>Owner: <b>{x.owner}</b></span><span>Watch: <b>{x.success_metric}</b></span>{x.mentions != null && <span>{x.mentions.toLocaleString("en-IN")} mentions</span>}<span>{x.prevalence_90d}% of feedback</span><span>momentum {x.momentum == null ? "–" : x.momentum + "×"}</span></div>
      <dl>
        <dt>Action</dt><dd>{x.action}</dd>
        <dt>{CUR.exposure ? "Exposed" : "At risk"}</dt><dd>{inr(x.rar_annual)} a year{rec && !CUR.exposure ? ` (range ${inr(rec.rar_low)} – ${inr(rec.rar_high)}); ${rec.retention_gap_pts} points lower 90-day repurchase` : ""}</dd>
        {rec?.hotspot && (<><dt>Hotspot</dt><dd>{rec.hotspot}</dd></>)}
        {rec?.active_alert && (<><dt>Alert</dt><dd>{rec.active_alert}</dd></>)}
      </dl>
      {rec?.verbatims?.length > 0 && (
        <details><summary style={{ cursor: "pointer", fontWeight: 650 }}>What customers said ({rec.verbatims.length})</summary>{rec.verbatims.map((v, i) => <blockquote key={i}>{v}</blockquote>)}</details>
      )}
      {x.status === "resolved" && x.resolved_by && (
        <div className="by">✔ <b>Resolved by {x.resolved_by}</b> on {dateTime(x.resolved_at)}{x.note ? ` · “${x.note}”` : ""}</div>
      )}
      {x.status !== "resolved" && x.updated_by && (
        <div className="by">Last updated by <b>{x.updated_by}</b> on {dateTime(x.updated_at)}{x.note ? ` · “${x.note}”` : ""}</div>
      )}
      {impact && (
        <div className="by" title="Mentions per 100 reviews before and after the fix. A before-and-after comparison, not an experiment.">
          Did the fix work? <Pill s={VERDICT[impact.verdict]?.[0] ?? "pending"}>{VERDICT[impact.verdict]?.[1] ?? impact.verdict}</Pill> {impact.sentence.split(": ").slice(1).join(": ")}
        </div>
      )}
      <div className="row" style={{ margin: 0, alignItems: "center" }}>
        <StatusBar value={x.status} onChange={change} disabled={!x.can_edit} busy={busy} />
        {x.can_edit
          ? <input type="text" value={note} maxLength={500} onChange={(e) => setNote(e.target.value)} placeholder="Optional note with the next status change" style={{ flex: "1 1 260px" }} aria-label="Note" />
          : <span className="note" style={{ margin: 0 }}>Only the {x.department} department head can change the status.</span>}
        {x.can_edit && <label className="note" style={{ margin: 0 }}>Fix took effect on <input type="date" value={eff} max={new Date().toISOString().slice(0, 10)} onChange={(e) => setEff(e.target.value)} aria-label="Date the fix took effect (optional)" /></label>}
      </div>
    </Card>
  );
}

export default function Issues() {
  const me = useMe();
  const toast = useToast();
  const issues = useApi("/issues");
  const recs = useApi("/recommendations");
  const hist = useApi("/issues/history", { limit: 100 }, [], { ranged: false });
  const impact = useApi("/decision/impact", {}, [], { ranged: false });
  const [filter, setFilter] = useState("all");
  const [dept, setDept] = useState();

  const byTheme = useMemo(() => Object.fromEntries((recs.data ?? []).map((r) => [r.theme, r])), [recs.data]);
  const impactBy = useMemo(() => Object.fromEntries((impact.data ?? []).map((r) => [r.theme, r])), [impact.data]);
  const change = async (x, status, note, effective_date) => {
    try {
      await post(`/issues/${x.theme}/status`, { status, note, ...(effective_date ? { effective_date } : {}) });
      toast(`“${x.label}” is now ${LABEL[status].toLowerCase()}.`);
      issues.reload(); hist.reload(); recs.reload(); impact.reload();
    } catch (e) { toast(e.message, "error"); }
  };

  return (
    <Async state={issues} rows={3}>
      {(rows) => {
        const depts = [...new Set(rows.map((r) => r.department))].sort();
        const scoped = rows.filter((r) => !dept || r.department === dept);
        const counts = { pending: 0, in_process: 0, resolved: 0 };
        scoped.forEach((r) => { counts[r.status] += 1; });
        const shown = scoped.filter((r) => filter === "all" || r.status === filter);
        return (
          <div style={{ display: "grid", gap: 18 }}>
            <div className="g-main">
              <Card title="Issue tracker" icon="issues" lift={false} note={me.scopes.includes("resolve") ? "You are the head of this department: set each issue to Pending, In process or Resolved. Every change is recorded with your name." : "Status is set by each department head. Resolved issues show who resolved them and when."}
                    actions={<Download table="recommendations" label="Recommendations CSV" />}>
                <div className="row">
                  <Field label="Status"><Segmented value={filter} onChange={setFilter} label="Status filter" options={[{ value: "all", label: `All ${scoped.length}` }, { value: "pending", label: `Pending ${counts.pending}` }, { value: "in_process", label: `In process ${counts.in_process}` }, { value: "resolved", label: `Resolved ${counts.resolved}` }]} /></Field>
                  {depts.length > 1 && <Field label="Department"><Select value={dept} onChange={setDept} options={depts} allLabel="All departments" /></Field>}
                </div>
                <StatusMix counts={counts} />
              </Card>
              <Card title="Resolution log" icon="shield" lift={false} note="Newest first. Who changed what, and when.">
                <Async state={hist}>
                  {(h) => <Table maxHeight={260} rows={h.map((e) => ({ ...e, id: e.id }))} empty="No status changes yet." columns={[
                    { key: "changed_at", label: "When", render: (e) => dateTime(e.changed_at) },
                    { key: "label", label: "Issue" },
                    { key: "new_status", label: "Now", render: (e) => <Pill s={e.new_status}>{LABEL[e.new_status]}</Pill> },
                    { key: "changed_by_name", label: "By" },
                    { key: "note", label: "Note" },
                  ]} />}
                </Async>
              </Card>
            </div>
            {shown.length === 0 ? <Card><Empty>No issues match this filter.</Empty></Card> : (
              <div className="g-3" style={{ gridTemplateColumns: "repeat(auto-fit, minmax(min(560px, 100%), 1fr))" }}>
                {shown.map((x) => <Issue key={x.theme} x={x} rec={byTheme[x.theme]} impact={impactBy[x.theme]} onChange={change} />)}
              </div>
            )}
          </div>
        );
      }}
    </Async>
  );
}
