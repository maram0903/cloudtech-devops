import { lazy, Suspense, type ReactNode } from "react";
import { BrowserRouter, Link, Route, Routes } from "react-router-dom";
import { Compass } from "lucide-react";
import { AuthProvider } from "@/auth/AuthContext";
import { ProtectedRoute } from "@/auth/ProtectedRoute";
import { AppLayout } from "@/components/layout/AppLayout";
import { EmptyState, Loading, ToastProvider } from "@/components/ui";
import LoginPage from "@/pages/LoginPage";

// Chargement progressif : chaque espace est un bundle séparé.
const DashboardPage = lazy(() => import("@/pages/DashboardPage"));
const MySpacePage = lazy(() => import("@/pages/MySpacePage"));
const AdminPage = lazy(() => import("@/pages/admin/AdminPage"));
const EmployeesPage = lazy(() => import("@/pages/employees/EmployeesPage"));
const ProjectsPage = lazy(() => import("@/pages/projects/ProjectsPage"));
const ProjectDetailPage = lazy(() => import("@/pages/projects/ProjectDetailPage"));
const MonitoringPage = lazy(() => import("@/pages/monitoring/MonitoringPage"));
const IncidentsPage = lazy(() => import("@/pages/incidents/IncidentsPage"));
const IncidentDetailPage = lazy(() => import("@/pages/incidents/IncidentDetailPage"));
const NotificationsPage = lazy(() => import("@/pages/notifications/NotificationsPage"));
const ReportsPage = lazy(() => import("@/pages/reports/ReportsPage"));

const guard = (el: ReactNode, anyOf?: string[]) => (
  <ProtectedRoute anyOf={anyOf}><Suspense fallback={<Loading />}>{el}</Suspense></ProtectedRoute>
);

function NotFound() {
  return (
    <div className="card" style={{ maxWidth: 520, margin: "60px auto" }}>
      <EmptyState icon={<Compass size={26} />} title="Page introuvable" text="Cette adresse ne correspond à aucun espace."
        action={<Link to="/" className="btn btn-primary">Retour au tableau de bord</Link>} />
    </div>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <ToastProvider>
        <AuthProvider>
          <Routes>
            <Route path="/connexion" element={<LoginPage />} />
            <Route element={<ProtectedRoute><AppLayout /></ProtectedRoute>}>
              <Route index element={guard(<DashboardPage />)} />
              <Route path="mon-espace" element={guard(<MySpacePage />)} />
              <Route path="administration" element={guard(<AdminPage />, ["users:read", "departments:manage", "audit:read", "settings:manage"])} />
              <Route path="employes" element={guard(<EmployeesPage />, ["employees:read"])} />
              <Route path="projets" element={guard(<ProjectsPage />, ["projects:read"])} />
              <Route path="projets/:id" element={guard(<ProjectDetailPage />, ["projects:read", "tasks:update"])} />
              <Route path="supervision" element={guard(<MonitoringPage />, ["monitoring:read"])} />
              <Route path="incidents" element={guard(<IncidentsPage />, ["incidents:read"])} />
              <Route path="incidents/:id" element={guard(<IncidentDetailPage />, ["incidents:read"])} />
              <Route path="notifications" element={guard(<NotificationsPage />, ["notifications:read"])} />
              <Route path="rapports" element={guard(<ReportsPage />, ["reports:read"])} />
              <Route path="*" element={<NotFound />} />
            </Route>
          </Routes>
        </AuthProvider>
      </ToastProvider>
    </BrowserRouter>
  );
}
