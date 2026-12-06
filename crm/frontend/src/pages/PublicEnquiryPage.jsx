import { useState } from "react";
import { ArrowRight, CheckCircle2, GraduationCap, ShieldCheck } from "lucide-react";
import { Link } from "react-router-dom";
import { api } from "../api.js";

const emptyForm = {
  contact_name: "",
  email: "",
  phone: "",
  organization: "",
  program: "",
  message: "",
  website: "",
};

export default function PublicEnquiryPage() {
  const [form, setForm] = useState(emptyForm);
  const [busy, setBusy] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  const [submittedEmail, setSubmittedEmail] = useState("");
  const [error, setError] = useState("");

  function updateForm(event) {
    setForm({ ...form, [event.target.name]: event.target.value });
  }

  async function submitEnquiry(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api("/public/enquiries", { method: "POST", body: form, csrf: false });
      setSubmitted(true);
      setSubmittedEmail(form.email);
      setForm(emptyForm);
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="public-enquiry-page">
      <Link className="public-form-brand" to="/">
        <span className="brand-symbol"><GraduationCap size={20} /></span>
        <span className="brand-name">Admissions<small>STUDENT ENQUIRIES</small></span>
      </Link>
      <section className="public-form-card">
        <div className="public-form-intro">
          <div className="public-form-kicker"><span /> WE'RE HERE TO HELP</div>
          <h1>Start your next chapter.</h1>
          <p>Tell us what you’re interested in and our admissions team will get back to you.</p>
        </div>
        {submitted ? (
          <div className="public-success" role="status">
            <span className="public-success-icon"><CheckCircle2 size={26} /></span>
            <h2>Thanks for reaching out!</h2>
            <p>Your enquiry has been sent to our admissions team. We’ll be in touch soon.</p>
            <div className="public-track-next">
              <strong>Want to track this enquiry?</strong>
              <span>Create a student account using <b>{submittedEmail}</b> and verify that email address.</span>
              <Link className="button button-soft" to="/student/register">Create tracking account <ArrowRight size={14} /></Link>
            </div>
            <button className="button button-soft" onClick={() => setSubmitted(false)}>Send another enquiry</button>
          </div>
        ) : (
          <form className="public-enquiry-form" onSubmit={submitEnquiry}>
            {error && <div className="form-alert" role="alert">{error}</div>}
            <label className="public-honeypot" aria-hidden="true">Leave this field empty<input name="website" tabIndex="-1" autoComplete="off" value={form.website} onChange={updateForm} /></label>
            <div className="form-grid">
              <label>Full name *<input name="contact_name" required maxLength="160" autoComplete="name" value={form.contact_name} onChange={updateForm} placeholder="Your name" /></label>
              <label>Email address *<input name="email" type="email" required maxLength="255" autoComplete="email" value={form.email} onChange={updateForm} placeholder="you@example.com" /></label>
              <label>Phone number<input name="phone" type="tel" maxLength="40" autoComplete="tel" value={form.phone} onChange={updateForm} placeholder="Optional" /></label>
              <label>School or organization<input name="organization" maxLength="160" autoComplete="organization" value={form.organization} onChange={updateForm} placeholder="Optional" /></label>
              <label className="span-two">Program of interest<input name="program" maxLength="160" value={form.program} onChange={updateForm} placeholder="Which course or program interests you?" /></label>
              <label className="span-two">Your question<textarea name="message" rows="4" maxLength="4000" value={form.message} onChange={updateForm} placeholder="Tell us a little more about what you’re looking for." /></label>
            </div>
            <button className="button button-primary public-submit-button" disabled={busy}>{busy ? "Sending enquiry…" : <>Send enquiry <ArrowRight size={16} /></>}</button>
            <p className="public-privacy"><ShieldCheck size={14} /> Your details will only be used by the admissions team to respond to this enquiry.</p>
          </form>
        )}
      </section>
      <footer className="public-form-footer">Powered by <strong>MiniCRM</strong></footer>
    </main>
  );
}
