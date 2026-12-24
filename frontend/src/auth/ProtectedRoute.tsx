import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { ShieldAlert } from "lucide-react";
import { useAuth } from "./AuthContext";
import { EmptyState, Spinner } from "@/components/ui";

interface Props {
  children: ReactNode;
  /** Au moins une de ces permissions est requise (vide = simple authentification). */
  anyOf?: string[];
}

export function ProtectedRoute({ children, anyOf }: Props) {
  const { user, loading, canAny } = useAuth();
  const location = useLocation();

  if (loading) {
    return <div className="loading-block" style={{ minHeight: "100vh" }}><Spinner /></div>;
  }
  if (!user) return <Navigate to="/connexion" replace state={{ from: location.pathname }} />;
  if (anyOf && anyOf.length && !canAny(...anyOf)) {
    return (
      <div className="card" style={{ maxWidth: 560, margin: "60px auto" }}>
        <EmptyState icon={<ShieldAlert size={26} />} title="Accès refusé"
          text="Votre rôle ne dispose pas des permissions nécessaires pour consulter cet espace." />
      </div>
    );
  }
  return <>{children}</>;
}
