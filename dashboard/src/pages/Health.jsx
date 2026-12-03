import React from "react";
import { useApi } from "../api.js";
import { Async, Card, Pill, Table } from "../components.jsx";

export default function Health() {
  const mon = useApi("/admin/monitoring", {}, [], { ranged: false });
  const runs = useApi("/admin/runs", { limit: 15 }, [], { ranged: false });
  const audit = useApi("/admin/audit", { limit: 40 }, [], { ranged: false });
  const bench = useApi("/admin/benchmark/india", {}, [], { ranged: false });
  const pct = (v) => (v == null ? "–" : (v * 100).toFixed(1) + "%");
  return (
    <>
      <Card title="Data and model health" icon="health" lift={false} note="Checks from the latest pipeline run. Thresholds are in contracts/monitoring.yaml.">
        <Async state={mon} rows={2}>
          {(m) => (
            <>
              <p>Run <strong>{m.run_id}</strong> · overall <Pill s={m.status} /> · {m.at_utc}</p>
              <Table rows={m.checks.map((c, i) => ({ ...c, id: i }))} columns={[
                { key: "status", label: "Status", render: (c) => <Pill s={c.status} /> },
                { key: "check", label: "Check" },
                { key: "value", label: "Value", num: true, render: (c) => String(c.value ?? "–") },
                { key: "threshold", label: "Threshold", num: true, render: (c) => String(c.threshold ?? "–") },
                { key: "detail", label: "Detail" },
              ]} />
            </>
          )}
        </Async>
      </Card>
      <Card title="Real Indian-language benchmark" icon="health" lift={false}
        note="Sentiment accuracy on real reviews in 13 Indian languages (IndicSentiment, AI4Bharat, CC0), scored on reviews no model saw. Run: python -m voicesageai.realdata india">
        <Async state={bench}>
          {(b) => (
            <>
              <p className="note">{b.reviews.toLocaleString()} distinct reviews, {b.rows.toLocaleString()} translated rows. Trained on simulated data only: {pct(b.headline.zero_shot?.accuracy)} · trained on real reviews: {pct(b.headline.in_domain?.accuracy)} · keyword baseline: {pct(b.headline.lexicon?.accuracy)}.</p>
              <Table maxHeight={380} rows={b.per_language.map((l) => ({ ...l, id: l.language }))} initialSort={{ key: "name", dir: "asc" }} columns={[
                { key: "name", label: "Language" }, { key: "n", label: "Reviews", num: true },
                { key: "lexicon_accuracy", label: "Keyword baseline", num: true, render: (l) => pct(l.lexicon_accuracy) },
                { key: "zero_shot_accuracy", label: "Simulated-only model", num: true, render: (l) => pct(l.zero_shot_accuracy) },
                { key: "in_domain_accuracy", label: "Real-trained model", num: true, render: (l) => pct(l.in_domain_accuracy) },
              ]} />
              <p className="note">Reviews were written in English and translated, so this is not native text. Only positive/negative is labelled.</p>
            </>
          )}
        </Async>
      </Card>
      <div className="g-2">
        <Card title="Recent pipeline events" lift={false}>
          <Async state={runs}>
            {(r) => (
              <>
                <p className="note">Serving run {r.serving.run_id ?? "(direct file)"}{r.serving.published_at ? ` · published ${r.serving.published_at}` : ""}</p>
                <Table rows={r.events.map((e, i) => ({ ...e, id: i }))} empty="No scheduled runs yet (the scheduler writes ops.log)." columns={[
                  { key: "at", label: "When" }, { key: "event", label: "Event" }, { key: "run_id", label: "Run" }, { key: "error", label: "Detail" },
                ]} />
              </>
            )}
          </Async>
        </Card>
        <Card title="Access log" icon="shield" lift={false} note="Sign-ins, review-text and export access, status changes, user changes, and every refused request.">
          <Async state={audit}>
            {(a) => (
              <Table maxHeight={420} rows={a.map((e, i) => ({ ...e, id: i }))} empty="No audited access yet." columns={[
                { key: "ts", label: "When" }, { key: "name", label: "Who", render: (e) => e.name ?? "–" }, { key: "role", label: "Role", render: (e) => e.role ?? "–" },
                { key: "method", label: "" }, { key: "path", label: "Path" }, { key: "status", label: "Status", num: true },
              ]} />
            )}
          </Async>
        </Card>
      </div>
    </>
  );
}
