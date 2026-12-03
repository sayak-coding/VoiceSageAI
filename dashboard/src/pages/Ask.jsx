import React, { useState } from "react";
import { get } from "../api.js";
import { Card, Empty, Table } from "../components.jsx";

const EXAMPLES = [
  "What should we fix first?",
  "How much revenue is at risk from late delivery?",
  "What if we fix half of late delivery?",
  "Is anything surging right now?",
  "Where is late delivery concentrated?",
  "Does a slow refund really hurt repeat purchases?",
  "What are customers saying about damaged packaging?",
  "What is the average rating this month?",
];

export default function Ask() {
  const [q, setQ] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [thread, setThread] = useState([]);

  const ask = async (text) => {
    const question = (text ?? q).trim();
    if (question.length < 2 || busy) return;
    setBusy(true); setErr("");
    try {
      const a = await get("/ask", { q: question }, { fresh: true });
      setThread((t) => [a, ...t].slice(0, 8));
      setQ("");
    } catch (e) {
      setErr(e.message || "Could not answer that.");
    } finally { setBusy(false); }
  };

  return (
    <>
      <Card title="Ask your data" lift={false} note="Ask in plain English. Questions are matched to a fixed set of checked lookups (no free-form queries, and nothing leaves this machine). Each answer shows how it was understood and which table it came from.">
        <form className="row" onSubmit={(e) => { e.preventDefault(); ask(); }}>
          <input type="search" style={{ flex: 1, minWidth: 260 }} maxLength={300} value={q} placeholder="e.g. What should we fix first?" onChange={(e) => setQ(e.target.value)} aria-label="Your question" />
          <button className="btn" type="submit" disabled={busy || q.trim().length < 2}>{busy ? "Thinking…" : "Ask"}</button>
        </form>
        <div className="row">
          {EXAMPLES.map((x) => <button key={x} className="btn" type="button" disabled={busy} onClick={() => ask(x)}>{x}</button>)}
        </div>
        {err && <p className="note" role="alert">{err}</p>}
      </Card>
      {thread.length === 0 && <Empty>Your answers will appear here.</Empty>}
      {thread.map((a, i) => (
        <Card key={i + a.question} title={a.question} lift={false} note={`Understood as: ${a.understood}`}>
          <p style={{ fontSize: "1.05rem" }}>{a.answer}</p>
          {a.table && a.table.rows.length > 0 && (
            <Table columns={a.table.columns.map((c, j) => ({ key: String(j), label: c }))} rows={a.table.rows.map((r) => Object.fromEntries(r.map((v, j) => [String(j), v])))} />
          )}
          {a.caveats.map((c) => <p className="note" key={c}>{c}</p>)}
          {a.source.length > 0 && <p className="note">Source: {a.source.join(", ")}</p>}
          {a.intent === "none" && (
            <div className="row">{a.suggestions.map((x) => <button key={x} className="btn" type="button" disabled={busy} onClick={() => ask(x)}>{x}</button>)}</div>
          )}
        </Card>
      ))}
    </>
  );
}
