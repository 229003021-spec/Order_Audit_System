import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Plus } from 'lucide-react';
import { api, getApiErrorMessage } from '../api/client';
import { useAuth } from '../contexts/AuthContext';
import { AppShell } from '../components/layout/AppShell';
import { DataTable, Column } from '../components/ui/DataTable';
import { ErrorState } from '../components/ui/ErrorState';
import { LoadingState } from '../components/ui/LoadingState';
import { Modal } from '../components/ui/Modal';
import { StatusBadge } from '../components/ui/StatusBadge';
import { formatINR, todayISO } from '../utils/format';

export const PurchasesPage: React.FC = () => {
  const { user } = useAuth();
  const qc = useQueryClient();
  const canEdit = user?.role_name === 'ADMIN' || user?.role_name === 'PRODUCTION';

  const [openModal, setOpenModal] = useState(false);
  const [supplierId, setSupplierId] = useState('');
  const [purchaseDate, setPurchaseDate] = useState(todayISO());
  const [itemCategory, setItemCategory] = useState<'RAW_MATERIAL' | 'PACKAGING_MATERIAL'>('RAW_MATERIAL');
  const [itemId, setItemId] = useState('');
  const [qty, setQty] = useState('10');
  const [unitCode, setUnitCode] = useState('kg');
  const [rate, setRate] = useState('45');
  const [refNo, setRefNo] = useState('');
  const [errMsg, setErrMsg] = useState('');

  const { data: purchases = [], isLoading } = useQuery<any[]>({
    queryKey: ['purchases'],
    queryFn: async () => (await api.get('/purchases')).data,
  });

  const { data: suppliers = [] } = useQuery<any[]>({
    queryKey: ['suppliers'],
    queryFn: async () => (await api.get('/masters/suppliers')).data,
  });

  const { data: rawMaterials = [] } = useQuery<any[]>({
    queryKey: ['raw-materials'],
    queryFn: async () => (await api.get('/masters/raw-materials')).data,
  });

  const { data: pkgMaterials = [] } = useQuery<any[]>({
    queryKey: ['pkg-materials'],
    queryFn: async () => (await api.get('/masters/packaging-materials')).data,
  });

  const onCategoryChange = (nextCat: 'RAW_MATERIAL' | 'PACKAGING_MATERIAL') => {
    setItemCategory(nextCat);
    setItemId('');
    setUnitCode(nextCat === 'RAW_MATERIAL' ? 'kg' : 'piece');
  };

  const createPurchase = useMutation({
    mutationFn: async () =>
      (
        await api.post('/purchases', {
          supplier_id: Number(supplierId),
          purchase_date: purchaseDate,
          reference_number: refNo || undefined,
          post_immediately: true,
          items: [
            {
              item_category: itemCategory,
              item_id: Number(itemId),
              quantity: qty,
              unit_code: unitCode,
              unit_rate: rate,
            },
          ],
        })
      ).data,
    onSuccess: () => {
      setOpenModal(false);
      setErrMsg('');
      setItemId('');
      setRefNo('');
      qc.invalidateQueries({ queryKey: ['purchases'] });
      qc.invalidateQueries({ queryKey: ['inventory-summary'] });
      qc.invalidateQueries({ queryKey: ['stock-ledger'] });
    },
    onError: (err) => setErrMsg(getApiErrorMessage(err)),
  });

  const columns: Column<any>[] = [
    { key: 'num', header: 'Purchase #', render: (r) => <span className="font-semibold">{r.purchase_number}</span> },
    { key: 'date', header: 'Date', render: (r) => r.purchase_date },
    { key: 'sup', header: 'Supplier', render: (r) => r.supplier_name },
    { key: 'ref', header: 'Ref #', render: (r) => r.reference_number || '-' },
    { key: 'items', header: 'Items', render: (r) => r.items.map((i: any) => `${i.item_name} (${i.quantity} ${i.unit_code} @ ${formatINR(i.unit_rate)})`).join(', ') },
    { key: 'tot', header: 'Total', align: 'right', render: (r) => <span className="font-semibold">{formatINR(r.total_amount)}</span> },
    { key: 'st', header: 'Status', render: (r) => <StatusBadge status={r.status} /> },
  ];

  const materialOptions = itemCategory === 'RAW_MATERIAL' ? rawMaterials : pkgMaterials;
  const unitOptions = itemCategory === 'RAW_MATERIAL' ? ['kg', 'g', 'litre', 'ml'] : ['piece', 'packet', 'carton'];

  return (
    <AppShell title="Purchases & Material Receipts">
      <div className="space-y-4">
        <div className="flex justify-between items-center">
          <p className="text-xs text-slate-500">Posting a purchase automatically updates stock ledger and weighted-average valuation</p>
          {canEdit && (
            <button
              onClick={() => setOpenModal(true)}
              className="inline-flex items-center gap-1.5 rounded-md bg-blue-600 px-3 py-2 text-xs font-semibold text-white hover:bg-blue-700"
            >
              <Plus className="h-4 w-4" />
              Record Purchase
            </button>
          )}
        </div>
        {errMsg && <ErrorState message={errMsg} />}
        {isLoading ? <LoadingState /> : <DataTable columns={columns} data={purchases} rowKey={(r) => r.id} />}
      </div>

      <Modal open={openModal} onClose={() => setOpenModal(false)} title="Record Material Purchase" maxWidth="max-w-md">
        <div className="space-y-3">
          <div className="grid grid-cols-2 gap-2">
            <select value={supplierId} onChange={(e) => setSupplierId(e.target.value)} className="rounded border border-slate-300 px-3 py-2 text-sm">
              <option value="">Select supplier...</option>
              {suppliers.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
            </select>
            <input type="date" value={purchaseDate} onChange={(e) => setPurchaseDate(e.target.value)} className="rounded border border-slate-300 px-3 py-2 text-sm" />
          </div>

          <select value={itemCategory} onChange={(e) => onCategoryChange(e.target.value as any)} className="w-full rounded border border-slate-300 px-3 py-2 text-sm">
            <option value="RAW_MATERIAL">Raw Material</option>
            <option value="PACKAGING_MATERIAL">Packaging Material</option>
          </select>

          <select value={itemId} onChange={(e) => setItemId(e.target.value)} className="w-full rounded border border-slate-300 px-3 py-2 text-sm">
            <option value="">Select {itemCategory === 'RAW_MATERIAL' ? 'raw material' : 'packaging material'}...</option>
            {materialOptions.map((m) => (
              <option key={m.id} value={m.id}>
                {m.name} ({m.display_unit_code || m.base_unit_code})
              </option>
            ))}
          </select>

          <div className="grid grid-cols-3 gap-2">
            <input type="number" step="0.01" value={qty} onChange={(e) => setQty(e.target.value)} placeholder="Qty" className="rounded border border-slate-300 px-2.5 py-2 text-sm" />
            <select value={unitCode} onChange={(e) => setUnitCode(e.target.value)} className="rounded border border-slate-300 px-2.5 py-2 text-sm">
              {unitOptions.map((u) => <option key={u} value={u}>{u}</option>)}
            </select>
            <input type="number" step="0.01" value={rate} onChange={(e) => setRate(e.target.value)} placeholder="Rate (INR)" className="rounded border border-slate-300 px-2.5 py-2 text-sm" />
          </div>
          <input type="text" value={refNo} onChange={(e) => setRefNo(e.target.value)} placeholder="Supplier Invoice Ref #" className="w-full rounded border border-slate-300 px-3 py-2 text-sm" />
          <div className="flex justify-end gap-2">
            <button onClick={() => setOpenModal(false)} className="rounded border border-slate-300 px-3 py-1.5 text-sm">Cancel</button>
            <button
              disabled={!supplierId || !itemId || createPurchase.isPending}
              onClick={() => createPurchase.mutate()}
              className="rounded bg-blue-600 px-3 py-1.5 text-sm font-medium text-white disabled:opacity-50"
            >
              {createPurchase.isPending ? 'Posting...' : 'Post Purchase'}
            </button>
          </div>
        </div>
      </Modal>
    </AppShell>
  );
};
