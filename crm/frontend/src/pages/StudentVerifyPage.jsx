import { useEffect, useState } from "react";
import { CheckCircle2, GraduationCap } from "lucide-react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api.js";

export default function StudentVerifyPage() {
  const [searchParams] = useSearchParams();
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    const token = searchParams.get("token");
    if (!token) {
      setError("This verification link is missing its token.");
      return;
    }
    api(`/student/auth/verify?token=${encodeURIComponent(token)}`)
      .then((result) => setMessage(result.message))
      .catch((failure) => setError(failure.message));
  }, [searchParams]);

  return (
    <main className="student-auth-page">
      <Link className="portal-brand" to="/">
        <span className="brand-symbol"><GraduationCap size={20} /></span>
        <span className="brand-name">MiniCRM<small>STUDENT ENQUIRIES</small></span>
      </Link>
      <section className="student-auth-card student-verification-card">
        {message ? <span className="student-verified-icon"><CheckCircle2 size={24} /></span> : <span className="portal-option-icon portal-option-icon-soft"><GraduationCap size={21} /></span>}
        <span className="eyebrow">STUDENT PORTAL</span>
        <h1>{message ? "Email verified" : error ? "Could not verify email" : "Verifying your email…"}</h1>
        {message && <p role="status">{message}</p>}
        {error && <div className="form-alert" role="alert">{error}</div>}
        {message && <Link className="button button-primary" to="/student/login">Continue to sign in</Link>}
        {error && <Link className="student-auth-back" to="/student/register">Request a new verification link</Link>}
      </section>
      <footer className="public-form-footer"><Link to="/">Back to MiniCRM</Link></footer>
    </main>
  );
}
