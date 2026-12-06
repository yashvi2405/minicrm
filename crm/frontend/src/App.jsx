import { useEffect, useMemo, useState } from "react";
import { Navigate, Route, Routes, useNavigate } from "react-router-dom";
import { api } from "./api.js";
import AppShell from "./components/AppShell.jsx";
import DashboardPage from "./pages/DashboardPage.jsx";
import EmployeesPage from "./pages/EmployeesPage.jsx";
import FollowupsPage from "./pages/FollowupsPage.jsx";
import LandingPage from "./pages/LandingPage.jsx";
import KanbanPage from "./pages/KanbanPage.jsx";
import LeadDetailPage from "./pages/LeadDetailPage.jsx";
import LeadsPage from "./pages/LeadsPage.jsx";
import LoginPage from "./pages/LoginPage.jsx";
import PublicEnquiryPage from "./pages/PublicEnquiryPage.jsx";
import StudentLoginPage from "./pages/StudentLoginPage.jsx";
import StudentRegisterPage from "./pages/StudentRegisterPage.jsx";
import StudentTrackPage from "./pages/StudentTrackPage.jsx";
import StudentVerifyPage from "./pages/StudentVerifyPage.jsx";
import { AuthContext, useAuth } from "./auth.js";

function RequireAuth({ children }) {
  const { user, loading } = useAuth();
  if (loading) return <div className="screen-loading"><span className="spinner" />Loading your workspace…</div>;
  return user ? children : <Navigate to="/login" replace />;
}

function AdminOnly({ children }) {
  const { user } = useAuth();
  return user?.role === "admin" ? children : <Navigate to={workspaceHome(user)} replace />;
}

function workspaceHome(user) {
  return user?.role === "employee" ? "/leads" : "/dashboard";
}

export default function App() {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const navigate = useNavigate();

  useEffect(() => {
    api("/auth/me")
      .then(setUser)
      .catch(() => setUser(null))
      .finally(() => setLoading(false));
  }, []);

  const authValue = useMemo(() => ({
    user,
    loading,
    async login(email, password) {
      await api("/auth/login", { method: "POST", body: { email, password } });
      const currentUser = await api("/auth/me");
      setUser(currentUser);
      navigate(workspaceHome(currentUser), { replace: true });
    },
    async logout() {
      await api("/auth/logout", { method: "POST" });
      setUser(null);
      navigate("/login", { replace: true });
    },
  }), [user, loading, navigate]);

  return (
    <AuthContext.Provider value={authValue}>
      <Routes>
        <Route path="/login" element={user ? <Navigate to={workspaceHome(user)} replace /> : <LoginPage />} />
        <Route path="/staff/login" element={<Navigate to="/login" replace />} />
        <Route path="/enquiry" element={<PublicEnquiryPage />} />
        <Route path="/student/login" element={<StudentLoginPage />} />
        <Route path="/student/register" element={<StudentRegisterPage />} />
        <Route path="/student/verify" element={<StudentVerifyPage />} />
        <Route path="/student/track" element={<StudentTrackPage />} />
        <Route path="/" element={<LandingPage />} />
        <Route element={<RequireAuth><AppShell /></RequireAuth>}>
          <Route path="/dashboard" element={<DashboardPage />} />
          <Route path="/leads" element={<LeadsPage />} />
          <Route path="/kanban" element={<KanbanPage />} />
          <Route path="/leads/:leadId" element={<LeadDetailPage />} />
          <Route path="/followups" element={<FollowupsPage />} />
          <Route path="/employees" element={<AdminOnly><EmployeesPage /></AdminOnly>} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AuthContext.Provider>
  );
}
