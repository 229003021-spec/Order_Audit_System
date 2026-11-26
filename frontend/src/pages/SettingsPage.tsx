import React, { useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api, getApiErrorMessage } from '../api/client';
import { AppShell } from '../components/layout/AppShell';
import { ErrorState } from '../components/ui/ErrorState';
import { LoadingState } from '../components/ui/LoadingState';

export const SettingsPage: React.FC = () => {
  const qc = useQueryClient();
  const [tolerance, setTolerance] = useState('3.00');
  const [allowBackorder, setAllowBackorder] = useState(false);
  const [fy, setFy] = useState('2026-27');
  const [saved, setSaved] = useState(false);
  const [errMsg, setErrMsg] = useState('');

  const { data, isLoading } = useQuery({
    queryKey: ['settings'],
    queryFn: async () => (await api.get('/settings')).data,
  });

  useEffect(() => {
    if (data) {
      setTolerance(String(data.variance_tolerance_pct));
      setAllowBackorder(Boolean(data.allow_backorder));
      setFy(data.current_financial_year);
    }
  }, [data]);

  const updateMutation = useMutation({
    mutationFn: async () =>
      (
        await api.patch('/settings', {
          variance_tolerance_pct: tolerance,
          allow_backorder: allowBackorder,
          current_financial_year: fy,
        })
      ).data,
    onSuccess: () => {
      setSaved(true);
      setErrMsg('');
      qc.invalidateQueries({ queryKey: ['settings'] });
    },
    onError: (err) => setErrMsg(getApiErrorMessage(err)),
  });

  return (
    <AppShell title="Business Settings (Owner)">
      {isLoading && <LoadingState />}
      {errMsg && <ErrorState message={errMsg} />}
      {saved && (
        <div className="mb-4 rounded border border-emerald-200 bg-emerald-50 px-4 py-2 text-xs font-medium text-emerald-800">
          Settings updated and recorded in audit log.
        </div>
      )}
      {data && (
        <div className="max-w-xl rounded-lg border border-slate-200 bg-white p-6 space-y-4 shadow-sm">
          <div>
            <div className="text-sm font-bold text-slate-900">{data.company_name}</div>
            <div className="text-xs text-slate-500">GSTIN: {data.gstin} • State: {data.state} ({data.state_code})</div>
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase text-slate-600 mb-1">Current Financial Year</label>
            <input type="text" value={fy} onChange={(e) => setFy(e.target.value)} className="w-full rounded border border-slate-300 px-3 py-2 text-sm" />
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase text-slate-600 mb-1">Production Variance Tolerance (%)</label>
            <input type="number" step="0.1" value={tolerance} onChange={(e) => setTolerance(e.target.value)} className="w-full rounded border border-slate-300 px-3 py-2 text-sm" />
          </div>

          <label className="flex items-center gap-2 text-sm text-slate-700">
            <input type="checkbox" checked={allowBackorder} onChange={(e) => setAllowBackorder(e.target.checked)} />
            Allow order approval when stock is insufficient (Backorder Policy)
          </label>

          <button
            onClick={() => updateMutation.mutate()}
            className="rounded-md bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700"
          >
            Save Settings
          </button>
        </div>
      )}
    </AppShell>
  );
};
