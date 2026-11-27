import React, { useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Eye, Ban, Truck } from 'lucide-react';
import { api, getApiErrorMessage } from '../api/client';
import { useAuth } from '../contexts/AuthContext';
import { AppShell } from '../components/layout/AppShell';
import { DataTable, Column } from '../components/ui/DataTable';
import { ErrorState } from '../components/ui/ErrorState';
import { InvoicePreview } from '../components/ui/InvoicePreview';
import { LoadingState } from '../components/ui/LoadingState';
import { Modal } from '../components/ui/Modal';
import { SearchInput } from '../components/ui/SearchInput';
import { StatusBadge } from '../components/ui/StatusBadge';
import { Invoice } from '../types';
import { formatINR, todayISO } from '../utils/format';

export const InvoicesDispatchPage: React.FC = () => {
  const { user } = useAuth();
  const qc = useQueryClient();
  const isAdmin = user?.role_name === 'ADMIN';

  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [previewInv, setPreviewInv] = useState<Invoice | null>(null);
  const [dispatchInv, setDispatchInv] = useState<Invoice | null>(null);
  const [dispatchQtys, setDispatchQtys] = useState<{ invoice_item_id: number; product_id: number; product_name: string; remaining: number; quantity: string }[]>([]);
  const [cancelInv, setCancelInv] = useState<Invoice | null>(null);
  const [cancelReason, setCancelReason] = useState('Order cancelled before dispatch');
  const [refNumber, setRefNumber] = useState('');
  const [errMsg, setErrMsg] = useState('');

  const { data: invoices = [], isLoading, error } = useQuery<Invoice[]>({
    queryKey: ['invoices'],
    queryFn: async () => (await api.get('/invoices')).data,
  });

  const filteredInvoices = useMemo(() => {
    const q = search.trim().toLowerCase();
    return invoices.filter((inv) => {
      if (statusFilter === 'CANCELLED' && inv.status !== 'CANCELLED') return false;
      if (statusFilter !== 'ALL' && statusFilter !== 'CANCELLED' && inv.fulfilment_status !== statusFilter) return false;
      if (!q) return true;
      return (
        inv.invoice_number.toLowerCase().includes(q) ||
        inv.customer_name.toLowerCase().includes(q) ||
        inv.place_of_supply_state.toLowerCase().includes(q)
      );
    });
  }, [invoices, search, statusFilter]);

  const cancelMutation = useMutation({
    mutationFn: async ({ invoiceId, reason }: { invoiceId: number; reason: string }) =>
      (await api.post(`/invoices/${invoiceId}/cancel`, { reason: reason || 'Cancelled with Credit Note', credit_date: todayISO() })).data,
    onSuccess: () => {
      setCancelInv(null);
      setErrMsg('');
      qc.invalidateQueries({ queryKey: ['invoices'] });
    },
    onError: (err) => setErrMsg(getApiErrorMessage(err)),
  });

  const dispatchMutation = useMutation({
    mutationFn: async (invoiceId: number) =>
      (
        await api.post('/dispatches', {
          invoice_id: invoiceId,
          dispatch_date: todayISO(),
          reference_number: refNumber || undefined,
          items: dispatchQtys
            .filter((d) => Number(d.quantity) > 0)
            .map((d) => ({
              invoice_item_id: d.invoice_item_id,
              product_id: d.product_id,
              quantity: d.quantity,
            })),
        })
      ).data,
    onSuccess: () => {
      setDispatchInv(null);
      setRefNumber('');
      setErrMsg('');
      qc.invalidateQueries({ queryKey: ['invoices'] });
      qc.invalidateQueries({ queryKey: ['orders'] });
      qc.invalidateQueries({ queryKey: ['inventory-summary'] });
    },
    onError: (err) => setErrMsg(getApiErrorMessage(err)),
  });

  const openDispatchModal = (inv: Invoice) => {
    setErrMsg('');
    setDispatchInv(inv);
    setDispatchQtys(
      inv.items.map((it) => {
        const rem = Math.max(Number(it.quantity) - Number(it.dispatched_quantity || 0), 0);
        return {
          invoice_item_id: it.id,
          product_id: it.product_id,
          product_name: it.product_name,
          remaining: rem,
          quantity: String(rem),
        };
      })
    );
  };

  const columns: Column<Invoice>[] = [
    { key: 'num', header: 'Invoice #', render: (r) => <span className="font-semibold text-slate-900">{r.invoice_number}</span> },
    { key: 'date', header: 'Date', render: (r) => r.invoice_date },
    { key: 'cust', header: 'Customer', render: (r) => `${r.customer_name} (${r.place_of_supply_state})` },
    { key: 'type', header: 'GST Type', render: (r) => r.supply_type.replace('_', '-') },
    { key: 'taxable', header: 'Taxable', align: 'right', render: (r) => formatINR(r.taxable_value) },
    { key: 'total', header: 'Total', align: 'right', render: (r) => <span className="font-semibold">{formatINR(r.total_amount)}</span> },
    { key: 'out', header: 'Outstanding', align: 'right', render: (r) => formatINR(r.outstanding_amount) },
    { key: 'fulfil', header: 'Status', render: (r) => <StatusBadge status={r.status === 'CANCELLED' ? 'CANCELLED' : r.fulfilment_status} /> },
    {
      key: 'act',
      header: 'Actions',
      render: (r) => (
        <div className="flex items-center gap-2">
          <button
            onClick={() => setPreviewInv(r)}
            className="inline-flex items-center gap-1 rounded border border-slate-300 px-2 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <Eye className="h-3.5 w-3.5" />
            Preview
          </button>
          {isAdmin && r.status === 'POSTED' && r.fulfilment_status !== 'DISPATCHED' && (
            <button
              onClick={() => openDispatchModal(r)}
              className="inline-flex items-center gap-1 rounded bg-emerald-600 px-2 py-1 text-xs font-medium text-white hover:bg-emerald-700"
            >
              <Truck className="h-3.5 w-3.5" />
              Dispatch
            </button>
          )}
          {isAdmin && r.status === 'POSTED' && r.fulfilment_status === 'PENDING' && (
            <button
              onClick={() => {
                setCancelReason('Order cancelled before dispatch');
                setCancelInv(r);
              }}
              className="inline-flex items-center gap-1 rounded border border-red-200 px-2 py-1 text-xs font-medium text-red-700 hover:bg-red-50"
            >
              <Ban className="h-3.5 w-3.5" />
              Credit Note
            </button>
          )}
        </div>
      ),
    },
  ];

  return (
    <AppShell title="GST Invoices & Dispatches">
      <div className="space-y-4">
        <div className="flex flex-wrap items-center gap-3">
          <SearchInput
            value={search}
            onChange={setSearch}
            placeholder="Search invoice #, customer, state..."
            className="w-72"
          />
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-md border border-slate-300 bg-white px-3 py-2 text-sm text-slate-700"
          >
            <option value="ALL">All Invoices</option>
            <option value="PENDING">Pending Dispatch</option>
            <option value="PARTIALLY_DISPATCHED">Partially Dispatched</option>
            <option value="DISPATCHED">Dispatched</option>
            <option value="CANCELLED">Cancelled (Credit Note)</option>
          </select>
        </div>

        {errMsg && <ErrorState message={errMsg} />}
        {isLoading && <LoadingState />}
        {error && <ErrorState message={getApiErrorMessage(error)} />}
        {!isLoading && !error && <DataTable columns={columns} data={filteredInvoices} rowKey={(r) => r.id} />}
      </div>

      <Modal open={!!previewInv} onClose={() => setPreviewInv(null)} title="Tax Invoice Preview" maxWidth="max-w-3xl">
        {previewInv && <InvoicePreview invoice={previewInv} />}
      </Modal>

      <Modal open={!!dispatchInv} onClose={() => setDispatchInv(null)} title={`Dispatch Invoice ${dispatchInv?.invoice_number}`} maxWidth="max-w-lg">
        <div className="space-y-4">
          <p className="text-xs text-slate-600">
            Posting dispatch deducts finished goods from inventory via the stock ledger. Adjust quantities below for partial dispatch.
          </p>
          <div className="space-y-2">
            {dispatchQtys.map((dq, idx) => (
              <div key={dq.invoice_item_id} className="grid grid-cols-12 gap-2 items-center text-xs">
                <span className="col-span-6 font-medium text-slate-800">{dq.product_name}</span>
                <span className="col-span-3 text-slate-500">Rem: {dq.remaining}</span>
                <input
                  type="number"
                  min="0"
                  max={dq.remaining}
                  step="1"
                  value={dq.quantity}
                  onChange={(e) => {
                    const next = [...dispatchQtys];
                    next[idx].quantity = e.target.value;
                    setDispatchQtys(next);
                  }}
                  className="col-span-3 rounded border border-slate-300 px-2 py-1.5 text-sm"
                />
              </div>
            ))}
          </div>
          <div>
            <label className="block text-xs font-semibold uppercase text-slate-600 mb-1">LR / Dispatch Reference</label>
            <input
              type="text"
              value={refNumber}
              onChange={(e) => setRefNumber(e.target.value)}
              placeholder="e.g. LR-TN-2026-002"
              className="w-full rounded border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button onClick={() => setDispatchInv(null)} className="rounded border border-slate-300 px-3 py-1.5 text-sm">Cancel</button>
            <button
              disabled={dispatchMutation.isPending || dispatchQtys.every((d) => Number(d.quantity) <= 0)}
              onClick={() => dispatchInv && dispatchMutation.mutate(dispatchInv.id)}
              className="rounded bg-emerald-600 px-3 py-1.5 text-sm font-medium text-white disabled:opacity-50"
            >
              Confirm Dispatch
            </button>
          </div>
        </div>
      </Modal>

      <Modal open={!!cancelInv} onClose={() => setCancelInv(null)} title={`Cancel Invoice & Credit Note (${cancelInv?.invoice_number})`} maxWidth="max-w-md">
        <div className="space-y-4">
          <p className="text-xs text-slate-600">
            Posted invoices are never deleted. Cancelling <b>{cancelInv?.invoice_number}</b> issues an accounting Credit Note.
          </p>
          <input
            type="text"
            value={cancelReason}
            onChange={(e) => setCancelReason(e.target.value)}
            placeholder="Reason for cancellation / credit note..."
            className="w-full rounded border border-slate-300 px-3 py-2 text-sm"
          />
          <div className="flex justify-end gap-2">
            <button onClick={() => setCancelInv(null)} className="rounded border border-slate-300 px-3 py-1.5 text-sm">Back</button>
            <button
              disabled={cancelMutation.isPending}
              onClick={() => cancelInv && cancelMutation.mutate({ invoiceId: cancelInv.id, reason: cancelReason })}
              className="rounded bg-red-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-red-700"
            >
              Issue Credit Note
            </button>
          </div>
        </div>
      </Modal>
    </AppShell>
  );
};
