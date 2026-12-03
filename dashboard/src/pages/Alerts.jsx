import React, { useState } from "react";
import { useApi } from "../api.js";
import { Download } from "../auth.jsx";
import { Async, Card, Field, Segmented, Table } from "../components.jsx";

export default function Alerts() {
  const [min, setMin] = useState("8");
  const a = useApi("/alerts", { min_observed: min, limit: 200 }, [min]);
  return (
    <Card title="Emerging-issue alerts" icon="alerts" lift={false} actions={<Download table="emerging_alerts" />}
          note="A theme is surging when its recent count is statistically far above what its own last 12 weeks predict (Poisson test, weekly and 4-week windows). Alerts are listed by the date they fired.">
      <div className="row">
        <Field label="Show alerts with at least"><Segmented value={min} onChange={setMin} label="Minimum events" options={[{ value: "0", label: "Any" }, { value: "5", label: "5 events" }, { value: "8", label: "8 events" }, { value: "15", label: "15 events" }]} /></Field>
      </div>
      <Async state={a} rows={3}>
        {(rows) => (
          <Table initialSort={{ key: "alert_date", dir: "desc" }} rows={rows.map((r, i) => ({ ...r, id: i }))} empty="No alerts in this period at this level." columns={[
            { key: "alert_date", label: "Alerted" },
            { key: "label", label: "Theme" },
            { key: "department", label: "Department" },
            { key: "where", label: "Where", sortValue: (r) => r.member, render: (r) => (r.dimension === "overall" ? "everywhere" : r.member) },
            { key: "observed", label: "Seen", num: true },
            { key: "expected", label: "Expected", num: true, render: (r) => Number(r.expected).toFixed(1) },
            { key: "window", label: "Window" },
            { key: "min_p", label: "p-value", num: true, render: (r) => r.min_p.toExponential(1) },
          ]} />
        )}
      </Async>
    </Card>
  );
}
