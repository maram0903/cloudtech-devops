import { NavLink } from "react-router-dom";
import { useAuth } from "@/auth/AuthContext";
import { Brand } from "./Logo";
import { NAV_MAIN, NAV_OPS, type NavItem } from "./navigation";

export function Sidebar({ open, onNavigate, unread }: { open: boolean; onNavigate: () => void; unread: number }) {
  const { canAny, user } = useAuth();
  const visible = (items: NavItem[]) => items.filter((i) => !i.anyOf || canAny(...i.anyOf));

  const renderLinks = (items: NavItem[], offset: number) =>
    visible(items).map((item, idx) => {
      const Icon = item.icon;
      return (
        <NavLink key={item.to} to={item.to} end={item.to === "/"} onClick={onNavigate}
          className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
          <Icon size={18} />
          {item.label}
          {item.to === "/notifications" && unread > 0
            ? <span className="nav-count">{unread > 99 ? "99+" : unread}</span>
            : <span className="nav-num">{String(offset + idx + 1).padStart(2, "0")}</span>}
        </NavLink>
      );
    });

  const mainCount = visible(NAV_MAIN).length;
  return (
    <>
      <div className={`sidebar-scrim ${open ? "open" : ""}`} onClick={onNavigate} />
      <aside className={`sidebar ${open ? "open" : ""}`}>
        <Brand />
        <div className="nav-section">Espaces</div>
        <nav className="nav">{renderLinks(NAV_MAIN, 0)}</nav>
        <div className="nav-section">Opérations IT</div>
        <nav className="nav">{renderLinks(NAV_OPS, mainCount)}</nav>
        <div className="sidebar-footer">
          <strong>{user?.role_label}</strong>
          {user?.permissions.length} permissions actives sur la plateforme.
        </div>
      </aside>
    </>
  );
}
