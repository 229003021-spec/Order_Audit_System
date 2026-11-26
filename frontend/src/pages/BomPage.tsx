import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CheckCircle2, Plus } from 'lucide-react';
import { api, getApiErrorMessage } from '../api/client';
import { useAuth } from '../contexts/AuthContext';
import { AppShell } from '../components/layout/AppShell';
import { ErrorState } from '../components/ui/ErrorState';
import { LoadingState } from '../components/ui/LoadingState';
import { Modal } from '../components/ui/Modal';
import { StatusBadge } from '../components/ui/StatusBadge';
import { todayISO } from '../utils/format';

export const BomPage: React.FC = () => {
  const { user } = useAuth();
  const qc = useQueryClient();
  const canManage = user?.role_name === 'ADMIN' || user?.role_name === 'OWNER';

  const [openModal, setOpenModal] = useState(false);
  const [productId, setProductId] = useState('');
  const [version, setVersion] = useState('v2.0');
  const [expectedOutput, setExpectedOutput] = useState('200');
  const [rawId, setRawId] = useState('');
  const [rawQty, setRawQty] = useState('40');
  const [rawUnit, setRawUnit] = useState('kg');
  const [errMsg, setErrMsg] = useState('');

  const { data: boms = [], isLoading, error } = useQuery<any[]>({
    queryKey: ['boms'],
    queryFn: async () => (await api.get('/boms')).data,
  });
  const { data: products = [] } = useQuery<any[]>({
    queryKey: ['products'],
    queryFn: async () => (await api.get('/masters/products')).data,
  });
  const { data: rawMaterials = [] } = useQuery<any[]>({
    queryKey: ['raw-materials'],
    queryFn: async () => (await api.get('/masters/raw-materials')).data,
  });

  const createBomMutation = useMutation({
    mutationFn: async () =>
      (
        await api.post('/boms', {
          product_id: Number(productId),
          version,
          batch_size_label: `1 Batch (${expectedOutput} packets)`,
          expected_output_qty: expectedOutput,
          expected_output_unit_code: 'packet',
          effective_date: todayISO(),
          is_active: true,
          items: [
            { item_category: 'RAW_MATERIAL', item_id: Number(rawId), standard_quantity: rawQty, unit_code: rawUnit },
          ],
        })
      ).data,
    onSuccess: () => {
      setOpenModal(false);
      setErrMsg('');
      qc.invalidateQueries({ queryKey: ['boms'] });
    },
    onError: (err) => setErrMsg(getApiErrorMessage(err)),
  });

  const activateBom = useMutation({
    mutationFn: async (bomId: number) => (await api.post(`/boms/${bomId}/activate`)).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: ['boms'] }),
    onError: (err) => setErrMsg(getApiErrorMessage(err)),
  });

  return (
    <AppShell title="Bills of Materials (BOM)">
      <div className="space-y-4">
        <div className="flex justify-between items-center">
          <p className="text-xs text-slate-500">Versioned recipes preserve historical production runs when pack sizes or formulations evolve</p>
          {canManage && (
            <button
              onClick={() => setOpenModal(true)}
              className="inline-flex items-center gap-1.5 rounded-md bg-blue-600 px-3 py-2 text-xs font-semibold text-white hover:bg-blue-700"
            >
              <Plus className="h-4 w-4" />
              New BOM Version
            </button>
          )}
        </div>

        {errMsg && <ErrorState message={errMsg} />}
        {isLoading && <LoadingState />}
        {error && <ErrorState message={getApiErrorMessage(error)} />}
        {boms.map((b) => (
          <div key={b.id} className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm space-y-3">
            <div className="flex items-center justify-between gap-2">
              <div>
                <h3 className="text-base font-bold text-slate-900">
                  {b.product_name} — Version {b.version}
                </h3>
                <p className="text-xs text-slate-500">
                  {b.batch_size_label} • Expected Output: {b.expected_output_qty} {b.expected_output_unit_code} • Effective: {b.effective_date}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <StatusBadge status={b.is_active ? 'ACTIVE' : 'INACTIVE'} />
                {canManage && !b.is_active && (
                  <button
                    onClick={() => activateBom.mutate(b.id)}
                    className="inline-flex items-center gap-1 rounded border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    <CheckCircle2 className="h-3.5 w-3.5" /> Activate
                  </button>
                )}
              </div>
            </div>

            <table className="min-w-full divide-y divide-slate-200 text-xs border border-slate-200 rounded">
              <thead className="bg-slate-50">
                <tr>
                  <th className="px-3 py-2 text-left font-semibold text-slate-600">Category</th>
                  <th className="px-3 py-2 text-left font-semibold text-slate-600">Material</th>
                  <th className="px-3 py-2 text-right font-semibold text-slate-600">Standard Qty / Batch</th>
                  <th className="px-3 py-2 text-right font-semibold text-slate-600">Base Unit Qty</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {b.items.map((it: any) => (
                  <tr key={it.id}>
                    <td className="px-3 py-2 text-slate-500">{it.item_category.replace('_', ' ')}</td>
                    <td className="px-3 py-2 font-medium text-slate-900">{it.item_name}</td>
                    <td className="px-3 py-2 text-right font-semibold">{it.standard_quantity} {it.unit_code}</td>
                    <td className="px-3 py-2 text-right text-slate-500">{it.standard_quantity_base} {it.base_unit_code}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ))}
      </div>

      <Modal open={openModal} onClose={() => setOpenModal(false)} title="Create BOM Version" maxWidth="max-w-md">
        <div className="space-y-3">
          <select value={productId} onChange={(e) => setProductId(e.target.value)} className="w-full rounded border border-slate-300 px-3 py-2 text-sm">
            <option value="">Select product...</option>
            {products.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
          <div className="grid grid-cols-2 gap-2">
            <input type="text" value={version} onChange={(e) => setVersion(e.target.value)} placeholder="Version (e.g. v2.0)" className="rounded border border-slate-300 px-3 py-2 text-sm" />
            <input type="number" value={expectedOutput} onChange={(e) => setExpectedOutput(e.target.value)} placeholder="Expected Output" className="rounded border border-slate-300 px-3 py-2 text-sm" />
          </div>
          <select value={rawId} onChange={(e) => setRawId(e.target.value)} className="w-full rounded border border-slate-300 px-3 py-2 text-sm">
            <option value="">Select primary raw material...</option>
            {rawMaterials.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
          </select>
          <div className="grid grid-cols-2 gap-2">
            <input type="number" step="0.01" value={rawQty} onChange={(e) => setRawQty(e.target.value)} placeholder="Std Qty" className="rounded border border-slate-300 px-3 py-2 text-sm" />
            <select value={rawUnit} onChange={(e) => setRawUnit(e.target.value)} className="rounded border border-slate-300 px-3 py-2 text-sm">
              <option value="kg">kg</option>
              <option value="litre">litre</option>
            </select>
          </div>
          <div className="flex justify-end gap-2">
            <button onClick={() => setOpenModal(false)} className="rounded border border-slate-300 px-3 py-1.5 text-sm">Cancel</button>
            <button disabled={!productId || !rawId} onClick={() => createBomMutation.mutate()} className="rounded bg-blue-600 px-3 py-1.5 text-sm font-medium text-white disabled:opacity-50">Save BOM</button>
          </div>
        </div>
      </Modal>
    </AppShell>
  );
};
