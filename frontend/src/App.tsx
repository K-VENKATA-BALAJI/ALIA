import type { ReactNode } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router";

import { useMe } from "./api/hooks";
import { Layout } from "./components/Layout";
import { Spinner } from "./components/ui";
import { AccountPage } from "./pages/AccountPage";
import { LoginPage, RegisterPage } from "./pages/AuthPages";
import { CasesPage } from "./pages/CasesPage";
import { CaseWorkspacePage } from "./pages/CaseWorkspacePage";
import { DocumentReaderPage } from "./pages/DocumentReaderPage";

function RequireAuth({ children }: { children: ReactNode }) {
  const { data: user, isLoading } = useMe();
  const location = useLocation();
  if (isLoading) return <Spinner />;
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  return <Layout>{children}</Layout>;
}

function GuestOnly({ children }: { children: ReactNode }) {
  const { data: user, isLoading } = useMe();
  if (isLoading) return <Spinner />;
  return user ? <Navigate to="/" replace /> : children;
}

export function App() {
  return (
    <Routes>
      <Route path="/login" element={<GuestOnly><LoginPage /></GuestOnly>} />
      <Route path="/register" element={<GuestOnly><RegisterPage /></GuestOnly>} />
      <Route path="/" element={<RequireAuth><CasesPage /></RequireAuth>} />
      <Route path="/cases/:caseId" element={<RequireAuth><CaseWorkspacePage /></RequireAuth>} />
      <Route path="/cases/:caseId/documents/:documentId" element={<RequireAuth><DocumentReaderPage /></RequireAuth>} />
      <Route path="/account" element={<RequireAuth><AccountPage /></RequireAuth>} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
