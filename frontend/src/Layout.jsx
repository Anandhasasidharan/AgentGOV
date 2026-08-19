import { NavLink, Outlet } from "react-router-dom";
import {
  LayoutDashboard,
  Bot,
  ShieldCheck,
  Activity,
  Scale,
  FileText,
} from "lucide-react";
import { useHealth } from "./hooks";

const NAV = [
  { to: "/", label: "Overview", icon: LayoutDashboard },
  { to: "/agents", label: "Agents", icon: Bot },
  { to: "/policies", label: "Policy decisions", icon: ShieldCheck },
  { to: "/drift", label: "Drift", icon: Activity },
  { to: "/compliance", label: "Compliance", icon: Scale },
  { to: "/reports", label: "Reports", icon: FileText },
];

export default function Layout() {
  const up = useHealth(15000);

  return (
    <div className="app-shell">
      <aside className="rail">
        <div className="rail-brand">
          <div className="rail-brand-mark">AG</div>
          <div>
            <div className="rail-brand-name">AgentGov</div>
            <div className="rail-brand-sub">Control plane</div>
          </div>
        </div>
        <nav aria-label="Main">
          {NAV.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              className={({ isActive }) =>
                `rail-link${isActive ? " active" : ""}`
              }
            >
              <Icon size={16} />
              {label}
            </NavLink>
          ))}
        </nav>
      </aside>
      <main className="content">
        <Outlet />
      </main>
      <footer className="status-strip" role="status">
        <span
          className={`status-dot ${up ? "ok" : "down"}`}
          aria-hidden="true"
        />
        <span>
          {up === null
            ? "Checking control plane…"
            : up
              ? "Control plane connected"
              : "Control plane unreachable"}
        </span>
        <span className="spacer" />
        <span>{import.meta.env.VITE_API_BASE_URL || "http://localhost:8000"}</span>
      </footer>
    </div>
  );
}