import { useState } from "react";
import { ArrowRight, GraduationCap } from "lucide-react";
import { Link } from "react-router-dom";
import { api } from "../api.js";

export default function StudentRegisterPage() {
  const [form, setForm] = useState({ full_name: "", email: "", password: "" });
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setMessage("");
    setError("");
    try {
      const result = await api("/student/auth/register", { method: "POST", body: form });
      setMessage(result.message);
      setForm({ full_name: "", email: "", password: "" });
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
        <h1>Create a tracking account</h1>
        <p>Use the same email address you entered on your enquiry. We’ll verify it before showing any enquiry details.</p>
        {message && <div className="student-notice" role="status">{message}</div>}
        {error && <div className="form-alert" role="alert">{error}</div>}
        <form className="student-auth-form" onSubmit={submit}>
          <label>Full name<input autoComplete="name" required maxLength="120" value={form.full_name} onChange={(event) => setForm({ ...form, full_name: event.target.value })} /></label>
          <label>Email address<input type="email" autoComplete="email" required maxLength="255" value={form.email} onChange={(event) => setForm({ ...form, email: event.target.value })} /></label>
          <label>Password<input type="password" autoComplete="new-password" required minLength="12" maxLength="72" value={form.password} onChange={(event) => setForm({ ...form, password: event.target.value })} /><small>Use 12–72 characters.</small></label>
          <button className="button button-primary" disabled={busy}>{busy ? "Sending verification…" : <>Create account <ArrowRight size={15} /></>}</button>
        </form>
        <p className="student-auth-switch">Already registered? <Link to="/student/login">Student sign in</Link></p>
        <Link className="student-auth-back" to="/">Back to enquiry options</Link>
      </section>
      <footer className="public-form-footer">Employee or admin? <Link to="/login">Staff sign in</Link></footer>
    </main>
  );
}
