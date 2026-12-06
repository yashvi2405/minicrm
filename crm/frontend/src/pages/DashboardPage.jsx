import { useEffect, useMemo, useState } from "react";
import { ArrowRight, BellRing, Check, Plus, Target, UsersRound } from "lucide-react";
import { Link } from "react-router-dom";
import { api, formatDate, formatDateTime } from "../api.js";
import PageHeader from "../components/PageHeader.jsx";
import StatusBadge from "../components/StatusBadge.jsx";
import { useAuth } from "../auth.js";

function Metric({ icon: Icon, tone, label, value, note }) {
  return (
    <article className="metric-card">
      <div className="metric-top"><span className={`metric-icon ${tone}`}><Icon size={18} /></span><span className="metric-context">ALL TIME</span></div>
      <span className="metric-label">{label}</span>
      <strong className="metric-value">{value}</strong>
      <span className="metric-note">{note}</span>
    </article>
  );
}

function Empty({ title, note }) {
  return <div className="empty-state"><span className="empty-mark">—</span><strong>{title}</strong><small>{note}</small></div>;
}

export default function DashboardPage() {
  const { user } = useAuth();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api("/analytics/dashboard").then(setData).catch((failure) => setError(failure.message));
  }, []);

  const chartMax = useMemo(() => Math.max(
    1,
    ...(data?.weekly_activity || []).flatMap((day) => [day.calls, day.emails]),
  ), [data]);

  if (error) return <div className="page-error">{error}</div>;
  if (!data) return <div className="page-loading"><span className="spinner" />Loading dashboard data…</div>;

  const summary = data.summary;
  const calls = data.activity_counts.CALL || 0;
  const emails = data.activity_counts.EMAIL || 0;
  const meetings = data.activity_counts.MEETING || 0;
  const activityTotal = calls + emails + meetings;
  const callAngle = activityTotal ? calls / activityTotal * 100 : 0;
  const emailAngle = activityTotal ? (calls + emails) / activityTotal * 100 : 0;
  const activityGradient = activityTotal
    ? `conic-gradient(#4c80ec 0 ${callAngle}%, #63b2c2 ${callAngle}% ${emailAngle}%, #7a70df ${emailAngle}% 100%)`
    : "conic-gradient(#e9ebf2 0 100%)";

  return (
    <>
      <PageHeader
        eyebrow="ADMISSIONS OVERVIEW"
        title={<>Dashboard <span className="title-spark">✦</span></>}
        description="A live view of enquiries, team activity and what needs attention."
        action={<Link className="button button-primary" to="/leads?create=true"><Plus size={17} /> Add a lead</Link>}
      />

      <section className="metric-grid">
        <Metric icon={UsersRound} tone="tone-violet" label="Total leads" value={summary.total_leads} note="All enquiries in your workspace" />
        <Metric icon={Target} tone="tone-blue" label="Pipeline leads" value={summary.open_leads} note="New, contacted or interested" />
        <Metric icon={Check} tone="tone-green" label="Enrolled students" value={summary.won_leads} note={`${summary.conversion_rate}% conversion rate`} />
        <Metric icon={BellRing} tone="tone-amber" label="Overdue follow-ups" value={summary.overdue_followups} note={`${summary.upcoming_followups} coming up this week`} />
      </section>

      <section className="dashboard-grid dashboard-grid-main">
        <article className="panel leaderboard-panel">
          <header className="panel-heading"><div><div className="eyebrow">TEAM SNAPSHOT</div><h2>{user.role === "admin" ? "Leaderboard" : "Your performance"}</h2></div>{user.role === "admin" && <Link className="text-link" to="/employees">Full team <ArrowRight size={14} /></Link>}</header>
          {user.role === "admin" ? (
            <div className="table-scroll"><table className="data-table compact-table">
              <thead><tr><th>#</th><th>COUNSELLOR</th><th>LEADS</th><th>CONVERTED</th><th>RATE</th></tr></thead>
              <tbody>
              {[...data.employees].sort((a, b) => b.converted_leads - a.converted_leads).slice(0, 5).map((employee, index) => (
                <tr key={employee.employee_id}><td><span className="rank">{String(index + 1).padStart(2, "0")}</span></td><td><div className="person-cell"><span className="person-avatar">{employee.name[0]?.toUpperCase()}</span><span><strong>{employee.name}</strong><small>{employee.email}</small></span></div></td><td>{employee.total_leads}</td><td><strong>{employee.converted_leads}</strong></td><td><span className="rate-tag">{employee.conversion_rate}%</span></td></tr>
              ))}
              {data.employees.length === 0 && <tr><td colSpan="5"><Empty title="No team members yet" note="Create counsellor accounts to see performance here." /></td></tr>}
              </tbody>
            </table></div>
          ) : (
            <div className="personal-score">
              <div><small>Assigned leads</small><strong>{summary.total_leads}</strong></div>
              <div><small>Converted</small><strong>{summary.won_leads}</strong></div>
              <div><small>Conversion</small><strong>{summary.conversion_rate}%</strong></div>
            </div>
          )}
        </article>

        <article className="panel activity-panel">
          <header className="panel-heading"><div><div className="eyebrow">CUSTOMER TOUCHPOINTS</div><h2>Activity tracking</h2></div><span className="panel-period">ALL TIME</span></header>
          <div className="donut-wrap"><div className="donut-chart" style={{ background: activityGradient }}><div className="donut-center"><strong>{activityTotal}</strong><small>activities</small></div></div></div>
          <div className="activity-legend">
            <span><i className="legend-call" />Calls <strong>{calls}</strong></span>
            <span><i className="legend-email" />Emails <strong>{emails}</strong></span>
            <span><i className="legend-meeting" />Meetings <strong>{meetings}</strong></span>
          </div>
        </article>

        <article className="panel recent-panel">
          <header className="panel-heading"><div><div className="eyebrow">LATEST ENQUIRIES</div><h2>Recently added</h2></div><Link className="text-link" to="/leads">All leads <ArrowRight size={14} /></Link></header>
          <div className="recent-list">
            {data.recent_leads.map((lead) => (
              <Link className="recent-row" to={`/leads/${lead.id}`} key={lead.id}>
                <span className="person-avatar">{lead.contact_name[0]?.toUpperCase()}</span>
                <span className="recent-person"><strong>{lead.contact_name}</strong><small>{lead.email || lead.phone || "No contact details"}</small></span>
                <StatusBadge status={lead.status} />
              </Link>
            ))}
            {data.recent_leads.length === 0 && <Empty title="No enquiries yet" note="Add a lead to see recent contacts here." />}
          </div>
        </article>
      </section>

      <section className="dashboard-grid dashboard-grid-charts">
        <WeeklyChart title="Calls made" data={data.weekly_activity} keyName="calls" color="call" max={chartMax} />
        <WeeklyChart title="Emails sent" data={data.weekly_activity} keyName="emails" color="email" max={chartMax} />
      </section>

      <section className="dashboard-grid dashboard-grid-bottom">
        <article className="panel">
          <header className="panel-heading"><div><div className="eyebrow">CUSTOMER COMMUNICATION</div><h2>Recent meetings</h2></div><Link className="text-link" to="/leads">Open leads <ArrowRight size={14} /></Link></header>
          <div className="table-scroll"><table className="data-table compact-table">
            <thead><tr><th>STUDENT / LEAD</th><th>DATE</th><th>COUNSELLOR</th><th>ACTIVITY</th></tr></thead>
            <tbody>
            {data.recent_meetings.map((meeting) => <tr key={meeting.id}><td><Link className="table-link" to={`/leads/${meeting.lead_id}`}>{meeting.lead_name}</Link></td><td>{formatDate(meeting.happened_at)}</td><td>{meeting.employee_name}</td><td><span className="meeting-tag">Meeting logged</span></td></tr>)}
            {data.recent_meetings.length === 0 && <tr><td colSpan="4"><Empty title="No meetings recorded" note="Logged meetings will show here." /></td></tr>}
            </tbody>
          </table></div>
        </article>
        <article className="panel upcoming-panel">
          <header className="panel-heading"><div><div className="eyebrow">WHAT'S NEXT</div><h2>Upcoming</h2></div><Link className="text-link" to="/followups">All reminders <ArrowRight size={14} /></Link></header>
          <div className="upcoming-list">
            {data.upcoming_followups.map((item) => <Link className="upcoming-row" to={`/leads/${item.lead_id}`} key={item.id}><span className="upcoming-icon"><BellRing size={16} /></span><span className="upcoming-text"><strong>{item.lead_name}</strong><small>{item.note}</small></span><span className="upcoming-date">{formatDateTime(item.due_at)}</span></Link>)}
            {data.upcoming_followups.length === 0 && <Empty title="Nothing coming up" note="Schedule a follow-up to plan your next contact." />}
          </div>
        </article>
      </section>
    </>
  );
}

function WeeklyChart({ title, data, keyName, color, max }) {
  const total = data.reduce((sum, item) => sum + item[keyName], 0);
  return (
    <article className="panel chart-panel">
      <header className="panel-heading"><div><div className="eyebrow">LAST 7 DAYS</div><h2>{title}</h2></div><span className="chart-total">{total} total</span></header>
      <div className="bar-chart">
        {data.map((item) => <div className="bar-column" key={item.date}>
          <div className="bar-area"><span className="bar-count">{item[keyName]}</span><i className={`bar bar-${color}`} style={{ height: `${item[keyName] ? Math.max(5, item[keyName] / max * 100) : 0}%` }} /></div>
          <span className="bar-day">{item.day}</span>
        </div>)}
      </div>
    </article>
  );
}
