import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Factory, Lock, Server, User as UserIcon } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { getApiBaseUrl, getApiErrorMessage, normalizeApiUrl } from '../api/client';
import { UserRole } from '../types';

const DEMO_ACCOUNTS: { username: string; label: string; role: UserRole }[] = [
  { username: 'salesman_a', label: 'Salesman A', role: 'SALESMAN' },
  { username: 'salesman_b', label: 'Salesman B', role: 'SALESMAN' },
  { username: 'admin', label: 'Factory Admin', role: 'ADMIN' },
  { username: 'production', label: 'Production Lead', role: 'PRODUCTION' },
  { username: 'auditor', label: 'Auditor', role: 'AUDITOR' },
  { username: 'owner', label: 'Owner', role: 'OWNER' },
];

function homeRouteForRole(role: UserRole): string {
  if (role === 'SALESMAN') return '/salesman-orders';
  if (role === 'PRODUCTION') return '/production';
  if (role === 'AUDITOR') return '/reports';
  if (role === 'ADMIN') return '/orders';
  return '/dashboard';
}

export const LoginPage: React.FC = () => {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [username, setUsername] = useState('owner');
  const [password, setPassword] = useState('Demo@123');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [showServerCfg, setShowServerCfg] = useState(false);
  const [apiUrlInput, setApiUrlInput] = useState(() => getApiBaseUrl());

  const isLocalApiOnRemoteHost =
    typeof window !== 'undefined' &&
    window.location.hostname !== 'localhost' &&
    window.location.hostname !== '127.0.0.1' &&
    apiUrlInput.includes('localhost');

  const saveApiUrl = () => {
    const normalized = normalizeApiUrl(apiUrlInput);
    if (normalized) {
      localStorage.setItem('ff_api_url', normalized);
      setApiUrlInput(normalized);
    } else {
      localStorage.removeItem('ff_api_url');
    }
    setShowServerCfg(false);
    setError('');
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      const user = await login(username, password);
      navigate(homeRouteForRole(user.role_name));
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-100 p-4">
      <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-6 sm:p-8 shadow-sm">
        <div className="flex items-center gap-3 mb-6">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-navy-900 text-white">
            <Factory className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-slate-900">FactoryFlow ERP</h1>
            <p className="text-xs text-slate-500">One Factory. One System. Complete Control.</p>
          </div>
        </div>

        {isLocalApiOnRemoteHost && (
          <div className="mb-4 rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
            Static frontend is running remotely, but Backend API URL is still set to <code>{apiUrlInput}</code>. Click <b>Backend Server URL</b> below to point to your deployed FastAPI URL (e.g. Render).
          </div>
        )}

        {error && (
          <div className="mb-4 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wide text-slate-600 mb-1">
              Username
            </label>
            <div className="relative">
              <UserIcon className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                required
                className="w-full rounded-md border border-slate-300 py-2.5 pl-9 pr-3 text-sm focus:border-blue-500 focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wide text-slate-600 mb-1">
              Password
            </label>
            <div className="relative">
              <Lock className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                className="w-full rounded-md border border-slate-300 py-2.5 pl-9 pr-3 text-sm focus:border-blue-500 focus:outline-none"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-md bg-blue-600 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
          >
            {submitting ? 'Signing in...' : 'Sign In'}
          </button>
        </form>

        <div className="mt-6 border-t border-slate-200 pt-4">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-2">
            Quick Fill Demo Accounts (Password: Demo@123)
          </p>
          <div className="grid grid-cols-2 gap-2">
            {DEMO_ACCOUNTS.map((acc) => (
              <button
                key={acc.username}
                type="button"
                onClick={() => {
                  setUsername(acc.username);
                  setPassword('Demo@123');
                }}
                className={`rounded-md border px-2.5 py-1.5 text-left text-xs transition ${
                  username === acc.username
                    ? 'border-blue-500 bg-blue-50 text-blue-800 font-semibold'
                    : 'border-slate-200 hover:bg-slate-50 text-slate-700'
                }`}
              >
                <div>{acc.label}</div>
                <div className="text-[10px] text-slate-500">{acc.role}</div>
              </button>
            ))}
          </div>
        </div>

        <div className="mt-4 border-t border-slate-100 pt-3">
          <button
            type="button"
            onClick={() => setShowServerCfg(!showServerCfg)}
            className="flex items-center gap-1.5 text-[11px] font-medium text-slate-500 hover:text-slate-700"
          >
            <Server className="h-3.5 w-3.5" />
            Backend Server URL ({getApiBaseUrl()})
          </button>
          {showServerCfg && (
            <div className="mt-2 flex gap-2">
              <input
                type="url"
                value={apiUrlInput}
                onChange={(e) => setApiUrlInput(e.target.value)}
                placeholder="https://factoryflow-api.onrender.com/api/v1"
                className="flex-1 rounded border border-slate-300 px-2.5 py-1.5 text-xs"
              />
              <button
                type="button"
                onClick={saveApiUrl}
                className="rounded bg-slate-800 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-700"
              >
                Save
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
