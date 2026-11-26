import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Check, Plus, XCircle } from 'lucide-react';
import { api, getApiErrorMessage } from '../api/client';
import { useAuth } from '../contexts/AuthContext';
import { AppShell } from '../components/layout/AppShell';
import { DataTable, Column } from '../components/ui/DataTable';
import { ErrorState } from '../components/ui/ErrorState';
import { LoadingState } from '../components/ui/LoadingState';
import { Modal } from '../components/ui/Modal';
import { StatusBadge } from '../components/ui/StatusBadge';
import { StockIndicator } from '../components/ui/StockIndicator';
import { StockSummaryItem } from '../types';
import { formatINR, todayISO } from '../utils/format';

export const InventoryPage: React.FC = () => {
  const { user } = useAuth();
  const qc = useQueryClient();
  const canAdjust = user?.role_name === 'ADMIN' || user?.role_name === 'PRODUCTION' || user?.role_name === 'OWNER';
  const canApproveAdj = user?.role_name === 'ADMIN' || user?.role_name === 'OWNER';

  const [catFilter, setCatFilter] = useState<string>('');
  const [viewTab, setViewTab] = useState<'balances' | 'batches' | 'adjustments'>('balances');
  const [openAdjModal, setOpenAdjModal] = useState(false);
  const [adjCat, setAdjCat] = useState<'RAW_MATERIAL' | 'PACKAGING_MATERIAL' | 'FINISHED_GOOD'>('RAW_MATERIAL');
  const [adjItemId, setAdjItemId] = useState('');
  const [adjDelta, setAdjDelta] = useState('0');
  const [adjReason, setAdjReason] = useState('');
  const [errMsg, setErrMsg] = useState('');

  const { data: summary = [], isLoading, error } = useQuery<StockSummaryItem[]>({
    queryKey: ['inventory-summary', catFilter],
    queryFn: async () =>
      (await api.get('/inventory/summary', { params: catFilter ? { item_category: catFilter } : {} })).data,
  });

  const { data: ledger = [] } = useQuery<any[]>({
    queryKey: ['stock-ledger', catFilter],
    queryFn: async () =>
      (await api.get('/inventory/ledger', { params: catFilter ? { item_category: catFilter } : {} })).data,
  });

  const { data: batches = [] } = useQuery<any[]>({
    queryKey: ['stock-batches', catFilter],
    queryFn: async () =>
      (await api.get('/inventory/batches', { params: catFilter ? { item_category: catFilter } : {} })).data,
  });

  const { data: adjustments = [] } = useQuery<any[]>({
    queryKey: ['stock-adjustments'],
    queryFn: async () => (await api.get('/inventory/adjustments')).data,
  });

  const createAdj = useMutation({
    mutationFn: async () =>
      (
        await api.post('/inventory/adjustments', {
          item_category: adjCat,
          item_id: Number(adjItemId),
          quantity_delta_base: adjDelta,
          reason: adjReason,
          adjustment_date: todayISO(),
          require_approval: user?.role_name === 'PRODUCTION',
        })
      ).data,
    onSuccess: () => {
      setOpenAdjModal(false);
      setAdjReason('');
      setErrMsg('');
      qc.invalidateQueries({ queryKey: ['stock-adjustments'] });
      qc.invalidateQueries({ queryKey: ['inventory-summary'] });
      qc.invalidateQueries({ queryKey: ['stock-ledger'] });
    },
    onError: (err) => setErrMsg(getApiErrorMessage(err)),
  });

  const approveAdj = useMutation({
    mutationFn: async (id: number) => (await api.post(`/inventory/adjustments/${id}/approve`)).data,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['stock-adjustments'] });
      qc.invalidateQueries({ queryKey: ['inventory-summary'] });
      qc.invalidateQueries({ queryKey: ['stock-ledger'] });
    },
    onError: (err) => setErrMsg(getApiErrorMessage(err)),
  });

  const rejectAdj = useMutation({
    mutationFn: async (id: number) =>
      (await api.post(`/inventory/adjustments/${id}/reject`, { reason: 'Rejected by Admin/Owner' })).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: ['stock-adjustments'] }),
    onError: (err) => setErrMsg(getApiErrorMessage(err)),
  });

  const summaryCols: Column<StockSummaryItem>[] = [
    { key: 'cat', header: 'Category', render: (r) => <span className="text-xs font-medium text-slate-500">{r.item_category.replace('_', ' ')}</span> },
    { key: 'item', header: 'Item', render: (r) => <span className="font-semibold text-slate-900">{r.item_name}</span> },
    {
      key: 'stock',
      header: 'Stock On Hand',
      render: (r) => (
        <StockIndicator available={r.display_quantity} reorderLevel={0} unit={r.display_unit_code} />
      ),
    },
    { key: 'base', header: 'Base Unit Qty', align: 'right', render: (r) => `${r.quantity_on_hand_base} ${r.base_unit_code}` },
    { key: 'avg', header: 'Weighted Avg Rate', align: 'right', render: (r) => `${formatINR(r.display_avg_unit_cost)} / ${r.display_unit_code}` },
    { key: 'val', header: 'Valuation', align: 'right', render: (r) => <span className="font-semibold">{formatINR(r.total_inventory_value)}</span> },
    { key: 'rec', header: 'Ledger Reconciled', render: (r) => <StatusBadge status={r.is_reconciled ? 'OK' : 'ALERT'} /> },
  ];

  const batchCols: Column<any>[] = [
    { key: 'batch', header: 'Batch #', render: (r) => <span className="font-semibold">{r.batch_number}</span> },
    { key: 'item', header: 'Item', render: (r) => `${r.item_name} (${r.item_category})` },
    { key: 'mfg', header: 'Mfg Date', render: (r) => r.manufactured_date || '-' },
    { key: 'exp', header: 'Expiry (FEFO)', render: (r) => r.expiry_date || 'N/A' },
    { key: 'rem', header: 'Remaining', align: 'right', render: (r) => `${r.quantity_remaining} ${r.base_unit_code}` },
  ];

  const adjCols: Column<any>[] = [
    { key: 'num', header: 'Adjustment #', render: (r) => <span className="font-semibold">{r.adjustment_number}</span> },
    { key: 'item', header: 'Item', render: (r) => r.item_name },
    { key: 'delta', header: 'Delta (Base)', align: 'right', render: (r) => `${r.quantity_delta_base} ${r.base_unit_code}` },
    { key: 'reason', header: 'Reason', render: (r) => r.reason },
    { key: 'status', header: 'Status', render: (r) => <StatusBadge status={r.status} /> },
    {
      key: 'act',
      header: 'Approval',
      render: (r) =>
        canApproveAdj && r.status === 'PENDING' ? (
          <div className="flex gap-1.5">
            <button onClick={() => approveAdj.mutate(r.id)} className="inline-flex items-center gap-1 rounded bg-emerald-600 px-2 py-1 text-xs text-white">
              <Check className="h-3 w-3" /> Approve
            </button>
            <button onClick={() => rejectAdj.mutate(r.id)} className="inline-flex items-center gap-1 rounded bg-red-600 px-2 py-1 text-xs text-white">
              <XCircle className="h-3 w-3" /> Reject
            </button>
          </div>
        ) : (
          <span className="text-xs text-slate-400">—</span>
        ),
    },
  ];

  const ledgerCols: Column<any>[] = [
    { key: 'dt', header: 'Date', render: (r) => r.transaction_date },
    { key: 'item', header: 'Item', render: (r) => <span className="font-medium">{r.item_name}</span> },
    { key: 'type', header: 'Movement', render: (r) => <StatusBadge status={r.movement_type} /> },
    { key: 'batch', header: 'Batch', render: (r) => r.batch_number || '-' },
    {
      key: 'delta',
      header: 'Qty Delta',
      align: 'right',
      render: (r) => (
        <span className={Number(r.quantity_delta) >= 0 ? 'font-semibold text-emerald-700' : 'font-semibold text-red-700'}>
          {Number(r.quantity_delta) > 0 ? `+${r.quantity_delta}` : r.quantity_delta} {r.base_unit_code}
        </span>
      ),
    },
    { key: 'cost', header: 'Total Value', align: 'right', render: (r) => formatINR(r.total_cost) },
    { key: 'src', header: 'Source Document', render: (r) => `${r.source_document_type} (${r.reference_number || r.source_document_id})` },
  ];

  const itemsForAdj = summary.filter((s) => s.item_category === adjCat);

  return (
    <AppShell title="Inventory Balances, FEFO Batches & Ledger">
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            {['', 'RAW_MATERIAL', 'PACKAGING_MATERIAL', 'FINISHED_GOOD'].map((cat) => (
              <button
                key={cat || 'ALL'}
                onClick={() => setCatFilter(cat)}
                className={`rounded-md px-3 py-1.5 text-xs font-semibold ${
                  catFilter === cat ? 'bg-navy-900 text-white' : 'bg-white border border-slate-200 text-slate-700 hover:bg-slate-50'
                }`}
              >
                {cat ? cat.replace('_', ' ') : 'All Categories'}
              </button>
            ))}
          </div>

          <div className="flex items-center gap-2">
            {(['balances', 'batches', 'adjustments'] as const).map((t) => (
              <button
                key={t}
                onClick={() => setViewTab(t)}
                className={`rounded-md px-3 py-1.5 text-xs font-semibold capitalize ${
                  viewTab === t ? 'bg-blue-600 text-white' : 'bg-white border border-slate-200 text-slate-700'
                }`}
              >
                {t}
              </button>
            ))}
            {canAdjust && (
              <button
                onClick={() => setOpenAdjModal(true)}
                className="inline-flex items-center gap-1 rounded-md bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-700"
              >
                <Plus className="h-3.5 w-3.5" /> Adjust Stock
              </button>
            )}
          </div>
        </div>

        {errMsg && <ErrorState message={errMsg} />}
        {isLoading && <LoadingState />}
        {error && <ErrorState message={getApiErrorMessage(error)} />}

        {!isLoading && !error && viewTab === 'balances' && (
          <DataTable columns={summaryCols} data={summary} rowKey={(r) => `${r.item_category}-${r.item_id}`} />
        )}
        {viewTab === 'batches' && (
          <DataTable columns={batchCols} data={batches} rowKey={(r) => r.id} emptyTitle="No active stock batches" />
        )}
        {viewTab === 'adjustments' && (
          <DataTable columns={adjCols} data={adjustments} rowKey={(r) => r.id} emptyTitle="No stock adjustments recorded" />
        )}

        <div>
          <h2 className="text-sm font-semibold text-slate-800 mb-3">Immutable Stock Ledger ({ledger.length} entries)</h2>
          <DataTable columns={ledgerCols} data={ledger} rowKey={(r) => r.id} />
        </div>
      </div>

      <Modal open={openAdjModal} onClose={() => setOpenAdjModal(false)} title="Record Stock Adjustment" maxWidth="max-w-md">
        <div className="space-y-3">
          <select value={adjCat} onChange={(e) => { setAdjCat(e.target.value as any); setAdjItemId(''); }} className="w-full rounded border border-slate-300 px-3 py-2 text-sm">
            <option value="RAW_MATERIAL">Raw Material</option>
            <option value="PACKAGING_MATERIAL">Packaging Material</option>
            <option value="FINISHED_GOOD">Finished Good</option>
          </select>
          <select value={adjItemId} onChange={(e) => setAdjItemId(e.target.value)} className="w-full rounded border border-slate-300 px-3 py-2 text-sm">
            <option value="">Select item...</option>
            {itemsForAdj.map((it) => (
              <option key={it.item_id} value={it.item_id}>{it.item_name} ({it.base_unit_code})</option>
            ))}
          </select>
          <input type="number" step="0.01" value={adjDelta} onChange={(e) => setAdjDelta(e.target.value)} placeholder="Quantity delta in base unit (+ or -)" className="w-full rounded border border-slate-300 px-3 py-2 text-sm" />
          <input type="text" value={adjReason} onChange={(e) => setAdjReason(e.target.value)} placeholder="Audit reason (mandatory)" className="w-full rounded border border-slate-300 px-3 py-2 text-sm" />
          <div className="flex justify-end gap-2">
            <button onClick={() => setOpenAdjModal(false)} className="rounded border border-slate-300 px-3 py-1.5 text-sm">Cancel</button>
            <button disabled={!adjItemId || !adjReason} onClick={() => createAdj.mutate()} className="rounded bg-blue-600 px-3 py-1.5 text-sm font-medium text-white disabled:opacity-50">
              {user?.role_name === 'PRODUCTION' ? 'Submit for Approval' : 'Post Adjustment'}
            </button>
          </div>
        </div>
      </Modal>
    </AppShell>
  );
};
