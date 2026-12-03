import React, { useMemo, useState } from "react";
import { patch, post, useApi } from "../api.js";
import { Async, Card, Field, Modal, Pill, Segmented, Select, Table, dateTime } from "../components.jsx";
import { Icon } from "../icons.jsx";
import { useToast } from "../state.jsx";

const DESC = {
  viewer: "Company-wide dashboards, read only.",
  analyst: "Company-wide, plus review text and CSV downloads.",
  admin: "Everything, plus user management and monitoring.",
  dept_user: "Sees only their own department's issues and reviews.",
  dept_head: "As department user, and can mark issues pending, in process or resolved.",
};
const ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz23456789";
const generate = (n = 14) => Array.from(crypto.getRandomValues(new Uint32Array(n)), (v) => ALPHABET[v % ALPHABET.length]).join("");

function Password({ value, onChange, label = "Password" }) {
  const [show, setShow] = useState(false);
  const toast = useToast();
  const copy = () => navigator.clipboard?.writeText(value).then(() => toast("Password copied"), () => toast("Could not copy; select and copy it manually", "error"));
  return (
    <Field label={`${label} (at least 10 characters)`}>
      <div style={{ display: "flex", gap: 8 }}>
        <input type={show ? "text" : "password"} value={value} onChange={(e) => onChange(e.target.value)} autoComplete="new-password" style={{ flex: 1 }} />
        <button type="button" className="btn icon" onClick={() => setShow((s) => !s)} aria-label={show ? "Hide" : "Show"}><Icon name={show ? "eyeoff" : "eye"} /></button>
        <button type="button" className="btn" onClick={() => { onChange(generate()); setShow(true); }}><Icon name="dice" /> Generate</button>
        <button type="button" className="btn icon" onClick={copy} disabled={!value} aria-label="Copy password"><Icon name="copy" /></button>
      </div>
    </Field>
  );
}

function UserForm({ dir, user, onClose, onDone }) {
  const toast = useToast();
  const editing = !!user;
  const [f, setF] = useState({ full_name: user?.full_name ?? "", username: user?.username ?? "", role: user?.role ?? "viewer", department: user?.department ?? "", password: "" });
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const role = dir.roles.find((r) => r.role === f.role);
  const set = (k) => (v) => setF((s) => ({ ...s, [k]: v }));
  const submit = async (e) => {
    e.preventDefault(); setErr(""); setBusy(true);
    try {
      if (editing) {
        const u = await patch(`/admin/users/${user.username}`, { full_name: f.full_name, role: f.role, department: role?.department_scoped ? f.department : null });
        toast(`Saved ${u.username}`); onDone(); onClose();
      } else {
        const u = await post("/admin/users", { username: f.username, full_name: f.full_name, role: f.role, department: role?.department_scoped ? f.department : null, password: f.password });
        toast(`Created ${u.username}`); onDone({ user: u, password: f.password });
      }
    } catch (e2) { setErr(e2.message); } finally { setBusy(false); }
  };
  return (
    <Modal title={editing ? `Edit ${user.username}` : "Add a user"} onClose={onClose}>
      <form onSubmit={submit} style={{ display: "grid", gap: 14 }}>
        <Field label="Full name"><input type="text" value={f.full_name} onChange={(e) => set("full_name")(e.target.value)} maxLength={80} style={{ width: "100%" }} /></Field>
        {!editing && <Field label="User name (letters, digits . _ @ -)"><input type="text" value={f.username} onChange={(e) => set("username")(e.target.value)} autoComplete="off" style={{ width: "100%" }} /></Field>}
        <Field label="Role"><Select value={f.role} onChange={(v) => set("role")(v ?? "viewer")} options={dir.roles.map((r) => ({ value: r.role, label: r.label }))} style={{ width: "100%" }} /></Field>
        <p className="note" style={{ margin: "-6px 0 0" }}>{DESC[f.role]}</p>
        {role?.department_scoped && (
          <Field label="Department"><Select value={f.department} onChange={set("department")} options={dir.departments.map((d) => d.name)} allLabel="Choose a department…" style={{ width: "100%" }} /></Field>
        )}
        {!editing && <Password value={f.password} onChange={set("password")} />}
        {err && <p className="err" role="alert">{err}</p>}
        <div className="row" style={{ margin: 0, justifyContent: "flex-end" }}>
          <button type="button" className="btn" onClick={onClose}>Cancel</button>
          <button className="btn primary" disabled={busy || (!editing && (!f.username || f.password.length < 10)) || (role?.department_scoped && !f.department)}>{busy ? "Saving…" : editing ? "Save changes" : "Create user"}</button>
        </div>
      </form>
    </Modal>
  );
}

function Credentials({ info, onClose }) {
  const toast = useToast();
  const text = `User name: ${info.user.username}\nPassword: ${info.password}`;
  return (
    <Modal title={info.reset ? "New password set" : "User created"} onClose={onClose}>
      <p>Share these sign-in details with <b>{info.user.full_name || info.user.username}</b> ({info.user.role_label}{info.user.department ? ` · ${info.user.department}` : ""}). The password is not shown again.</p>
      <pre style={{ padding: 14, borderRadius: 14, background: "var(--grad-soft)", whiteSpace: "pre-wrap", fontSize: "1rem" }}>{text}</pre>
      <div className="row" style={{ justifyContent: "flex-end", margin: 0 }}>
        <button className="btn" onClick={() => navigator.clipboard?.writeText(text).then(() => toast("Copied"))}><Icon name="copy" /> Copy</button>
        <button className="btn primary" onClick={onClose}>Done</button>
      </div>
    </Modal>
  );
}

function ResetPassword({ user, onClose, onDone }) {
  const toast = useToast();
  const [pw, setPw] = useState(generate());
  const [busy, setBusy] = useState(false);
  const save = async () => {
    setBusy(true);
    try { const u = await patch(`/admin/users/${user.username}`, { password: pw }); onDone({ user: u, password: pw, reset: true }); } catch (e) { toast(e.message, "error"); } finally { setBusy(false); }
  };
  return (
    <Modal title={`Reset password for ${user.username}`} onClose={onClose}>
      <Password value={pw} onChange={setPw} label="New password" />
      <div className="row" style={{ justifyContent: "flex-end", marginBottom: 0 }}>
        <button className="btn" onClick={onClose}>Cancel</button>
        <button className="btn primary" disabled={busy || pw.length < 10} onClick={save}>Set password</button>
      </div>
    </Modal>
  );
}

export default function Users() {
  const toast = useToast();
  const users = useApi("/admin/users", {}, [], { ranged: false });
  const dirState = useApi("/admin/directory", {}, [], { ranged: false });
  const [q, setQ] = useState("");
  const [roleF, setRoleF] = useState("all");
  const [modal, setModal] = useState(null);

  const toggle = async (u) => {
    try { await patch(`/admin/users/${u.username}`, { disabled: !u.disabled }); toast(`${u.username} ${u.disabled ? "enabled" : "disabled"}`); users.reload(); } catch (e) { toast(e.message, "error"); }
  };
  const done = (info) => { users.reload(); setModal(info ? { creds: info } : null); };
  const rows = useMemo(() => (users.data ?? []).filter((u) => (roleF === "all" || u.role === roleF) && `${u.username} ${u.full_name} ${u.department ?? ""}`.toLowerCase().includes(q.toLowerCase())).map((u) => ({ ...u, id: u.username })), [users.data, q, roleF]);

  return (
    <Async state={dirState}>
      {(dir) => (
        <Card title="Users and roles" icon="users" lift={false} note="Admins create accounts and choose each person's role. Department users and heads see only their own department's issues."
              actions={<button className="btn primary" onClick={() => setModal({ form: true })}><Icon name="plus" /> Add user</button>}>
          <div className="row">
            <Field label="Search"><input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Name, user name or department" /></Field>
            <Field label="Role"><Segmented value={roleF} onChange={setRoleF} label="Role filter" options={[{ value: "all", label: "All" }, ...dir.roles.map((r) => ({ value: r.role, label: r.label }))]} /></Field>
          </div>
          <Async state={users}>
            {() => (
              <Table initialSort={{ key: "username", dir: "asc" }} rows={rows} empty="No users match." columns={[
                { key: "username", label: "User", render: (u) => <><b>{u.full_name || u.username}</b><div className="note" style={{ margin: 0 }}>@{u.username}</div></> },
                { key: "role", label: "Role", render: (u) => <Pill s="role">{u.role_label}</Pill> },
                { key: "department", label: "Department", render: (u) => u.department ?? "All (company-wide)" },
                { key: "disabled", label: "Status", render: (u) => <Pill s={u.disabled ? "ALERT" : "OK"}>{u.disabled ? "Disabled" : "Active"}</Pill> },
                { key: "created", label: "Created", render: (u) => <>{dateTime(u.created)}{u.created_by ? <div className="note" style={{ margin: 0 }}>by {u.created_by}</div> : null}</> },
                { key: "act", label: "", sortable: false, render: (u) => (
                  <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                    <button className="btn" onClick={() => setModal({ form: true, user: u })}><Icon name="edit" size={15} /> Edit</button>
                    <button className="btn" onClick={() => setModal({ reset: u })}><Icon name="key" size={15} /> Password</button>
                    <button className="btn" onClick={() => toggle(u)}>{u.disabled ? "Enable" : "Disable"}</button>
                  </div>) },
              ]} />
            )}
          </Async>
          {modal?.form && <UserForm dir={dir} user={modal.user} onClose={() => setModal(null)} onDone={done} />}
          {modal?.reset && <ResetPassword user={modal.reset} onClose={() => setModal(null)} onDone={done} />}
          {modal?.creds && <Credentials info={modal.creds} onClose={() => setModal(null)} />}
        </Card>
      )}
    </Async>
  );
}
