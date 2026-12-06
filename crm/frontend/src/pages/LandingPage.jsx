import { ArrowRight, GraduationCap, LayoutDashboard, Search } from "lucide-react";
import { Link } from "react-router-dom";

export default function LandingPage() {
  return (
    <main className="portal-page">
      <header className="portal-header">
        <Link className="portal-brand" to="/">
          <span className="brand-symbol"><GraduationCap size={20} /></span>
          <span className="brand-name">MiniCRM<small>STUDENT ENQUIRIES</small></span>
        </Link>
        <Link className="portal-staff-link" to="/login">Employee & admin login <ArrowRight size={15} /></Link>
      </header>

      <section className="portal-hero">
        <div className="public-form-kicker"><span /> ADMISSIONS, MADE SIMPLE</div>
        <h1>Your next step<br />starts <em>here.</em></h1>
        <p>Ask a question about our programs or come back to follow the progress of your enquiry.</p>
      </section>

      <section className="portal-options" aria-label="Choose what you want to do">
        <article className="portal-option portal-option-primary">
          <span className="portal-option-icon"><GraduationCap size={22} /></span>
          <div className="portal-option-copy">
            <span className="eyebrow">NEW TO US?</span>
            <h2>Send an enquiry</h2>
            <p>Tell our admissions team what you’re interested in. No account is needed.</p>
          </div>
          <Link className="button button-primary" to="/enquiry">Start an enquiry <ArrowRight size={15} /></Link>
        </article>
        <article className="portal-option">
          <span className="portal-option-icon portal-option-icon-soft"><Search size={20} /></span>
          <div className="portal-option-copy">
            <span className="eyebrow">ALREADY ENQUIRED?</span>
            <h2>Track your enquiry</h2>
            <p>Verify your email to securely see website enquiries submitted with your address.</p>
          </div>
          <div className="portal-option-actions">
            <Link className="button button-soft" to="/student/login">Student sign in</Link>
            <Link className="portal-text-link" to="/student/register">Create an account</Link>
          </div>
        </article>
      </section>

      <section className="portal-staff-note">
        <LayoutDashboard size={17} />
        <p><strong>Are you a MiniCRM team member?</strong> Employees and admins can manage enquiries and follow-ups from the staff workspace.</p>
        <Link to="/login">Staff sign in <ArrowRight size={14} /></Link>
      </section>
      <footer className="public-form-footer">Powered by <strong>MiniCRM</strong></footer>
    </main>
  );
}
