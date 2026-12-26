import { Link, Route, Routes } from "react-router-dom";
import { AppLayout, RequireRole } from "./components/AppLayout";
import { buttonClass, EmptyState } from "./components/ui";
import { AdminUsersPage, AuditPage } from "./pages/AdminPages";
import { LoginPage, RegisterPage } from "./pages/AuthPages";
import { ComparePage } from "./pages/ComparePage";
import { DamagePage } from "./pages/DamagePage";
import { DashboardPage } from "./pages/DashboardPage";
import { EarthquakesPage } from "./pages/EarthquakesPage";
import { EstimatePage } from "./pages/EstimatePage";
import { EstimatesPage } from "./pages/EstimatesPage";
import { LandingPage } from "./pages/LandingPage";
import { ModelPage } from "./pages/ModelPage";
import { NotificationsPage } from "./pages/NotificationsPage";
import { SettingsPage } from "./pages/SettingsPage";

export function App() {
  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/app" element={<AppLayout />}>
        <Route index element={<DashboardPage />} />
        <Route path="earthquakes" element={<EarthquakesPage />} />
        <Route path="estimates" element={<EstimatesPage />} />
        <Route path="estimates/:id" element={<EstimatePage />} />
        <Route path="damage" element={<DamagePage />} />
        <Route path="compare" element={<ComparePage />} />
        <Route path="model" element={<ModelPage />} />
        <Route path="notifications" element={<NotificationsPage />} />
        <Route path="settings" element={<SettingsPage />} />
        <Route element={<RequireRole roles={["admin"]} />}>
          <Route path="users" element={<AdminUsersPage />} />
          <Route path="audit" element={<AuditPage />} />
        </Route>
      </Route>
      <Route
        path="*"
        element={
          <EmptyState
            title="Page not found"
            action={
              <Link to="/" className={buttonClass()}>
                Go to the start page
              </Link>
            }
          >
            The address may be wrong or the page was moved.
          </EmptyState>
        }
      />
    </Routes>
  );
}
