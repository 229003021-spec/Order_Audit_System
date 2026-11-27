import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CheckCircle2, Plus, Trash2 } from 'lucide-react';
import { api, getApiErrorMessage } from '../api/client';
import { useAuth } from '../contexts/AuthContext';
import { AppShell } from '../components/layout/AppShell';
import { ErrorState } from '../components/ui/ErrorState';
import { LoadingState } from '../components/ui/LoadingState';
import { Modal } from '../components/ui/Modal';
import { StatusBadge } from '../components/ui/StatusBadge';
import { todayISO } from '../utils/format';

interface BomLineDraft {
  item_category: 'RAW_MATERIAL' | 'PACKAGING_MATERIAL';
  item_id: string;
  standard_quantity: string;
  unit_code: string;
}

export const BomPage: React.FC = () => {
  const { user } = useAuth();
  const qc = useQueryClient();
  const canManage = user?.role_name === 'ADMIN' || user?.role_name === 'OWNER';

  const [openModal, setOpenModal] = useState(false);
  const [productId, setProductId] = useState('');
  const [version, setVersion] = useState('v2.0');
  const [expectedOutput, setExpectedOutput] = useState('200');
  const [bomLines, setBomLines] = useState<BomLineDraft[]>([
    { item_category: 'RAW_MATERIAL', item_id: '', standard_quantity: '40', unit_code: 'kg' },
  ]);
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
  const { data: pkgMaterials = [] } = useQuery<any[]>({
    queryKey: ['pkg-materials'],
    queryFn: async () => (await api.get('/masters/packaging-materials')).data,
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
          items: bomLines.map((l) => ({
            item_category: l.item_category,
            item_id: Number(l.item_id),
            standard_quantity: l.standard_quantity,
            unit_code: l.unit_code,
          })),
        })
      ).data,
    onSuccess: () => {
      setOpenModal(false);
      setErrMsg('');
      setBomLines([{ item_category: 'RAW_MATERIAL', item_id: '', standard_quantity: '40', unit_code: 'kg' }]);
      qc.invalidateQueries({ queryKey: ['boms'] });
    },
    onError: (err) => setErrMsg(getApiErrorMessage(err)),
  });

  const activateBom = useMutation({
    mutationFn: async (bomId: number) => (await api.post(`/boms/${bomId}/activate`)).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: ['boms'] }),
    onError: (err) => setErrMsg(getApiErrorMessage(err)),
  });

  const updateLine = (idx: number, patch: Partial<BomLineDraft>) => {
    setBomLines((prev) => prev.map((line, i) => (i === idx ? { ...line, ...patch } : line)));
  };

  const hasValidLines = bomLines.length > 0 && bomLines.every((l) => l.item_id && Number(l.standard_quantity) > 0);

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

      <Modal open={openModal} onClose={() => setOpenModal(false)} title="Create BOM Version" maxWidth="max-w-2xl">
        <div className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
            <select value={productId} onChange={(e) => setProductId(e.target.value)} className="rounded border border-slate-300 px-3 py-2 text-sm">
              <option value="">Select product...</option>
              {products.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </select>
            <input type="text" value={version} onChange={(e) => setVersion(e.target.value)} placeholder="Version (e.g. v2.0)" className="rounded border border-slate-300 px-3 py-2 text-sm" />
            <input type="number" value={expectedOutput} onChange={(e) => setExpectedOutput(e.target.value)} placeholder="Expected Output (pkts)" className="rounded border border-slate-300 px-3 py-2 text-sm" />
          </div>

          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold uppercase text-slate-600">Standard Raw & Packaging Materials</span>
              <button
                type="button"
                onClick={() =>
                  setBomLines((prev) => [
                    ...prev,
                    { item_category: 'PACKAGING_MATERIAL', item_id: '', standard_quantity: '200', unit_code: 'piece' },
                  ])
                }
                className="text-xs font-semibold text-blue-600 hover:text-blue-700"
              >
                + Add Material Line
              </button>
            </div>

            {bomLines.map((line, idx) => {
              const itemsList = line.item_category === 'RAW_MATERIAL' ? rawMaterials : pkgMaterials;
              const unitsList = line.item_category === 'RAW_MATERIAL' ? ['kg', 'g', 'litre', 'ml'] : ['piece', 'packet', 'carton'];
              return (
                <div key={idx} className="grid grid-cols-12 gap-2 items-center">
                  <select
                    value={line.item_category}
                    onChange={(e) => {
                      const cat = e.target.value as 'RAW_MATERIAL' | 'PACKAGING_MATERIAL';
                      updateLine(idx, { item_category: cat, item_id: '', unit_code: cat === 'RAW_MATERIAL' ? 'kg' : 'piece' });
                    }}
                    className="col-span-3 rounded border border-slate-300 px-2 py-1.5 text-xs"
                  >
                    <option value="RAW_MATERIAL">Raw Material</option>
                    <option value="PACKAGING_MATERIAL">Packaging</option>
                  </select>
                  <select
                    value={line.item_id}
                    onChange={(e) => updateLine(idx, { item_id: e.target.value })}
                    className="col-span-4 rounded border border-slate-300 px-2 py-1.5 text-xs"
                  >
                    <option value="">Select material...</option>
                    {itemsList.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
                  </select>
                  <input
                    type="number"
                    step="0.01"
                    value={line.standard_quantity}
                    onChange={(e) => updateLine(idx, { standard_quantity: e.target.value })}
                    placeholder="Qty"
                    className="col-span-2 rounded border border-slate-300 px-2 py-1.5 text-xs"
                  />
                  <select
                    value={line.unit_code}
                    onChange={(e) => updateLine(idx, { unit_code: e.target.value })}
                    className="col-span-2 rounded border border-slate-300 px-2 py-1.5 text-xs"
                  >
                    {unitsList.map((u) => <option key={u} value={u}>{u}</option>)}
                  </select>
                  <button
                    type="button"
                    disabled={bomLines.length === 1}
                    onClick={() => setBomLines((prev) => prev.filter((_, i) => i !== idx))}
                    className="col-span-1 flex justify-center text-slate-400 hover:text-red-600 disabled:opacity-30"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              );
            })}
          </div>

          <div className="flex justify-end gap-2">
            <button onClick={() => setOpenModal(false)} className="rounded border border-slate-300 px-3 py-1.5 text-sm">Cancel</button>
            <button
              disabled={!productId || !version || !hasValidLines || createBomMutation.isPending}
              onClick={() => createBomMutation.mutate()}
              className="rounded bg-blue-600 px-3 py-1.5 text-sm font-medium text-white disabled:opacity-50"
            >
              {createBomMutation.isPending ? 'Saving...' : 'Save BOM'}
            </button>
          </div>
        </div>
      </Modal>
    </AppShell>
  );
};
