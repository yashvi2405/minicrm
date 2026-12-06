import { useEffect, useMemo, useState } from "react";
import { BellRing, CalendarClock, Check, Plus, X } from "lucide-react";
import { Link } from "react-router-dom";
import { api, formatDateTime } from "../api.js";
import PageHeader from "../components/PageHeader.jsx";
import StatusBadge from "../components/StatusBadge.jsx";

const blankFollowup = { lead_id: "", due_at: "", note: "" };

export default function FollowupsPage() {
  const [followups, setFollowups] = useState([]);
  const [leadNames, setLeadNames] = useState({});
  const [leads, setLeads] = useState([]);
  const [form, setForm] = useState(blankFollowup);
  const [showForm, setShowForm] = useState(false);
  const [filter, setFilter] = useState("ALL");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function load() {
    try {
      const [items, leadPage] = await Promise.all([
        api("/followups"),
        api("/leads?page=1&page_size=100"),
      ]);
      const nameMap = Object.fromEntries(leadPage.items.map((lead) => [lead.id, lead.contact_name]));
      setFollowups(items);
      setLeads(leadPage.items);
      setLeadNames(nameMap);
      setError("");
    } catch (failure) {
      setError(failure.message);
    }
  }

  useEffect(() => { load(); }, []);

  const now = new Date();
  const counts = useMemo(() => ({
    total: followups.length,
    pending: followups.filter((item) => item.status === "PENDING").length,
    completed: followups.filter((item) => item.status === "COMPLETED").length,
    overdue: followups.filter((item) => item.status === "PENDING" && new Date(item.due_at) < now).length,
  }), [followups]);
  const visible = followups.filter((item) => {
    if (filter === "OVERDUE") return item.status === "PENDING" && new Date(item.due_at) < now;
    if (filter === "UPCOMING") return item.status === "PENDING" && new Date(item.due_at) >= now;
    return filter === "ALL" || item.status === filter;
  });

  async function createFollowup(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api("/followups", {
        method: "POST",
        body: { lead_id: Number(form.lead_id), due_at: new Date(form.due_at).toISOString(), note: form.note },
      });
      setForm(blankFollowup);
      setShowForm(false);
      await load();
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  }

  async function changeStatus(id, action) {
    try {
      await api(`/followups/${id}/${action}`, { method: "POST" });
      await load();
    } catch (failure) {
      setError(failure.message);
    }
  }

  return (
    <>
      <PageHeader eyebrow="KEEP THE CONVERSATION GOING" title="Follow-ups" description="Make sure no prospective student is left waiting." action={<button className="button button-primary" onClick={() => setShowForm(true)}><Plus size={17} /> Schedule follow-up</button>} />
      {error && <div className="inline-alert" role="alert">{error}<button onClick={() => setError("")} aria-label="Dismiss"><X size={15} /></button></div>}
      <section className="followup-summary-grid">
        <SummaryCard icon={CalendarClock} label="All reminders" value={counts.total} />
        <SummaryCard icon={BellRing} label="Pending" value={counts.pending} />
        <SummaryCard icon={Check} label="Completed" value={counts.completed} />
        <SummaryCard icon={X} label="Overdue" value={counts.overdue} danger />
      </section>
      <section className="panel">
        <header className="leads-panel-top followups-top"><div><h2>Reminder schedule <span className="count-pill">{visible.length}</span></h2><p>Overdue reminders are highlighted automatically.</p></div>
          <div className="filter-tabs" role="group" aria-label="Filter follow-ups">{["ALL", "UPCOMING", "OVERDUE", "COMPLETED", "CANCELLED"].map((item) => <button className={filter === item ? "filter-tab active" : "filter-tab"} onClick={() => setFilter(item)} key={item}>{item[0] + item.slice(1).toLowerCase()}</button>)}</div>
        </header>
        <div className="table-scroll"><table className="data-table">
          <thead><tr><th>DATE & TIME</th><th>LEAD</th><th>REMINDER</th><th>STATUS</th><th>ACTIONS</th></tr></thead>
          <tbody>{visible.map((item) => {
            const overdue = item.status === "PENDING" && new Date(item.due_at) < now;
            return <tr className={overdue ? "row-overdue" : ""} key={item.id}>
              <td><strong>{formatDateTime(item.due_at)}</strong>{overdue && <small className="cell-caption overdue-caption">Overdue</small>}</td>
              <td><Link className="table-link" to={`/leads/${item.lead_id}`}>{leadNames[item.lead_id] || `Lead #${item.lead_id}`}</Link></td>
              <td>{item.note}</td>
              <td>{overdue ? <span className="status-badge status-LOST">Overdue</span> : <StatusBadge status={item.status} />}</td>
              <td>{item.status === "PENDING" ? <div className="row-actions"><button className="button button-soft button-small" onClick={() => changeStatus(item.id, "complete")}>Complete</button><button className="icon-action danger-action" title="Cancel follow-up" onClick={() => changeStatus(item.id, "cancel")}><X size={15} /></button></div> : <span className="cell-caption">—</span>}</td>
            </tr>;
          })}
          {visible.length === 0 && <tr><td colSpan="5"><div className="empty-state"><span className="empty-mark">◷</span><strong>No reminders in this view</strong><small>Schedule a follow-up to plan your next contact.</small><button className="button button-soft" onClick={() => setShowForm(true)}><Plus size={15} /> Schedule one</button></div></td></tr>}
          </tbody>
        </table></div>
      </section>
      {showForm && <div className="modal-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) setShowForm(false); }}>
        <section className="modal-card" role="dialog" aria-modal="true" aria-labelledby="create-followup-title">
          <header className="modal-heading"><div><div className="eyebrow">NEXT TOUCHPOINT</div><h2 id="create-followup-title">Schedule a follow-up</h2></div><button className="icon-action" onClick={() => setShowForm(false)} aria-label="Close"><X size={18} /></button></header>
          <form onSubmit={createFollowup} className="modal-form">
            <div className="form-grid">
              <label className="span-two">Lead<select required value={form.lead_id} onChange={(event) => setForm({ ...form, lead_id: event.target.value })}><option value="">Select a lead</option>{leads.map((lead) => <option value={lead.id} key={lead.id}>{lead.contact_name}{lead.company ? ` · ${lead.company}` : ""}</option>)}</select></label>
              <label className="span-two">Date and time<input required type="datetime-local" value={form.due_at} onChange={(event) => setForm({ ...form, due_at: event.target.value })} /></label>
              <label className="span-two">Reminder note<input required value={form.note} onChange={(event) => setForm({ ...form, note: event.target.value })} placeholder="What should happen next?" /></label>
            </div>
            <div className="modal-actions"><button type="button" className="button button-quiet" onClick={() => setShowForm(false)}>Cancel</button><button disabled={busy} className="button button-primary">{busy ? "Saving…" : "Schedule reminder"}</button></div>
          </form>
        </section>
      </div>}
    </>
  );
}

function SummaryCard({ icon: Icon, label, value, danger = false }) {
  return <article className="summary-mini"><span className={`summary-mini-icon ${danger ? "tone-red" : ""}`}><Icon size={17} /></span><span><small>{label}</small><strong className={danger && value ? "danger-number" : ""}>{value}</strong></span></article>;
}
