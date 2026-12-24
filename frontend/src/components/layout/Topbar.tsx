import { useEffect, useRef, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { AlertTriangle, Bell, CheckCheck, ClipboardList, Info, LogOut, Menu, Search, UserRound } from "lucide-react";
import { notificationApi } from "@/api";
import { useAuth } from "@/auth/AuthContext";
import { Avatar } from "@/components/ui";
import type { Notification } from "@/types";
import { timeAgo } from "@/utils/format";

function useClickOutside(onOutside: () => void) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const h = (e: MouseEvent) => ref.current && !ref.current.contains(e.target as Node) && onOutside();
    document.addEventListener("mousedown", h);
    return () => document.removeEventListener("mousedown", h);
  }, [onOutside]);
  return ref;
}

const LEVEL_ICON = { critical: AlertTriangle, warning: AlertTriangle, success: CheckCheck, info: Info };
const LEVEL_COLOR = { critical: "var(--danger)", warning: "var(--warning)", success: "var(--success)", info: "var(--teal-400)" };

export function Topbar({ onMenu, unread, refreshUnread }: { onMenu: () => void; unread: number; refreshUnread: () => void }) {
  const { user, logout, can } = useAuth();
  const navigate = useNavigate();
  const [menuOpen, setMenuOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [items, setItems] = useState<Notification[]>([]);
  const [search, setSearch] = useState("");
  const menuRef = useClickOutside(() => setMenuOpen(false));
  const notifRef = useClickOutside(() => setNotifOpen(false));

  useEffect(() => {
    if (notifOpen) notificationApi.list({ size: 6 }).then((p) => setItems(p.items)).catch(() => setItems([]));
  }, [notifOpen]);

  const openNotification = async (n: Notification) => {
    if (!n.is_read) await notificationApi.markRead(n.id).catch(() => undefined);
    refreshUnread();
    setNotifOpen(false);
    if (n.link) navigate(n.link);
  };

  const onSearch = (e: FormEvent) => {
    e.preventDefault();
    const q = search.trim();
    if (!q) return;
    if (/^INC-\d+$/i.test(q) && can("incidents:read")) navigate(`/incidents?search=${encodeURIComponent(q)}`);
    else if (can("employees:read")) navigate(`/employes?search=${encodeURIComponent(q)}`);
    else if (can("projects:read")) navigate(`/projets?search=${encodeURIComponent(q)}`);
  };

  return (
    <header className="topbar">
      <button className="icon-btn menu-toggle" onClick={onMenu} aria-label="Menu"><Menu size={18} /></button>
      <form className="topbar-search input-icon" onSubmit={onSearch}>
        <Search size={16} />
        <input className="input" placeholder="Rechercher un employé, un projet, INC-1001…" value={search}
          onChange={(e) => setSearch(e.target.value)} style={{ borderRadius: 999 }} />
      </form>

      <div className="topbar-actions">
        {can("notifications:read") && (
          <div ref={notifRef} style={{ position: "relative" }}>
            <button className="icon-btn" onClick={() => setNotifOpen((v) => !v)} aria-label="Notifications">
              <Bell size={18} />
              {unread > 0 && <span className="dot">{unread > 9 ? "9+" : unread}</span>}
            </button>
            {notifOpen && (
              <div className="dropdown notif-panel">
                <header>
                  <b>Notifications</b>
                  <button className="btn btn-ghost btn-sm" onClick={async () => {
                    await notificationApi.markAllRead(); refreshUnread();
                    setItems((xs) => xs.map((x) => ({ ...x, is_read: true })));
                  }}><CheckCheck size={14} /> Tout lire</button>
                </header>
                {items.length === 0 && <div className="empty" style={{ padding: 28 }}>Aucune notification</div>}
                {items.map((n) => {
                  const I = n.category === "task" ? ClipboardList : LEVEL_ICON[n.level];
                  return (
                    <div key={n.id} className={`notif-item ${n.is_read ? "" : "unread"}`} onClick={() => openNotification(n)}>
                      <I size={18} style={{ color: LEVEL_COLOR[n.level], flexShrink: 0, marginTop: 2 }} />
                      <div className="grow">
                        <div className="n-title">{n.title}</div>
                        <div className="n-msg truncate">{n.message}</div>
                        <div className="n-time">{timeAgo(n.created_at)}</div>
                      </div>
                    </div>
                  );
                })}
                <button className="dropdown-item" style={{ justifyContent: "center", color: "var(--teal-400)" }}
                  onClick={() => { setNotifOpen(false); navigate("/notifications"); }}>
                  Voir tout le centre de notifications
                </button>
              </div>
            )}
          </div>
        )}

        <div ref={menuRef} style={{ position: "relative" }}>
          <div className="user-chip" onClick={() => setMenuOpen((v) => !v)} role="button" tabIndex={0}>
            <Avatar name={user?.full_name} />
            <div className="who"><b>{user?.full_name}</b><span>{user?.role_label}</span></div>
          </div>
          {menuOpen && (
            <div className="dropdown">
              <div style={{ padding: "8px 12px 12px" }}>
                <b style={{ fontSize: 13 }}>{user?.full_name}</b>
                <div className="muted" style={{ fontSize: 12 }}>{user?.email}</div>
              </div>
              <button className="dropdown-item" onClick={() => { setMenuOpen(false); navigate("/mon-espace"); }}>
                <UserRound size={16} /> Mon espace
              </button>
              <button className="dropdown-item" onClick={async () => { await logout(); navigate("/connexion"); }}>
                <LogOut size={16} /> Se déconnecter
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
