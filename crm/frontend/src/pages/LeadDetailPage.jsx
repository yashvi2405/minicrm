import { useEffect, useMemo, useState } from "react";
import { ArrowLeft, CalendarClock, Edit3, Mail, Phone, Plus, Save, Trash2, UserRound, X } from "lucide-react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, formatDate, formatDateTime } from "../api.js";
import PageHeader from "../components/PageHeader.jsx";
import StatusBadge from "../components/StatusBadge.jsx";
import { useAuth } from "../auth.js";

const transitions = {
  NEW: ["CONTACTED", "LOST"],
  CONTACTED: ["INTERESTED", "LOST"],
  INTERESTED: ["CONVERTED", "LOST"],
  CONVERTED: [],
  LOST: [],
};

export default function LeadDetailPage() {
  const { leadId } = useParams();
  const { user } = useAuth();
  const navigate = useNavigate();
  const [lead, setLead] = useState(null);
  const [history, setHistory] = useState({ statuses: [], assignments: [] });
  const [interactions, setInteractions] = useState([]);
  const [followups, setFollowups] = useState([]);
  const [employees, setEmployees] = useState([]);
  const [editing, setEditing] = useState(false);
  const [form, setForm] = useState({});
  const [activity, setActivity] = useState({ kind: "CALL", body: "" });
  const [followup, setFollowup] = useState({ due_at: "", note: "" });
  const [error, setError] = useState("");

  async function load() {
    try {
      const tasks = [
        api(`/leads/${leadId}`),
        api(`/leads/${leadId}/history`),
        api(`/leads/${leadId}/interactions`),
        api(`/followups?lead_id=${leadId}`),
      ];
      if (user.role === "admin") tasks.push(api("/employees"));
      const [leadData, leadHistory, leadInteractions, leadFollowups, people = []] = await Promise.all(tasks);
      setLead(leadData);
      setForm({
        contact_name: leadData.contact_name,
        company: leadData.company || "",
        email: leadData.email || "",
        phone: leadData.phone || "",
        source: leadData.source || "",
        description: leadData.description || "",
        value: leadData.value,
      });
      setHistory(leadHistory);
      setInteractions(leadInteractions);
      setFollowups(leadFollowups);
      setEmployees(people.filter((item) => item.is_active));
      setError("");
    } catch (failure) {
      setError(failure.message);
    }
  }

  useEffect(() => { load(); }, [leadId]);

  const employeesById = useMemo(() => Object.fromEntries(employees.map((employee) => [employee.id, employee.full_name])), [employees]);

  async function saveLead(event) {
    event.preventDefault();
    try {
      await api(`/leads/${leadId}`, {
        method: "PATCH",
        body: { ...form, value: Number(form.value || 0) },
      });
      setEditing(false);
      await load();
    } catch (failure) {
      setError(failure.message);
    }
  }

  async function updateStatus(event) {
    event.preventDefault();
    const formData = new FormData(event.currentTarget);
    try {
      await api(`/leads/${leadId}/status`, {
        method: "POST",
        body: { status: formData.get("status"), note: formData.get("note") || null },
      });
      await load();
    } catch (failure) {
      setError(failure.message);
    }
  }

  async function assignLead(event) {
    event.preventDefault();
    const formData = new FormData(event.currentTarget);
    const assignedValue = formData.get("assigned_to_id");
    try {
      await api(`/leads/${leadId}/assign`, {
        method: "POST",
        body: { assigned_to_id: assignedValue ? Number(assignedValue) : null, note: formData.get("note") || null },
      });
      await load();
    } catch (failure) {
      setError(failure.message);
    }
  }

  async function logInteraction(event) {
    event.preventDefault();
    try {
      await api(`/leads/${leadId}/interactions`, { method: "POST", body: activity });
      setActivity({ ...activity, body: "" });
      await load();
    } catch (failure) {
      setError(failure.message);
    }
  }

  async function scheduleFollowup(event) {
    event.preventDefault();
    try {
      await api("/followups", {
        method: "POST",
        body: { lead_id: Number(leadId), due_at: new Date(followup.due_at).toISOString(), note: followup.note },
      });
      setFollowup({ due_at: "", note: "" });
      await load();
    } catch (failure) {
      setError(failure.message);
    }
  }

  async function deleteLead() {
    if (!window.confirm("Delete this lead and all its related history? This cannot be undone.")) return;
    try {
      await api(`/leads/${leadId}`, { method: "DELETE" });
      navigate("/leads");
    } catch (failure) {
      setError(failure.message);
    }
  }

  if (error && !lead) return <div className="page-error">{error}<Link to="/leads">Back to leads</Link></div>;
  if (!lead) return <div className="page-loading"><span className="spinner" />Loading lead…</div>;

  const nextStatuses = transitions[lead.status] || [];

  return (
    <>
      <div className="detail-back"><Link to="/leads"><ArrowLeft size={15} /> Back to leads</Link><span>LEAD #{String(lead.id).padStart(4, "0")}</span></div>
      {error && <div className="inline-alert" role="alert">{error}<button onClick={() => setError("")} aria-label="Dismiss"><X size={15} /></button></div>}
      <section className="panel lead-profile">
        <div className="lead-profile-main"><span className="lead-avatar">{lead.contact_name[0]?.toUpperCase()}</span><div><div className="lead-tags"><StatusBadge status={lead.status} /><span className="source-tag">{lead.source || "Unknown source"}</span></div><h1>{lead.contact_name}</h1><p>{lead.company || "Prospective student"} <span>·</span> Added {formatDate(lead.created_at)}</p></div></div>
        <div className="lead-profile-actions"><button className="button button-soft" onClick={() => setEditing((current) => !current)}><Edit3 size={15} /> {editing ? "Close editor" : "Edit details"}</button>{user.role === "admin" && <button className="button button-danger-outline" onClick={deleteLead}><Trash2 size={15} /> Delete</button>}</div>
      </section>
      <section className="contact-grid">
        <Contact icon={Mail} label="EMAIL" value={lead.email || "Not provided"} />
        <Contact icon={Phone} label="PHONE" value={lead.phone || "Not provided"} />
        <Contact icon={UserRound} label="OWNER" value={lead.assigned_to_id ? employeesById[lead.assigned_to_id] || `Employee #${lead.assigned_to_id}` : "Unassigned"} />
        <Contact icon={CalendarClock} label="ESTIMATED VALUE" value={`$${Number(lead.value).toFixed(2)}`} />
      </section>

      {editing && <section className="panel detail-edit-panel">
        <header className="panel-heading"><div><div className="eyebrow">CONTACT INFORMATION</div><h2>Edit lead details</h2></div></header>
        <form className="detail-edit-form" onSubmit={saveLead}>
          <div className="form-grid">
            <label>Contact name<input required value={form.contact_name || ""} onChange={(event) => setForm({ ...form, contact_name: event.target.value })} /></label>
            <label>School / organization<input value={form.company || ""} onChange={(event) => setForm({ ...form, company: event.target.value })} /></label>
            <label>Email<input type="email" value={form.email || ""} onChange={(event) => setForm({ ...form, email: event.target.value })} /></label>
            <label>Phone<input value={form.phone || ""} onChange={(event) => setForm({ ...form, phone: event.target.value })} /></label>
            <label>Source<input value={form.source || ""} onChange={(event) => setForm({ ...form, source: event.target.value })} /></label>
            <label>Estimated value<input type="number" min="0" step="0.01" value={form.value ?? "0"} onChange={(event) => setForm({ ...form, value: event.target.value })} /></label>
            <label className="span-two">Notes<textarea rows="3" value={form.description || ""} onChange={(event) => setForm({ ...form, description: event.target.value })} /></label>
          </div>
          <div className="modal-actions"><button className="button button-quiet" type="button" onClick={() => setEditing(false)}>Cancel</button><button className="button button-primary"><Save size={15} /> Save changes</button></div>
        </form>
      </section>}

      <div className="lead-detail-grid">
        <div className="detail-main-column">
          <section className="panel detail-card">
            <header className="panel-heading"><div><div className="eyebrow">PIPELINE</div><h2>Update lead status</h2></div><StatusBadge status={lead.status} /></header>
            <div className="pipeline-steps">{["NEW", "CONTACTED", "INTERESTED", "CONVERTED"].map((stage) => <span className={`${stage === lead.status ? "current" : ""} ${lead.status === "CONTACTED" && stage === "NEW" || lead.status === "INTERESTED" && ["NEW", "CONTACTED"].includes(stage) || lead.status === "CONVERTED" && stage !== "CONVERTED" ? "complete" : ""}`} key={stage}>{stage[0] + stage.slice(1).toLowerCase()}</span>)}</div>
            {nextStatuses.length > 0 ? <form className="inline-form" onSubmit={updateStatus}><label>Move to<select key={lead.status} name="status" defaultValue={nextStatuses[0]}>{nextStatuses.map((status) => <option value={status} key={status}>{status[0] + status.slice(1).toLowerCase()}</option>)}</select></label><label className="inline-grow">Update note<input name="note" placeholder="Optional context" /></label><button className="button button-primary">Update</button></form> : <p className="form-help">This lead is in a terminal stage.</p>}
            {user.role === "admin" && <form className="inline-form assignment-form" onSubmit={assignLead}><label>Assign to<select key={lead.assigned_to_id ?? "unassigned"} name="assigned_to_id" defaultValue={lead.assigned_to_id || ""}><option value="">Unassigned</option>{employees.map((employee) => <option key={employee.id} value={employee.id}>{employee.full_name}</option>)}</select></label><label className="inline-grow">Assignment note<input name="note" placeholder="Optional" /></label><button className="button button-soft">Assign</button></form>}
          </section>

          <section className="panel detail-card">
            <header className="panel-heading"><div><div className="eyebrow">CUSTOMER TOUCHPOINTS</div><h2>Activity timeline</h2></div></header>
            <form className="interaction-form" onSubmit={logInteraction}><select value={activity.kind} onChange={(event) => setActivity({ ...activity, kind: event.target.value })} aria-label="Interaction type"><option value="CALL">Call</option><option value="EMAIL">Email</option><option value="MEETING">Meeting</option></select><textarea rows="2" required placeholder="Write a note about this interaction…" value={activity.body} onChange={(event) => setActivity({ ...activity, body: event.target.value })} /><button className="button button-primary"><Plus size={15} /> Add activity</button></form>
            <div className="timeline">{interactions.map((item) => <article className="timeline-item" key={item.id}><span className="timeline-mark">{item.kind[0]}</span><div><div className="timeline-heading"><strong>{item.kind[0] + item.kind.slice(1).toLowerCase()}</strong><time>{formatDateTime(item.happened_at)}</time></div><p>{item.body}</p><small>Logged by employee #{item.user_id}</small></div></article>)}{interactions.length === 0 && <div className="empty-state"><strong>No activity recorded</strong><small>Log a call, email or meeting to start the timeline.</small></div>}</div>
          </section>
          <section className="panel detail-card">
            <header className="panel-heading"><div><div className="eyebrow">AUDIT TRAIL</div><h2>Lead history</h2></div></header>
            <div className="history-list">{history.statuses.map((item) => <div className="history-row" key={`s-${item.id}`}><span className="history-symbol">↗</span><span><strong>Status changed</strong><small>{item.old_status || "Created"} → {item.new_status}{item.note ? ` · ${item.note}` : ""}</small></span><time>{formatDate(item.changed_at)}</time></div>)}{history.assignments.map((item) => <div className="history-row" key={`a-${item.id}`}><span className="history-symbol history-assign">↔</span><span><strong>Lead reassigned</strong><small>{item.previous_assignee_id || "Unassigned"} → {item.new_assignee_id || "Unassigned"}{item.note ? ` · ${item.note}` : ""}</small></span><time>{formatDate(item.assigned_at)}</time></div>)}{history.statuses.length + history.assignments.length === 0 && <div className="empty-state"><strong>No history available yet</strong></div>}</div>
          </section>
        </div>
        <aside className="detail-side-column">
          <section className="panel detail-card">
            <header className="panel-heading"><div><div className="eyebrow">NEXT TOUCHPOINT</div><h2>Follow-ups</h2></div><span className="count-pill">{followups.length}</span></header>
            <form className="schedule-form" onSubmit={scheduleFollowup}><label>Date and time<input required type="datetime-local" value={followup.due_at} onChange={(event) => setFollowup({ ...followup, due_at: event.target.value })} /></label><label>Reminder<input required placeholder="What should happen next?" value={followup.note} onChange={(event) => setFollowup({ ...followup, note: event.target.value })} /></label><button className="button button-soft"><Plus size={15} /> Schedule follow-up</button></form>
            <div className="side-followup-list">{followups.map((item) => <div className="side-followup" key={item.id}><span className={`followup-dot followup-${item.status.toLowerCase()}`} /><span><strong>{item.note}</strong><small>{formatDateTime(item.due_at)} · {item.status.toLowerCase()}</small></span></div>)}{followups.length === 0 && <p className="form-help">No follow-ups scheduled yet.</p>}</div>
          </section>
          <section className="panel detail-card about-card"><div className="eyebrow">ABOUT THIS LEAD</div><h2>Notes</h2><p>{lead.description || "No additional notes have been added."}</p><div className="about-row"><span>Created</span><strong>{formatDate(lead.created_at)}</strong></div><div className="about-row"><span>Last updated</span><strong>{formatDate(lead.updated_at)}</strong></div></section>
        </aside>
      </div>
    </>
  );
}

function Contact({ icon: Icon, label, value }) {
  return <article className="contact-card"><span><Icon size={16} /></span><small>{label}</small><strong>{value}</strong></article>;
}
