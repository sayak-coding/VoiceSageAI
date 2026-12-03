import React, { useState } from "react";
import { useApi } from "../api.js";
import { Async, Card, Empty, Field, Pill, Select } from "../components.jsx";
import { langName } from "../format.js";
import { useDims } from "../state.jsx";

export default function Voices() {
  const dims = useDims();
  const [f, setF] = useState({ sentiment: "negative" });
  const [q, setQ] = useState("");
  const [offset, setOffset] = useState(0);
  const set = (k) => (v) => { setF((s) => ({ ...s, [k]: v })); setOffset(0); };
  const page = useApi("/feedback", { ...f, q, limit: 15, offset }, [JSON.stringify(f), q, offset]);
  return (
    <Card title="Customer voices" icon="voices" lift={false} note={`Review text in ${dims.languages.length} language${dims.languages.length === 1 ? "" : "s"} (${dims.languages.map((l) => langName(l).split(" · ")[0]).join(", ")}), with personal data already masked. Only reviews in the chosen period are shown.`}>
      <div className="row">
        <Field label="Sentiment"><Select value={f.sentiment} onChange={set("sentiment")} options={["negative", "neutral", "positive"]} allLabel="Any" /></Field>
        <Field label="Theme"><Select value={f.theme} onChange={set("theme")} options={dims.themes.map((t) => ({ value: t.theme, label: t.label }))} allLabel="Any" /></Field>
        <Field label="Region"><Select value={f.region} onChange={set("region")} options={dims.regions} allLabel="Any" /></Field>
        <Field label="Channel"><Select value={f.channel} onChange={set("channel")} options={dims.channels} allLabel="Any" /></Field>
        <Field label="Language"><Select value={f.language} onChange={set("language")} options={dims.languages.map((l) => ({ value: l, label: langName(l) }))} allLabel="Any" /></Field>
        <Field label="Search text"><input type="search" value={q} maxLength={80} onChange={(e) => { setQ(e.target.value); setOffset(0); }} placeholder="e.g. refund" /></Field>
      </div>
      <Async state={page} rows={3}>
        {(p) => (
          <>
            <p className="note">{p.total.toLocaleString("en-IN")} matching reviews</p>
            {p.items.length === 0 && <Empty>No reviews match.</Empty>}
            {p.items.map((i) => (
              <blockquote key={i.feedback_id}>
                <div lang={i.language} dir="auto" className="voice-text">{i.text}</div>
                <div className="note">
                  <Pill s={i.sentiment} /> {i.theme_label} · {i.date} · {langName(i.language)} · {i.channel ?? "–"} · {i.region ?? "–"}{i.rating != null ? ` · ${i.rating}★` : ""}
                </div>
              </blockquote>
            ))}
            <div className="row">
              <button className="btn" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - 15))}>Previous</button>
              <button className="btn" disabled={offset + 15 >= p.total} onClick={() => setOffset(offset + 15)}>Next</button>
              <span className="note" style={{ margin: 0 }}>Showing {Math.min(offset + 1, p.total)}–{Math.min(offset + 15, p.total)}</span>
            </div>
          </>
        )}
      </Async>
    </Card>
  );
}
