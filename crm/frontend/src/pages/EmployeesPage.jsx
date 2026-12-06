import { useEffect, useState } from "react";
import { Check, Plus, UserRound, UsersRound, X } from "lucide-react";
import { api, formatDate } from "../api.js";
import PageHeader from "../components/PageHeader.jsx";

const blankEmployee = { full_name: "", email: "", password: "" };

export default function EmployeesPage() {
  const [employees, setEmployees] = useState([]);
  const [stats, setStats] = useState([]);
  const [form, setForm] = useState(blankEmployee);
  const [showForm, setShowForm] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function load() {
    try {
      const [people, performance] = await Promise.all([
        api("/employees"),
        api("/analytics/employees"),
      ]);
      setEmployees(people);
      setStats(performance);
    } catch (failure) {
      setError(failure.message);
    }
  }

  useEffect(() => { load(); }, []);

  async function createEmployee(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api("/employees", { method: "POST", body: form });
      setForm(blankEmployee);
      setShowForm(false);
      await load();
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  }

  async function toggleActive(employee) {
    try {
      await api(`/employees/${employee.id}/active?active=${!employee.is_active}`, { method: "PATCH" });
      await load();
    } catch (failure) {
      setError(failure.message);
    }
  }

  const activeCount = employees.filter((person) => person.is_active).length;
  const totalLeads = stats.reduce((sum, item) => sum + item.total_leads, 0);
  const totalConverted = stats.reduce((sum, item) => sum + item.converted_leads, 0);

  return (
    <>
      <PageHeader eyebrow="PEOPLE & PERMISSIONS" title="Team members" description="Manage counsellor accounts, ownership and team performance." action={<button className="button button-primary" onClick={() => setShowForm(true)}><Plus size={17} /> Add a team member</button>} />
      {error && <div className="inline-alert" role="alert">{error}<button onClick={() => setError("")} aria-label="Dismiss"><X size={15} /></button></div>}
      <section className="followup-summary-grid">
        <Summary icon={UsersRound} label="Total counsellors" value={employees.length} />
        <Summary icon={Check} label="Active accounts" value={activeCount} />
        <Summary icon={UserRound} label="Assigned leads" value={totalLeads} />
        <Summary icon={Check} label="Converted" value={totalConverted} />
      </section>
      <section className="panel">
        <header className="leads-panel-top"><div><h2>Counsellor accounts <span className="count-pill">{employees.length}</span></h2><p>Lead allocations and conversion performance by employee.</p></div></header>
        <div className="table-scroll"><table className="data-table">
          <thead><tr><th>TEAM MEMBER</th><th>ACCOUNT</th><th>LEADS</th><th>CONVERTED</th><th>CONVERSION RATE</th><th>JOINED</th><th /></tr></thead>
          <tbody>{employees.map((employee) => {
            const performance = stats.find((item) => item.employee_id === employee.id);
            return <tr key={employee.id}>
              <td><div className="person-cell"><span className="person-avatar">{employee.full_name[0]?.toUpperCase()}</span><span><strong>{employee.full_name}</strong><small>{employee.email}</small></span></div></td>
              <td><span className={`account-status ${employee.is_active ? "is-active" : "is-inactive"}`}><i />{employee.is_active ? "Active" : "Inactive"}</span></td>
              <td><strong>{performance?.total_leads || 0}</strong></td>
              <td><strong>{performance?.converted_leads || 0}</strong></td>
              <td><span className="rate-tag">{performance?.conversion_rate || 0}%</span></td>
              <td>{formatDate(employee.created_at)}</td>
              <td><button className="button button-quiet button-small" onClick={() => toggleActive(employee)}>{employee.is_active ? "Deactivate" : "Reactivate"}</button></td>
            </tr>;
          })}
          {employees.length === 0 && <tr><td colSpan="7"><div className="empty-state"><span className="empty-mark">♧</span><strong>Build your counselling team</strong><small>Create employee accounts to start assigning enquiries and tracking performance.</small><button className="button button-soft" onClick={() => setShowForm(true)}><Plus size={15} /> Add a team member</button></div></td></tr>}
          </tbody>
        </table></div>
      </section>
      {showForm && <div className="modal-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) setShowForm(false); }}>
        <section className="modal-card" role="dialog" aria-modal="true" aria-labelledby="create-employee-title">
          <header className="modal-heading"><div><div className="eyebrow">TEAM ACCESS</div><h2 id="create-employee-title">Create employee account</h2></div><button className="icon-action" onClick={() => setShowForm(false)} aria-label="Close"><X size={18} /></button></header>
          <form onSubmit={createEmployee} className="modal-form">
            <div className="form-grid">
              <label className="span-two">Full name<input required value={form.full_name} onChange={(event) => setForm({ ...form, full_name: event.target.value })} /></label>
              <label className="span-two">Work email<input required type="email" value={form.email} onChange={(event) => setForm({ ...form, email: event.target.value })} /></label>
              <label className="span-two">Temporary password (12–72 characters)<input required type="password" minLength="12" maxLength="72" value={form.password} onChange={(event) => setForm({ ...form, password: event.target.value })} /></label>
            </div>
            <div className="modal-actions"><button type="button" className="button button-quiet" onClick={() => setShowForm(false)}>Cancel</button><button disabled={busy} className="button button-primary">{busy ? "Creating…" : "Create account"}</button></div>
          </form>
        </section>
      </div>}
    </>
  );
}

function Summary({ icon: Icon, label, value }) {
  return <article className="summary-mini"><span className="summary-mini-icon"><Icon size={17} /></span><span><small>{label}</small><strong>{value}</strong></span></article>;
}
