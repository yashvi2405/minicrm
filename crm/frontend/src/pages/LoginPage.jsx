import { useState } from "react";
import { ArrowRight, GraduationCap, ShieldCheck } from "lucide-react";
import { Link } from "react-router-dom";
import { useAuth } from "../auth.js";

export default function LoginPage() {
  const { login } = useAuth();
  const [form, setForm] = useState({ email: "", password: "" });
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await login(form.email, form.password);
    } catch (failure) {
      setError(failure.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="login-screen">
      <section className="login-story">
        <Link className="brand login-brand" to="/"><span className="brand-symbol">M</span><span className="brand-name">miniCRM<small>STUDENT ENQUIRIES</small></span></Link>
        <div className="login-story-copy">
          <div className="story-kicker"><span /> ADMISSIONS, IN GOOD HANDS</div>
          <h1>Every enquiry is<br />the start of a <em>story.</em></h1>
          <p>Keep conversations moving, follow-ups on track, and your whole team in sync.</p>
          <div className="story-points"><span>One place <small>for every relationship</small></span><span>Clear next steps <small>for every enquiry</small></span></div>
        </div>
        <div className="story-caption">A calmer way to manage admissions.</div>
        <div className="story-ring ring-one" /><div className="story-ring ring-two" />
      </section>
      <section className="login-content">
        <div className="login-card">
          <div className="eyebrow login-eyebrow">STAFF ACCESS · ADMIN & EMPLOYEE</div>
          <h2>Sign in to your workspace</h2>
          <p className="login-intro">Use your staff account. Employees see their assigned leads; admins can manage the full workspace.</p>
          {error && <div className="form-alert" role="alert">{error}</div>}
          <form onSubmit={submit}>
            <label className="field-label" htmlFor="login-email">Work email</label>
            <input id="login-email" autoComplete="username" type="email" placeholder="you@school.com" required value={form.email} onChange={(event) => setForm({ ...form, email: event.target.value })} />
            <label className="field-label password-label" htmlFor="login-password">Password</label>
            <input id="login-password" autoComplete="current-password" type="password" placeholder="Enter your password" required value={form.password} onChange={(event) => setForm({ ...form, password: event.target.value })} />
            <button className="button button-primary login-button" disabled={submitting}>{submitting ? "Signing in…" : <>Sign in <ArrowRight size={17} /></>}</button>
          </form>
          <div className="login-security"><ShieldCheck size={16} /> Secure sign-in for your MiniCRM workspace</div>
          <div className="login-admin-note">Need a staff account? Ask your administrator to create one.</div>
          <section className="login-public-card" aria-label="Public enquiry access">
            <span className="login-public-icon"><GraduationCap size={19} /></span>
            <div className="login-public-copy">
              <strong>Are you a prospective student?</strong>
              <span>Send an enquiry without creating an account.</span>
            </div>
            <Link className="button button-soft" to="/enquiry">Enquiry form <ArrowRight size={14} /></Link>
          </section>
          <p className="login-student-track">Already enquired? <Link to="/student/login">Track your enquiry</Link></p>
        </div>
        <div className="login-copyright">© {new Date().getFullYear()} MiniCRM <span>·</span> Built for better follow-through</div>
      </section>
    </main>
  );
}
