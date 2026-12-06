import { useEffect, useMemo, useState } from "react";
import { ArrowRight, Columns3, Plus, RefreshCw, X } from "lucide-react";
import { Link } from "react-router-dom";
import { api, formatDate } from "../api.js";
import PageHeader from "../components/PageHeader.jsx";
import StatusBadge from "../components/StatusBadge.jsx";
import { useAuth } from "../auth.js";

const columns = [
  { status: "NEW", title: "New", color: "board-blue" },
  { status: "CONTACTED", title: "Contacted", color: "board-amber" },
  { status: "INTERESTED", title: "Interested", color: "board-purple" },
  { status: "CONVERTED", title: "Converted", color: "board-green" },
  { status: "LOST", title: "Lost", color: "board-red" },
];

const transitions = {
  NEW: ["CONTACTED", "LOST"],
  CONTACTED: ["INTERESTED", "LOST"],
  INTERESTED: ["CONVERTED", "LOST"],
  CONVERTED: [],
  LOST: [],
};

export default function KanbanPage() {
  const { user } = useAuth();
  const [leads, setLeads] = useState([]);
  const [employees, setEmployees] = useState([]);
  const [draggedLeadId, setDraggedLeadId] = useState(null);
  const [dropStatus, setDropStatus] = useState("");
  const [movingId, setMovingId] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function load() {
    setLoading(true);
    try {
      const [firstPage, employeeData] = await Promise.all([
        api("/leads?page=1&page_size=100"),
        user.role === "admin" ? api("/employees") : Promise.resolve([]),
      ]);
      const remainingPages = await Promise.all(
        Array.from({ length: Math.max(0, firstPage.pages - 1) }, (_, index) =>
          api(`/leads?page=${index + 2}&page_size=100`),
        ),
      );
      setLeads([...firstPage.items, ...remainingPages.flatMap((page) => page.items)]);
      setEmployees(employeeData);
      setError("");
    } catch (failure) {
      setError(failure.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { load(); }, []);

  const employeesById = useMemo(
    () => Object.fromEntries(employees.map((employee) => [employee.id, employee.full_name])),
    [employees],
  );
  const leadsByStatus = useMemo(
    () => Object.fromEntries(columns.map(({ status }) => [status, leads.filter((lead) => lead.status === status)])),
    [leads],
  );

  async function moveLead(lead, nextStatus) {
    if (!transitions[lead.status]?.includes(nextStatus) || movingId !== null) return;
    setMovingId(lead.id);
    setError("");
    try {
      await api(`/leads/${lead.id}/status`, {
        method: "POST",
        body: { status: nextStatus },
      });
      await load();
    } catch (failure) {
      setError(failure.message);
    } finally {
      setMovingId(null);
      setDraggedLeadId(null);
      setDropStatus("");
    }
  }

  function dragOver(event, status) {
    if (draggedLeadId === null) return;
    const lead = leads.find((item) => item.id === draggedLeadId);
    if (!lead || !transitions[lead.status]?.includes(status)) return;
    event.preventDefault();
    setDropStatus(status);
  }

  function drop(event, status) {
    event.preventDefault();
    const lead = leads.find((item) => item.id === draggedLeadId);
    if (lead) moveLead(lead, status);
    setDropStatus("");
  }

  return (
    <>
      <PageHeader
        eyebrow="PIPELINE AT A GLANCE"
        title="Kanban board"
        description="Move leads through the pipeline. Stage changes are saved to the lead history."
        action={<div className="lead-heading-actions"><Link className="button button-soft" to="/leads"><ArrowRight size={15} /> List view</Link><button className="button button-quiet" onClick={load} disabled={loading}><RefreshCw size={14} /> Refresh</button><Link className="button button-primary" to="/leads?create=true"><Plus size={16} /> Add a lead</Link></div>}
      />
      {error && <div className="inline-alert" role="alert">{error}<button onClick={() => setError("")} aria-label="Dismiss"><X size={15} /></button></div>}
      {loading ? <div className="page-loading"><span className="spinner" />Loading pipeline…</div> : (
        <section className="kanban-board" aria-label="Lead pipeline board">
          {columns.map(({ status, title, color }) => (
            <section
              className={`kanban-column ${dropStatus === status ? "kanban-column-target" : ""}`}
              key={status}
              onDragOver={(event) => dragOver(event, status)}
              onDragLeave={(event) => {
                if (!event.currentTarget.contains(event.relatedTarget)) setDropStatus("");
              }}
              onDrop={(event) => drop(event, status)}
              aria-label={`${title}: ${leadsByStatus[status].length} leads`}
            >
              <header className="kanban-column-heading">
                <span className={`kanban-stage-dot ${color}`} />
                <h2>{title}</h2>
                <span className="count-pill">{leadsByStatus[status].length}</span>
              </header>
              <div className="kanban-cards">
                {leadsByStatus[status].map((lead) => (
                  <article
                    className={`kanban-card ${draggedLeadId === lead.id ? "kanban-card-dragging" : ""}`}
                    key={lead.id}
                    draggable={transitions[lead.status].length > 0}
                    onDragStart={(event) => {
                      event.dataTransfer.effectAllowed = "move";
                      event.dataTransfer.setData("text/plain", String(lead.id));
                      setDraggedLeadId(lead.id);
                    }}
                    onDragEnd={() => {
                      setDraggedLeadId(null);
                      setDropStatus("");
                    }}
                  >
                    <div className="kanban-card-top"><StatusBadge status={lead.status} /><span>#{String(lead.id).padStart(4, "0")}</span></div>
                    <Link className="kanban-card-title" to={`/leads/${lead.id}`}>{lead.contact_name}</Link>
                    <p className="kanban-card-company">{lead.company || "Prospective student"}</p>
                    <div className="kanban-card-meta"><span className="source-tag">{lead.source || "Unknown source"}</span><strong>${Number(lead.value).toFixed(2)}</strong></div>
                    <div className="kanban-card-footer"><span>{lead.assigned_to_id ? employeesById[lead.assigned_to_id] || "Assigned" : "Unassigned"}</span><time>{formatDate(lead.updated_at, { month: "short", day: "numeric" })}</time></div>
                    {transitions[lead.status].length > 0 && <label className="kanban-move">
                      <span className="visually-hidden">Move {lead.contact_name} to another stage</span>
                      <select
                        aria-label={`Move ${lead.contact_name} to another stage`}
                        value=""
                        disabled={movingId !== null}
                        onChange={(event) => event.target.value && moveLead(lead, event.target.value)}
                      >
                        <option value="" disabled>Move to…</option>
                        {transitions[lead.status].map((nextStatus) => <option value={nextStatus} key={nextStatus}>{columns.find((column) => column.status === nextStatus)?.title}</option>)}
                      </select>
                    </label>}
                  </article>
                ))}
                {leadsByStatus[status].length === 0 && <div className="kanban-empty">{status === "NEW" ? <Columns3 size={17} /> : null}<span>{status === "NEW" ? "New leads will appear here" : "No leads in this stage"}</span></div>}
              </div>
            </section>
          ))}
        </section>
      )}
    </>
  );
}
