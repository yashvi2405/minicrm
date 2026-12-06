import { useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import {
  Activity,
  Bell,
  ChevronDown,
  Columns3,
  LayoutDashboard,
  LogOut,
  Menu,
  Users,
  UserRound,
  X,
} from "lucide-react";
import { useAuth } from "../auth.js";

const navItems = [
  { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/leads", label: "Leads", icon: Users },
  { to: "/kanban", label: "Kanban board", icon: Columns3 },
  { to: "/followups", label: "Follow-ups", icon: Bell },
];

export default function AppShell() {
  const { user, logout } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();
  const currentLabel = location.pathname.startsWith("/leads/")
    ? "Lead details"
    : navItems.find((item) => item.to === location.pathname)?.label
      || (location.pathname === "/employees" ? "Team" : "Dashboard");

  return (
    <div className="app-layout">
      {mobileOpen && <button className="sidebar-backdrop" aria-label="Close navigation" onClick={() => setMobileOpen(false)} />}
      <aside className={`sidebar ${mobileOpen ? "sidebar-open" : ""}`}>
        <NavLink className="brand" to="/dashboard" onClick={() => setMobileOpen(false)}>
          <span className="brand-symbol">M</span><span className="brand-name">miniCRM<small>STUDENT ENQUIRIES</small></span>
        </NavLink>
        <div className="nav-section-label">WORKSPACE</div>
        <nav className="main-nav" aria-label="Main navigation">
          {navItems.map(({ to, label, icon: Icon, end }) => (
            <NavLink key={to} to={to} end={end} className={({ isActive }) => `nav-link ${isActive ? "nav-link-active" : ""}`} onClick={() => setMobileOpen(false)}>
              <Icon size={18} strokeWidth={1.8} /><span>{label}</span>
            </NavLink>
          ))}
          {user.role === "admin" && (
            <>
              <div className="nav-section-label nav-section-spaced">MANAGE</div>
              <NavLink to="/employees" className={({ isActive }) => `nav-link ${isActive ? "nav-link-active" : ""}`} onClick={() => setMobileOpen(false)}>
                <UserRound size={18} strokeWidth={1.8} /><span>Team members</span>
              </NavLink>
            </>
          )}
        </nav>
        <div className="sidebar-bottom">
          <div className="workspace-status"><span className="online-dot" /><span><strong>Workspace active</strong><small>CRM data is up to date</small></span></div>
          <button className="logout-link" onClick={logout}><LogOut size={17} />Sign out</button>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <div className="topbar-left">
            <button className="mobile-menu-button" onClick={() => setMobileOpen((open) => !open)} aria-label={mobileOpen ? "Close menu" : "Open menu"}>
              {mobileOpen ? <X size={20} /> : <Menu size={20} />}
            </button>
            <span className="topbar-label">MINICRM WORKSPACE</span><span className="crumb-slash">/</span><span className="topbar-current">{currentLabel}</span>
          </div>
          <div className="topbar-account">
            <div className="account-copy"><strong>{user.full_name}</strong><small>{user.role}</small></div>
            <span className="user-avatar">{user.full_name?.[0]?.toUpperCase()}</span>
            <ChevronDown size={15} className="account-chevron" />
          </div>
        </header>
        <div className="page-wrap">
          <Outlet />
          <footer className="app-footer"><span>MiniCRM</span><span>Better follow-through starts here.</span></footer>
        </div>
      </main>
    </div>
  );
}
