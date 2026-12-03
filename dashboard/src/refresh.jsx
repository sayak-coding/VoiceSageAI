// Data stamp ("Data through …") and the Refresh data button with its progress dialog.
import React, { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, clearCache, get, post } from "./api.js";
import { Modal } from "./components.jsx";
import { Icon } from "./icons.jsx";
import { longDate, useToast } from "./state.jsx";

const clock = (s) => (s ? new Date(s).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) : "");
const mmss = (n) => `${Math.floor(n / 60)}:${String(n % 60).padStart(2, "0")}`;

/** Polls /data/status: once on load, and every two seconds while a refresh is running. */
export function useDataStatus(enabled) {
  const [status, setStatus] = useState(null);
  const lastRun = useRef(null);
  const poll = useCallback(() => get("/data/status", {}, { fresh: true }).then((s) => {
    if (lastRun.current && lastRun.current !== s.run_id) clearCache();  // new data: nothing cached before this moment is valid
    lastRun.current = s.run_id;
    setStatus(s);
    return s;
  }).catch(() => null), []);
  useEffect(() => { if (enabled) poll(); else setStatus(null); }, [enabled, poll]);
  const running = status?.refresh?.state === "running";
  useEffect(() => {
    if (!running) return undefined;
    const t = setInterval(poll, 2000);
    return () => clearInterval(t);
  }, [running, poll]);
  return { status, poll };
}

export function DataControls({ status, poll, canRefresh }) {
  const toast = useToast();
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const rf = status?.refresh;
  const historic = status?.dataset?.refreshable === false;
  const state = rf?.state ?? "idle";
  const prev = useRef(state);

  useEffect(() => {  // tell the person when a run they were waiting for ends
    if (prev.current === "running" && state === "done") toast(`Data updated through ${longDate(status.data_through)}`);
    if (prev.current === "running" && state === "failed") toast("The refresh did not finish. Open Refresh data for details.", "error");
    prev.current = state;
  }, [state, status?.data_through, toast]);

  const start = async () => {
    setBusy(true);
    try { await post("/admin/refresh"); } catch (e) { if (!(e instanceof ApiError && e.status === 409)) toast(e.message, "error"); }
    await poll();
    setBusy(false);
  };

  if (!status) return null;
  const running = state === "running";
  const stepIdx = Math.max(0, rf.steps.findIndex((x) => x.id === rf.step));
  return (
    <>
      <div className="stamp" title={status.published_at ? `Published ${clock(status.published_at)}` : undefined}>
        <b>Data through {longDate(status.data_through)}</b>
        <span>{historic ? "Fixed historic extract" : running ? "Updating…" : status.published_at ? `Updated ${clock(status.published_at)}` : ""}</span>
      </div>
      {canRefresh && !historic && (
        <button className={`btn ${running ? "spinning" : ""}`} onClick={() => setOpen(true)} title="Bring the data up to now">
          <Icon name="refresh" size={17} /> {running ? `Refreshing ${mmss(rf.elapsed_s ?? 0)}` : "Refresh data"}
        </button>
      )}
      {open && (
        <Modal title="Refresh data" onClose={() => setOpen(false)}>
          {state === "idle" || (state !== "running" && !busy && state !== "done") ? (
            <>
              {state === "failed" && <p className="err" role="alert">{rf.message}</p>}
              {state === "failed" && rf.log?.length > 0 && <pre className="note" style={{ whiteSpace: "pre-wrap", maxHeight: 160, overflow: "auto" }}>{rf.log.join("\n")}</pre>}
              <p>This brings the data up to this moment: it collects everything new, cleans it, re-reads the customer text, rebuilds the warehouse and recalculates priorities and alerts.</p>
              <p className="note">It takes a few minutes. You can keep using the dashboard meanwhile; it switches to the new data when it is ready. Now showing data through <b>{longDate(status.data_through)}</b>.</p>
              <div className="row" style={{ justifyContent: "flex-end" }}>
                <button className="btn" onClick={() => setOpen(false)}>Cancel</button>
                <button className="btn primary" onClick={start} disabled={busy}>{state === "failed" ? "Try again" : "Refresh now"}</button>
              </div>
            </>
          ) : state === "done" ? (
            <>
              <p><b>Data is up to date</b> through {longDate(status.data_through)}.</p>
              <p className="note">Finished in {mmss(rf.elapsed_s ?? 0)}.</p>
              <div className="row" style={{ justifyContent: "flex-end" }}><button className="btn primary" onClick={() => setOpen(false)}>Close</button></div>
            </>
          ) : (
            <>
              <ol className="steps" aria-live="polite">
                {rf.steps.map((x, i) => (
                  <li key={x.id} className={i < stepIdx ? "done" : i === stepIdx ? "now" : ""}><i>{i < stepIdx ? "✓" : i + 1}</i>{x.label}{i === stepIdx && <span className="spin" style={{ borderColor: "var(--line)", borderTopColor: "var(--c1)", marginLeft: "auto" }} />}</li>
                ))}
              </ol>
              <p className="note">Running for {mmss(rf.elapsed_s ?? 0)}. You can close this window; the dashboard keeps working and the button shows progress.</p>
              <div className="row" style={{ justifyContent: "flex-end" }}><button className="btn" onClick={() => setOpen(false)}>Hide</button></div>
            </>
          )}
        </Modal>
      )}
    </>
  );
}
