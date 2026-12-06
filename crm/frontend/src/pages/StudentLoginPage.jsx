import { useState } from "react";
import { ArrowRight, GraduationCap } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api.js";

export default function StudentLoginPage() {
  const navigate = useNavigate();
  const [form, setForm] = useState({ email: "", password: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api("/student/auth/login", { method: "POST", body: form });
      navigate("/student/track", { replace: true });
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="student-auth-page">
      <Link className="portal-brand" to="/">
        <span className="brand-symbol"><GraduationCap size={20} /></span>
        <span className="brand-name">MiniCRM<small>STUDENT ENQUIRIES</small></span>
      </Link>
      <section className="student-auth-card">
        <span className="portal-option-icon portal-option-icon-soft"><GraduationCap size={21} /></span>
        <span className="eyebrow">STUDENT PORTAL</span>
        <h1>Track your enquiry</h1>
        <p>Sign in with the email you verified to see your website enquiries.</p>
        {error && <div className="form-alert" role="alert">{error}</div>}
        <form className="student-auth-form" onSubmit={submit}>
          <label>Email address<input type="email" autoComplete="email" required value={form.email} onChange={(event) => setForm({ ...form, email: event.target.value })} /></label>
          <label>Password<input type="password" autoComplete="current-password" required value={form.password} onChange={(event) => setForm({ ...form, password: event.target.value })} /></label>
          <button className="button button-primary" disabled={busy}>{busy ? "Signing in…" : <>Student sign in <ArrowRight size={15} /></>}</button>
        </form>
        <p className="student-auth-switch">New here? <Link to="/student/register">Create a tracking account</Link></p>
        <Link className="student-auth-back" to="/">Back to enquiry options</Link>
      </section>
      <footer className="public-form-footer">Employee or admin? <Link to="/login">Staff sign in</Link></footer>
    </main>
  );
}
