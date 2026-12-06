import { useEffect, useRef, useState } from "react";
import { ArrowRight, Download, ExternalLink, Plus, Search, SlidersHorizontal, Trash2, Upload, X } from "lucide-react";
import { Link, useSearchParams } from "react-router-dom";
import { api, formatDate } from "../api.js";
import { useAuth } from "../auth.js";
import PageHeader from "../components/PageHeader.jsx";
import StatusBadge from "../components/StatusBadge.jsx";

const emptyLead = {
  contact_name: "",
  company: "",
  email: "",
  phone: "",
  source: "",
  description: "",
  value: "0",
  assigned_to_id: "",
};

export default function LeadsPage() {
  const { user } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const [filters, setFilters] = useState({
    q: searchParams.get("q") || "",
    status: searchParams.get("status") || "",
    source: searchParams.get("source") || "",
    assigned_to_id: searchParams.get("assigned_to_id") || "",
  });
  const [results, setResults] = useState({ items: [], total: 0, page: 1, pages: 0 });
  const [employees, setEmployees] = useState([]);
  const [showCreate, setShowCreate] = useState(searchParams.get("create") === "true");
  const [showImport, setShowImport] = useState(false);
  const [form, setForm] = useState(emptyLead);
  const [csvFile, setCsvFile] = useState(null);
  const csvInputRef = useRef(null);
  const [importResult, setImportResult] = useState(null);
  const [importBusy, setImportBusy] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function load(page = 1, activeFilters = filters) {
    const params = new URLSearchParams({ page: String(page), page_size: "20" });
    Object.entries(activeFilters).forEach(([key, value]) => value && params.set(key, value));
    try {
      const [pageData, employeeData] = await Promise.all([
        api(`/leads?${params}`),
        user.role === "admin" ? api("/employees") : Promise.resolve([]),
      ]);
      setResults(pageData);
      setEmployees(employeeData.filter((employee) => employee.is_active));
      setError("");
    } catch (failure) {
      setError(failure.message);
    }
  }

  useEffect(() => {
    load(Number(searchParams.get("page") || 1));
  }, []);

  function updateForm(event) {
    setForm({ ...form, [event.target.name]: event.target.value });
  }

  async function createLead(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    const payload = {
      ...form,
      value: Number(form.value || 0),
      assigned_to_id: form.assigned_to_id ? Number(form.assigned_to_id) : null,
    };
    Object.keys(payload).forEach((key) => {
      if (payload[key] === "") payload[key] = null;
    });
    try {
      await api("/leads", { method: "POST", body: payload });
      setForm(emptyLead);
      setShowCreate(false);
      await load(1);
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  }

  async function applyFilters(event) {
    event.preventDefault();
    const next = new URLSearchParams();
    Object.entries(filters).forEach(([key, value]) => value && next.set(key, value));
    setSearchParams(next);
    await load(1, filters);
  }

  async function deleteLead(leadId) {
    if (!window.confirm("Delete this lead and its history? This cannot be undone.")) return;
    try {
      await api(`/leads/${leadId}`, { method: "DELETE" });
      await load(results.page);
    } catch (failure) {
      setError(failure.message);
    }
  }

  async function importCsv(event) {
    event.preventDefault();
    if (!csvFile) return;
    setImportBusy(true);
    setError("");
    setImportResult(null);
    const body = new FormData();
    body.append("file", csvFile);
    try {
      const result = await api("/leads/import", { method: "POST", body });
      setImportResult(result);
      setCsvFile(null);
      if (csvInputRef.current) csvInputRef.current.value = "";
      await load(1);
    } catch (failure) {
      setError(failure.message);
    } finally {
      setImportBusy(false);
    }
  }

  return (
    <>
      <PageHeader eyebrow="RELATIONSHIP PIPELINE" title="Leads" description="Keep every prospective student and next step in one place." action={<div className="lead-heading-actions"><Link className="button button-soft" to="/kanban"><SlidersHorizontal size={15} /> Board view</Link><a className="button button-soft" href="/enquiry" target="_blank" rel="noopener noreferrer"><ExternalLink size={14} /> Public form</a><button className="button button-soft" onClick={() => { setImportResult(null); setShowImport(true); }}><Upload size={15} /> Import CSV</button><button className="button button-primary" onClick={() => setShowCreate(true)}><Plus size={17} /> Add a lead</button></div>} />
      {error && <div className="inline-alert" role="alert">{error}<button onClick={() => setError("")} aria-label="Dismiss"><X size={15} /></button></div>}

      <section className="panel leads-panel">
        <div className="leads-panel-top">
          <div><h2>All leads <span className="count-pill">{results.total}</span></h2><p>Search, filter and open a lead to see its complete history.</p></div>
          <span className="list-meta"><SlidersHorizontal size={15} /> Showing {results.items.length} records</span>
        </div>
        <form className="filters-bar" onSubmit={applyFilters}>
          <label className="search-field"><Search size={16} /><input placeholder="Search name, company, email or phone" value={filters.q} onChange={(event) => setFilters({ ...filters, q: event.target.value })} /></label>
          <select aria-label="Filter by status" value={filters.status} onChange={(event) => setFilters({ ...filters, status: event.target.value })}>
            <option value="">All statuses</option>
            {["NEW", "CONTACTED", "INTERESTED", "CONVERTED", "LOST"].map((status) => <option key={status} value={status}>{status[0] + status.slice(1).toLowerCase()}</option>)}
          </select>
          <input aria-label="Filter by source" placeholder="Source" value={filters.source} onChange={(event) => setFilters({ ...filters, source: event.target.value })} />
          {user.role === "admin" && <select aria-label="Filter by owner" value={filters.assigned_to_id} onChange={(event) => setFilters({ ...filters, assigned_to_id: event.target.value })}><option value="">All owners</option>{employees.map((employee) => <option value={employee.id} key={employee.id}>{employee.full_name}</option>)}</select>}
          <button className="button button-soft" type="submit">Apply</button>
          <button className="button button-quiet" type="button" onClick={() => { const clean = { q: "", status: "", source: "", assigned_to_id: "" }; setFilters(clean); setSearchParams({}); load(1, clean); }}>Reset</button>
        </form>

        <div className="table-scroll">
          <table className="data-table leads-table">
            <thead><tr><th>CONTACT</th><th>ORGANIZATION</th><th>SOURCE</th><th>STATUS</th><th>OWNER</th><th>UPDATED</th><th /></tr></thead>
            <tbody>
              {results.items.map((lead) => <tr key={lead.id}>
                <td><Link className="table-link" to={`/leads/${lead.id}`}>{lead.contact_name}</Link><small className="cell-caption">{lead.email || lead.phone || "No contact details"}</small></td>
                <td>{lead.company || "—"}<small className="cell-caption">${Number(lead.value).toFixed(2)} est. value</small></td>
                <td><span className="source-tag">{lead.source || "Unknown"}</span></td>
                <td><StatusBadge status={lead.status} /></td>
                <td>{employees.find((employee) => employee.id === lead.assigned_to_id)?.full_name || (lead.assigned_to_id ? `Employee #${lead.assigned_to_id}` : "Unassigned")}</td>
                <td>{formatDate(lead.updated_at)}</td>
                <td><div className="row-actions"><Link className="icon-action" to={`/leads/${lead.id}`} aria-label={`Open ${lead.contact_name}`}><ArrowRight size={16} /></Link>{user.role === "admin" && <button className="icon-action danger-action" onClick={() => deleteLead(lead.id)} aria-label={`Delete ${lead.contact_name}`}><Trash2 size={15} /></button>}</div></td>
              </tr>)}
              {results.items.length === 0 && <tr><td colSpan="7"><div className="empty-state"><span className="empty-mark">◎</span><strong>{results.total ? "No leads match those filters" : "Your pipeline starts here"}</strong><small>{results.total ? "Try a different search or reset your filters." : "Create a lead to start organizing prospective students."}</small><button className="button button-soft" onClick={() => setShowCreate(true)}><Plus size={15} /> Add your first lead</button></div></td></tr>}
            </tbody>
          </table>
        </div>
        <footer className="pagination-bar"><span>Page {results.page} of {results.pages || 1} <span className="muted">· {results.total} leads</span></span><div><button className="button button-quiet" disabled={results.page <= 1} onClick={() => load(results.page - 1)}>Previous</button><button className="button button-quiet" disabled={results.page >= results.pages} onClick={() => load(results.page + 1)}>Next</button></div></footer>
      </section>

      {showCreate && <div className="modal-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) setShowCreate(false); }}>
        <section className="modal-card" role="dialog" aria-modal="true" aria-labelledby="create-lead-title">
          <header className="modal-heading"><div><div className="eyebrow">NEW ENQUIRY</div><h2 id="create-lead-title">Add a lead</h2></div><button className="icon-action" onClick={() => setShowCreate(false)} aria-label="Close"><X size={18} /></button></header>
          <form onSubmit={createLead} className="modal-form">
            <div className="form-grid">
              <label>Contact name *<input name="contact_name" required value={form.contact_name} onChange={updateForm} placeholder="Student name" /></label>
              <label>School / organization<input name="company" value={form.company} onChange={updateForm} placeholder="Optional" /></label>
              <label>Email<input name="email" type="email" value={form.email} onChange={updateForm} placeholder="student@example.com" /></label>
              <label>Phone<input name="phone" value={form.phone} onChange={updateForm} placeholder="Phone number" /></label>
              <label>Lead source<input name="source" value={form.source} onChange={updateForm} placeholder="Website, referral..." /></label>
              <label>Estimated value<input name="value" type="number" min="0" step="0.01" value={form.value} onChange={updateForm} /></label>
              {user.role === "admin" && <label>Assign to<select name="assigned_to_id" value={form.assigned_to_id} onChange={updateForm}><option value="">Unassigned</option>{employees.map((employee) => <option value={employee.id} key={employee.id}>{employee.full_name}</option>)}</select></label>}
              <label className="span-two">Notes<textarea name="description" rows="3" value={form.description} onChange={updateForm} placeholder="Anything your team should know?" /></label>
            </div>
            <div className="modal-actions"><button className="button button-quiet" type="button" onClick={() => setShowCreate(false)}>Cancel</button><button className="button button-primary" disabled={busy}>{busy ? "Saving…" : "Save lead"}</button></div>
          </form>
        </section>
      </div>}

      {showImport && <div className="modal-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) setShowImport(false); }}>
        <section className="modal-card import-modal" role="dialog" aria-modal="true" aria-labelledby="import-leads-title">
          <header className="modal-heading"><div><div className="eyebrow">BULK ADD</div><h2 id="import-leads-title">Import leads from CSV</h2></div><button className="icon-action" onClick={() => setShowImport(false)} aria-label="Close"><X size={18} /></button></header>
          <div className="import-instructions">
            <p>Upload a UTF-8 <code>.csv</code> file with a <code>contact_name</code> column. Other supported columns: <code>company</code>, <code>email</code>, <code>phone</code>, <code>source</code>, <code>description</code>, and <code>value</code>.</p>
            <p>Valid rows are added as new leads. Existing or repeated emails are skipped, as are invalid rows. The limit is 500 rows and 2 MB per file.</p>
            <a className="sample-download" href="/sample-leads.csv" download><Download size={14} /> Download a synthetic sample CSV</a>
          </div>
          <form onSubmit={importCsv} className="modal-form">
            <label className="csv-file-label">Choose CSV file<input ref={csvInputRef} type="file" accept=".csv,text/csv" required onChange={(event) => setCsvFile(event.target.files?.[0] || null)} /></label>
            {importResult && <section className="import-results" aria-live="polite">
              <strong>Import complete</strong>
              <p>{importResult.created} added · {importResult.duplicates} duplicate{importResult.duplicates === 1 ? "" : "s"} skipped · {importResult.invalid} invalid row{importResult.invalid === 1 ? "" : "s"}</p>
              {importResult.results.filter((item) => item.status !== "created").length > 0 && <ul>{importResult.results.filter((item) => item.status !== "created").map((item) => <li key={`${item.row}-${item.status}`}>Row {item.row}: {item.message}</li>)}</ul>}
            </section>}
            <div className="modal-actions"><button className="button button-quiet" type="button" onClick={() => setShowImport(false)}>Close</button><button className="button button-primary" disabled={importBusy || !csvFile}><Upload size={14} /> {importBusy ? "Importing…" : "Import leads"}</button></div>
          </form>
        </section>
      </div>}
    </>
  );
}
