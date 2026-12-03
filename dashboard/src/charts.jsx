import React from "react";
import { Line, LineChart, ResponsiveContainer } from "recharts";

/** A glass tooltip for every chart. */
export function Tip({ active, payload, label, format }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="chart-tip glass">
      {label != null && <b>{label}</b>}
      {payload.filter((p) => p.value != null).map((p) => (
        <div key={p.dataKey ?? p.name}><span className="dot" style={{ background: p.color || p.stroke || p.fill }} />{p.name}: <b style={{ display: "inline" }}>{format ? format(p.value, p) : p.value}</b></div>
      ))}
    </div>
  );
}

export function GradientDefs({ id, color = "var(--c1)", opacity = 0.55 }) {
  return (
    <defs>
      <linearGradient id={id} x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" style={{ stopColor: color, stopOpacity: opacity }} />
        <stop offset="100%" style={{ stopColor: color, stopOpacity: 0.02 }} />
      </linearGradient>
    </defs>
  );
}

export function Spark({ values, color = "var(--c1)" }) {
  const data = values.map((v, i) => ({ i, v }));
  return (
    <div style={{ height: 38 }} aria-hidden="true">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 4, bottom: 4, left: 2, right: 2 }}>
          <Line type="monotone" dataKey="v" stroke={color} strokeWidth={2.4} dot={false} isAnimationActive animationDuration={350} connectNulls />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
