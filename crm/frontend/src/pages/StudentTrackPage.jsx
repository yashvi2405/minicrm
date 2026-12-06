import { useEffect, useState } from "react";
import { ArrowRight, LogOut, Plus } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { api, formatDate } from "../api.js";

export default function StudentTrackPage() {
  const navigate = useNavigate();
  const [student, setStudent] = useState(null);
  const [enquiries, setEnquiries] = useState([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    Promise.all([api("/student/auth/me"), api("/student/enquiries")])
      .then(([profile, items]) => {
        if (!active) return;
        setStudent(profile);
        setEnquiries(items);
      })
      .catch((failure) => {
        if (!active) return;
        if (failure.status === 401) navigate("/student/login", { replace: true });
        else setError(failure.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => { active = false; };
  }, [navigate]);

  async function signOut() {
    try {
      await api("/student/auth/logout", { method: "POST" });
      navigate("/student/login", { replace: true });
    } catch (failure) {
      setError(failure.message);
    }
  }

  return (
    <main className="student-track-page">
      <header className="student-track-header">
        <Link className="portal-brand" to="/">
          <span className="brand-symbol">M</span>
          <span className="brand-name">MiniCRM<small>STUDENT PORTAL</small></span>
        </Link>
        <div className="student-track-account">
          {student && <span>{student.full_name}<small>{student.email}</small></span>}
          <button className="button button-soft" onClick={signOut}><LogOut size={14} /> Sign out</button>
        </div>
      </header>
      <section className="student-track-content">
        <div className="student-track-title">
          <div><span className="eyebrow">YOUR ADMISSIONS PORTAL</span><h1>Your enquiries</h1><p>View the latest status of website enquiries sent with your verified email address.</p></div>
          <Link className="button button-primary" to="/enquiry"><Plus size={15} /> Send another enquiry</Link>
        </div>
        {error && <div className="form-alert" role="alert">{error}</div>}
        {loading ? <div className="student-track-empty">Loading your enquiries…</div> : enquiries.length ? (
          <div className="student-enquiry-list">
            {enquiries.map((item) => (
              <article className="student-enquiry-card" key={item.id}>
                <div className="student-enquiry-heading">
                  <div><span className="eyebrow">ENQUIRY #{item.id}</span><h2>{item.company || "Admissions enquiry"}</h2></div>
                  <span className={`student-status student-status-${item.status.toLowerCase()}`}>{item.status}</span>
                </div>
                <p>{item.description || "Your enquiry has been received by the admissions team."}</p>
                <span className="student-enquiry-date">Submitted {formatDate(item.created_at)}</span>
              </article>
            ))}
          </div>
        ) : (
          <div className="student-track-empty">
            <h2>No enquiries found for this email yet</h2>
            <p>Submit an enquiry using <strong>{student?.email}</strong>, then it will appear here.</p>
            <Link className="button button-primary" to="/enquiry">Send an enquiry <ArrowRight size={15} /></Link>
          </div>
        )}
      </section>
      <footer className="public-form-footer">Need help? Contact the admissions team.</footer>
    </main>
  );
}
