import { useCallback, useEffect, useState } from "react";
import { Outlet, useLocation } from "react-router-dom";
import { notificationApi } from "@/api";
import { useAuth } from "@/auth/AuthContext";
import { Sidebar } from "./Sidebar";
import { Topbar } from "./Topbar";

export function AppLayout() {
  const { can } = useAuth();
  const [menuOpen, setMenuOpen] = useState(false);
  const [unread, setUnread] = useState(0);
  const location = useLocation();

  const refreshUnread = useCallback(() => {
    if (!can("notifications:read")) return;
    notificationApi.unreadCount().then((r) => setUnread(r.unread)).catch(() => undefined);
  }, [can]);

  useEffect(() => {
    refreshUnread();
    const t = setInterval(refreshUnread, 20000);
    return () => clearInterval(t);
  }, [refreshUnread]);

  useEffect(() => {
    refreshUnread();
    window.scrollTo({ top: 0 });
  }, [location.pathname, refreshUnread]);

  return (
    <div className="app-shell">
      <Sidebar open={menuOpen} onNavigate={() => setMenuOpen(false)} unread={unread} />
      <div className="main">
        <Topbar onMenu={() => setMenuOpen(true)} unread={unread} refreshUnread={refreshUnread} />
        <main className="content">
          <Outlet context={{ refreshUnread }} />
        </main>
      </div>
    </div>
  );
}
