// Thin client for the VoiceSageAI API. The session token (never the password) lives in sessionStorage.
import { useEffect, useState } from "react";
import { useRange, useVersion } from "./state.jsx";

const BASE = "/api/v1";
const KEY = "voicesage_session";
// Answers are kept for two minutes and shared by everything asking for the same thing at the same moment, so going back to a page
// is instant. Anything that changes data (a POST/PATCH, a refresh, signing in or out) empties the cache.
const TTL = 120000;
const cache = new Map();
const inflight = new Map();
export const clearCache = () => { cache.clear(); inflight.clear(); };

export const getKey = () => { try { return sessionStorage.getItem(KEY) || ""; } catch { return ""; } };
export const setKey = (k) => { clearCache(); try { k ? sessionStorage.setItem(KEY, k) : sessionStorage.removeItem(KEY); } catch { /* private mode */ } };
// Which dataset the person is looking at (simulated or real). Switching reloads the page, so this is read once at start.
const DS_KEY = "vs_dataset";
export const getDataset = () => { try { return localStorage.getItem(DS_KEY) || ""; } catch { return ""; } };
export const setDataset = (id) => { clearCache(); try { id ? localStorage.setItem(DS_KEY, id) : localStorage.removeItem(DS_KEY); } catch { /* private mode */ } };
const headers = (json) => ({
  ...(getKey() ? { Authorization: `Bearer ${getKey()}` } : {}),
  ...(getDataset() ? { "X-Dataset": getDataset() } : {}),
  ...(json ? { "Content-Type": "application/json" } : {}),
});

export class ApiError extends Error {
  constructor(status, message, retryAfter) { super(message); this.status = status; this.retryAfter = retryAfter; }
}

const qs = (params = {}) => {
  const q = new URLSearchParams(Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== ""));
  return q.toString() ? "?" + q : "";
};

async function request(method, path, { params = {}, body } = {}) {
  const res = await fetch(`${BASE}${path}${qs(params)}`, { method, headers: headers(body !== undefined), body: body === undefined ? undefined : JSON.stringify(body) });
  if (!res.ok) {
    let detail = res.statusText;
    try { const j = await res.json(); detail = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail); } catch { /* not json */ }
    if (res.status === 404 && detail === "unknown dataset" && getDataset()) { setDataset(""); location.reload(); }  // a remembered dataset that no longer exists
    throw new ApiError(res.status, detail, res.headers.get("Retry-After"));
  }
  return res.json();
}

const keyOf = (path, params) => `${getKey()}|${getDataset()}|${path}${qs(params)}`;
/** The cached answer when it is still fresh, else undefined. */
export const peek = (path, params) => { const h = cache.get(keyOf(path, params)); return h && Date.now() - h.t < TTL ? h.data : undefined; };

export function get(path, params, { fresh = false } = {}) {
  const k = keyOf(path, params);
  const hit = cache.get(k);
  if (!fresh && hit && Date.now() - hit.t < TTL) return Promise.resolve(hit.data);
  if (!fresh && inflight.has(k)) return inflight.get(k);
  const p = request("GET", path, { params }).then((d) => { cache.set(k, { t: Date.now(), data: d }); return d; }).finally(() => { if (inflight.get(k) === p) inflight.delete(k); });
  if (!fresh) inflight.set(k, p);
  return p;
}
const change = (method) => (path, body, params) => request(method, path, { body, params }).then((r) => { clearCache(); return r; });
export const post = change("POST");
export const patch = (path, body) => change("PATCH")(path, body);
export const login = (username, password) => post("/login", { username, password });
export const logout = async () => { try { await post("/logout", {}); } catch { /* the session expires by itself */ } };

/** Load data. By default the chosen date range is added to the request and the data reloads when it changes. */
export function useApi(path, params = {}, deps = [], { ranged = true } = {}) {
  const range = useRange();
  const version = useVersion();
  const all = ranged && range ? { ...params, from: range.from, to: range.to } : params;
  const [state, setState] = useState(() => { const d = peek(path, all); return d !== undefined ? { data: d, error: null, loading: false } : { data: null, error: null, loading: true }; });
  const [nonce, setNonce] = useState(0);
  const key = JSON.stringify(all);
  useEffect(() => {
    let live = true;
    const hit = peek(path, all);
    if (hit !== undefined) { setState({ data: hit, error: null, loading: false }); return undefined; }
    setState((s) => ({ ...s, loading: true, error: null }));
    get(path, all)
      .then((data) => live && setState({ data, error: null, loading: false }))
      .catch((error) => live && setState((s) => ({ data: error.status === 401 ? null : s.data, error, loading: false })));
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path, key, nonce, version, ...deps]);
  return { ...state, reload: () => { clearCache(); setNonce((n) => n + 1); } };
}

/** Download a CSV through fetch so the Authorization header can be sent (a plain link cannot). */
export async function downloadCsv(table, params = {}) {
  const res = await fetch(`${BASE}/export/${table}.csv${qs(params)}`, { headers: headers() });
  if (!res.ok) throw new ApiError(res.status, `${res.status} ${res.statusText}`);
  const url = URL.createObjectURL(await res.blob());
  const a = document.createElement("a");
  a.href = url;
  a.download = `${table}.csv`;
  a.click();
  URL.revokeObjectURL(url);
}
