import React, { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  BarChart3,
  Boxes,
  ClipboardCheck,
  CreditCard,
  Factory,
  FileSpreadsheet,
  FileText,
  Layers,
  LayoutDashboard,
  LogOut,
  Menu,
  PackagePlus,
  Settings,
  ShieldAlert,
  ShoppingCart,
  Truck,
  Users,
  X,
} from 'lucide-react';
import { useAuth } from '../../contexts/AuthContext';
import { UserRole } from '../../types';

interface NavItem {
  to: string;
  label: string;
  icon: React.ReactNode;
  roles: UserRole[];
}

const NAV_ITEMS: NavItem[] = [
  { to: '/dashboard', label: 'Owner Dashboard', icon: <LayoutDashboard className="h-4 w-4" />, roles: ['OWNER', 'ADMIN', 'AUDITOR'] },
  { to: '/salesman-orders', label: 'Field Order Entry', icon: <ShoppingCart className="h-4 w-4" />, roles: ['SALESMAN', 'ADMIN'] },
  { to: '/orders', label: 'Orders & Approvals', icon: <ClipboardCheck className="h-4 w-4" />, roles: ['ADMIN', 'AUDITOR', 'OWNER'] },
  { to: '/invoices', label: 'Invoices & Dispatch', icon: <Truck className="h-4 w-4" />, roles: ['ADMIN', 'AUDITOR', 'OWNER', 'SALESMAN'] },
  { to: '/payments', label: 'Payments & Ageing', icon: <CreditCard className="h-4 w-4" />, roles: ['ADMIN', 'AUDITOR', 'OWNER'] },
  { to: '/production', label: 'Production Runs', icon: <Factory className="h-4 w-4" />, roles: ['PRODUCTION', 'ADMIN', 'AUDITOR', 'OWNER'] },
  { to: '/boms', label: 'Bills of Materials', icon: <Layers className="h-4 w-4" />, roles: ['PRODUCTION', 'ADMIN', 'AUDITOR', 'OWNER'] },
  { to: '/purchases', label: 'Purchases', icon: <PackagePlus className="h-4 w-4" />, roles: ['ADMIN', 'PRODUCTION', 'AUDITOR', 'OWNER'] },
  { to: '/inventory', label: 'Inventory Ledger', icon: <Boxes className="h-4 w-4" />, roles: ['ADMIN', 'PRODUCTION', 'AUDITOR', 'OWNER'] },
  { to: '/masters', label: 'Master Data', icon: <FileText className="h-4 w-4" />, roles: ['ADMIN', 'OWNER', 'PRODUCTION', 'AUDITOR'] },
  { to: '/reports', label: 'Reports & Exports', icon: <FileSpreadsheet className="h-4 w-4" />, roles: ['AUDITOR', 'OWNER', 'ADMIN', 'PRODUCTION'] },
  { to: '/audit-logs', label: 'Audit Trail', icon: <ShieldAlert className="h-4 w-4" />, roles: ['AUDITOR', 'OWNER', 'ADMIN'] },
  { to: '/users', label: 'User Management', icon: <Users className="h-4 w-4" />, roles: ['ADMIN', 'OWNER', 'AUDITOR'] },
  { to: '/settings', label: 'Settings', icon: <Settings className="h-4 w-4" />, roles: ['OWNER'] },
];

export const AppShell: React.FC<{ title: string; children: React.ReactNode }> = ({ title, children }) => {
  const { user, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);

  const visibleItems = NAV_ITEMS.filter((it) => user && it.roles.includes(user.role_name));

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  const sidebarContent = (
    <div className="flex h-full flex-col bg-navy-900 text-slate-100">
      <div className="border-b border-slate-800 px-5 py-4">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-md bg-blue-600 text-white font-bold">
            FF
          </div>
          <div>
            <div className="text-base font-bold tracking-tight text-white">FactoryFlow</div>
            <div className="text-[11px] text-slate-400">One Factory. One System.</div>
          </div>
        </div>
      </div>

      <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
        {visibleItems.map((item) => {
          const active = location.pathname === item.to;
          return (
            <Link
              key={item.to}
              to={item.to}
              onClick={() => setMobileOpen(false)}
              className={`flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors ${
                active
                  ? 'bg-blue-600 text-white'
                  : 'text-slate-300 hover:bg-slate-800 hover:text-white'
              }`}
            >
              {item.icon}
              <span>{item.label}</span>
            </Link>
          );
        })}
      </nav>

      <div className="border-t border-slate-800 p-4">
        <div className="mb-3">
          <div className="text-sm font-semibold text-white truncate">{user?.full_name}</div>
          <div className="text-xs text-blue-400 font-medium">{user?.role_name}</div>
        </div>
        <button
          onClick={handleLogout}
          className="flex w-full items-center justify-center gap-2 rounded-md border border-slate-700 bg-slate-800 px-3 py-2 text-xs font-medium text-slate-200 hover:bg-slate-700"
        >
          <LogOut className="h-3.5 w-3.5" />
          Sign Out
        </button>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-slate-50">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:block lg:w-64 lg:shrink-0">{sidebarContent}</aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-slate-900/60" onClick={() => setMobileOpen(false)} />
          <div className="relative w-64 max-w-xs z-10">
            <button
              onClick={() => setMobileOpen(false)}
              className="absolute right-3 top-4 rounded p-1 text-slate-300 hover:text-white"
            >
              <X className="h-5 w-5" />
            </button>
            {sidebarContent}
          </div>
        </div>
      )}

      {/* Main Content */}
      <div className="flex flex-1 flex-col min-w-0">
        <header className="sticky top-0 z-20 flex h-14 items-center justify-between border-b border-slate-200 bg-white px-4 lg:px-6">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              className="rounded-md p-1.5 text-slate-600 hover:bg-slate-100 lg:hidden"
              aria-label="Open menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <h1 className="text-lg font-semibold text-slate-900 truncate">{title}</h1>
          </div>
          <div className="flex items-center gap-3 text-xs text-slate-600">
            <span className="hidden sm:inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-1 font-medium text-slate-700">
              <BarChart3 className="h-3.5 w-3.5 text-blue-600" />
              {user?.role_name}
            </span>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6 max-w-7xl w-full mx-auto">{children}</main>
      </div>
    </div>
  );
};
