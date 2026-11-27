import React from 'react';
import { BrowserRouter, HashRouter, Navigate, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AuthProvider, useAuth } from './contexts/AuthContext';
import { LoadingState } from './components/ui/LoadingState';
import { LoginPage } from './pages/LoginPage';
import { OwnerDashboardPage } from './pages/OwnerDashboardPage';
import { SalesmanOrderPage } from './pages/SalesmanOrderPage';
import { OrdersAdminPage } from './pages/OrdersAdminPage';
import { InvoicesDispatchPage } from './pages/InvoicesDispatchPage';
import { PaymentsPage } from './pages/PaymentsPage';
import { ProductionPage } from './pages/ProductionPage';
import { BomPage } from './pages/BomPage';
import { PurchasesPage } from './pages/PurchasesPage';
import { InventoryPage } from './pages/InventoryPage';
import { ReportsPage } from './pages/ReportsPage';
import { MastersPage } from './pages/MastersPage';
import { AuditLogsPage } from './pages/AuditLogsPage';
import { SettingsPage } from './pages/SettingsPage';
import { UsersPage } from './pages/UsersPage';
import { UserRole } from './types';

const queryClient = new QueryClient();

const ProtectedRoute: React.FC<{ roles?: UserRole[]; children: React.ReactNode }> = ({ roles, children }) => {
  const { user, loading } = useAuth();
  if (loading) return <LoadingState />;
  if (!user) return <Navigate to="/login" replace />;
  if (roles && !roles.includes(user.role_name)) {
    if (user.role_name === 'SALESMAN') return <Navigate to="/salesman-orders" replace />;
    if (user.role_name === 'PRODUCTION') return <Navigate to="/production" replace />;
    if (user.role_name === 'AUDITOR') return <Navigate to="/reports" replace />;
    if (user.role_name === 'ADMIN') return <Navigate to="/orders" replace />;
    return <Navigate to="/dashboard" replace />;
  }
  return <>{children}</>;
};

const RootRedirect: React.FC = () => {
  const { user, loading } = useAuth();
  if (loading) return <LoadingState />;
  if (!user) return <Navigate to="/login" replace />;
  if (user.role_name === 'SALESMAN') return <Navigate to="/salesman-orders" replace />;
  if (user.role_name === 'PRODUCTION') return <Navigate to="/production" replace />;
  if (user.role_name === 'AUDITOR') return <Navigate to="/reports" replace />;
  if (user.role_name === 'ADMIN') return <Navigate to="/orders" replace />;
  return <Navigate to="/dashboard" replace />;
};

const RouterWrapper: React.FC<{ children: React.ReactNode }> = ({ children }) =>
  import.meta.env.VITE_HASH_ROUTER === 'true' ? (
    <HashRouter>{children}</HashRouter>
  ) : (
    <BrowserRouter>{children}</BrowserRouter>
  );

export const App: React.FC = () => (
  <QueryClientProvider client={queryClient}>
    <AuthProvider>
      <RouterWrapper>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/" element={<RootRedirect />} />
          <Route path="/dashboard" element={<ProtectedRoute roles={['OWNER', 'ADMIN', 'AUDITOR']}><OwnerDashboardPage /></ProtectedRoute>} />
          <Route path="/salesman-orders" element={<ProtectedRoute roles={['SALESMAN', 'ADMIN']}><SalesmanOrderPage /></ProtectedRoute>} />
          <Route path="/orders" element={<ProtectedRoute roles={['ADMIN', 'AUDITOR', 'OWNER']}><OrdersAdminPage /></ProtectedRoute>} />
          <Route path="/invoices" element={<ProtectedRoute roles={['ADMIN', 'AUDITOR', 'OWNER', 'SALESMAN']}><InvoicesDispatchPage /></ProtectedRoute>} />
          <Route path="/payments" element={<ProtectedRoute roles={['ADMIN', 'AUDITOR', 'OWNER']}><PaymentsPage /></ProtectedRoute>} />
          <Route path="/production" element={<ProtectedRoute roles={['PRODUCTION', 'ADMIN', 'AUDITOR', 'OWNER']}><ProductionPage /></ProtectedRoute>} />
          <Route path="/boms" element={<ProtectedRoute roles={['PRODUCTION', 'ADMIN', 'AUDITOR', 'OWNER']}><BomPage /></ProtectedRoute>} />
          <Route path="/purchases" element={<ProtectedRoute roles={['ADMIN', 'PRODUCTION', 'AUDITOR', 'OWNER']}><PurchasesPage /></ProtectedRoute>} />
          <Route path="/inventory" element={<ProtectedRoute roles={['ADMIN', 'PRODUCTION', 'AUDITOR', 'OWNER']}><InventoryPage /></ProtectedRoute>} />
          <Route path="/masters" element={<ProtectedRoute roles={['ADMIN', 'OWNER', 'PRODUCTION', 'AUDITOR']}><MastersPage /></ProtectedRoute>} />
          <Route path="/reports" element={<ProtectedRoute roles={['AUDITOR', 'OWNER', 'ADMIN', 'PRODUCTION']}><ReportsPage /></ProtectedRoute>} />
          <Route path="/audit-logs" element={<ProtectedRoute roles={['AUDITOR', 'OWNER', 'ADMIN']}><AuditLogsPage /></ProtectedRoute>} />
          <Route path="/users" element={<ProtectedRoute roles={['ADMIN', 'OWNER', 'AUDITOR']}><UsersPage /></ProtectedRoute>} />
          <Route path="/settings" element={<ProtectedRoute roles={['OWNER']}><SettingsPage /></ProtectedRoute>} />
        </Routes>
      </RouterWrapper>
    </AuthProvider>
  </QueryClientProvider>
);

export default App;
