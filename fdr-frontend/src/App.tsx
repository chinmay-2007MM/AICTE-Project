import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
import { AppLayout } from './components/layout/AppLayout';
import { LoginPage } from './pages/LoginPage';
import { LandingPage } from './pages/LandingPage';
import { DashboardPage } from './pages/DashboardPage';
import { FDRListPage } from './pages/fdrs/FDRListPage';
import { FDRCreatePage } from './pages/fdrs/FDRCreatePage';
import { FDRDetailPage } from './pages/fdrs/FDRDetailPage';
import { VerificationsPage } from './pages/verifications/VerificationsPage';
import { DiscrepanciesPage } from './pages/discrepancies/DiscrepanciesPage';
import { ReleasesPage } from './pages/releases/ReleasesPage';
import { RenewalsPage } from './pages/renewals/RenewalsPage';
import { AlertsPage } from './pages/alerts/AlertsPage';
import { NotificationsPage } from './pages/notifications/NotificationsPage';
import { ReportsPage } from './pages/reports/ReportsPage';
import { AuditPage } from './pages/audit/AuditPage';
import { InstitutionsPage } from './pages/institutions/InstitutionsPage';
import { PoliciesPage } from './pages/policies/PoliciesPage';
import { SchedulerPage } from './pages/scheduler/SchedulerPage';

export const App: React.FC = () => {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/landing" element={<LandingPage />} />
          <Route path="/login" element={<LoginPage />} />

          {/* Protected Routes inside AppLayout */}
          <Route
            path="/"
            element={
              <AppLayout>
                <Navigate to="/dashboard" replace />
              </AppLayout>
            }
          />
          <Route
            path="/dashboard"
            element={
              <AppLayout>
                <DashboardPage />
              </AppLayout>
            }
          />
          <Route
            path="/fdrs"
            element={
              <AppLayout>
                <FDRListPage />
              </AppLayout>
            }
          />
          <Route
            path="/fdrs/new"
            element={
              <AppLayout>
                <FDRCreatePage />
              </AppLayout>
            }
          />
          <Route
            path="/fdrs/:id"
            element={
              <AppLayout>
                <FDRDetailPage />
              </AppLayout>
            }
          />
          <Route
            path="/verifications"
            element={
              <AppLayout>
                <VerificationsPage />
              </AppLayout>
            }
          />
          <Route
            path="/discrepancies"
            element={
              <AppLayout>
                <DiscrepanciesPage />
              </AppLayout>
            }
          />
          <Route
            path="/releases"
            element={
              <AppLayout>
                <ReleasesPage />
              </AppLayout>
            }
          />
          <Route
            path="/renewals"
            element={
              <AppLayout>
                <RenewalsPage />
              </AppLayout>
            }
          />
          <Route
            path="/alerts"
            element={
              <AppLayout>
                <AlertsPage />
              </AppLayout>
            }
          />
          <Route
            path="/notifications"
            element={
              <AppLayout>
                <NotificationsPage />
              </AppLayout>
            }
          />
          <Route
            path="/reports"
            element={
              <AppLayout>
                <ReportsPage />
              </AppLayout>
            }
          />
          <Route
            path="/audit"
            element={
              <AppLayout>
                <AuditPage />
              </AppLayout>
            }
          />
          <Route
            path="/institutions"
            element={
              <AppLayout>
                <InstitutionsPage />
              </AppLayout>
            }
          />
          <Route
            path="/policies"
            element={
              <AppLayout>
                <PoliciesPage />
              </AppLayout>
            }
          />
          <Route
            path="/scheduler"
            element={
              <AppLayout>
                <SchedulerPage />
              </AppLayout>
            }
          />

          {/* Fallback */}
          <Route path="*" element={<Navigate to="/dashboard" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
};

export default App;
