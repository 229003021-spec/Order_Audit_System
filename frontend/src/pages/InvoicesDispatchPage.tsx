import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Eye, Ban, Truck } from 'lucide-react';
import { api, getApiErrorMessage } from '../api/client';
import { useAuth } from '../contexts/AuthContext';
import { AppShell } from '../components/layout/AppShell';
import { ConfirmationDialog } from '../components/ui/ConfirmationDialog';
import { DataTable, Column } from '../components/ui/DataTable';
import { ErrorState } from '../components/ui/ErrorState';
import { InvoicePreview } from '../components/ui/InvoicePreview';
import { LoadingState } from '../components/ui/LoadingState';
import { Modal } from '../components/ui/Modal';
import { StatusBadge } from '../components/ui/StatusBadge';
import { Invoice } from '../types';
import { formatINR, todayISO } from '../utils/format';

export const InvoicesDispatchPage: React.FC = () => {
  const { user } = useAuth();
  const qc = useQueryClient();
  const isAdmin = user?.role_name === 'ADMIN';
  const [previewInv, setPreviewInv] = useState<Invoice | null>(null);
  const [dispatchInv, setDispatchInv] = useState<Invoice | null>(null);
  const [cancelInv, setCancelInv] = useState<Invoice | null>(null);
  const [refNumber, setRefNumber] = useState('');
  const [errMsg, setErrMsg] = useState('');

  const { data: invoices = [], isLoading, error } = useQuery<Invoice[]>({
    queryKey: ['invoices'],
    queryFn: async () => (await api.get('/invoices')).data,
  });

  const cancelMutation = useMutation({
    mutationFn: async (invoiceId: number) =>
      (await api.post(`/invoices/${invoiceId}/cancel`, { reason: 'Cancelled with Credit Note', credit_date: todayISO() })).data,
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
        })
      ).data,
    onSuccess: () => {
      setDispatchInv(null);
      setRefNumber('');
      setErrMsg('');
      qc.invalidateQueries({ queryKey: ['invoices'] });
      qc.invalidateQueries({ queryKey: ['orders'] });
    },
    onError: (err) => setErrMsg(getApiErrorMessage(err)),
  });

  const columns: Column<Invoice>[] = [
    { key: 'num', header: 'Invoice #', render: (r) => <span className="font-semibold text-slate-900">{r.invoice_number}</span> },
    { key: 'date', header: 'Date', render: (r) => r.invoice_date },
    { key: 'cust', header: 'Customer', render: (r) => `${r.customer_name} (${r.place_of_supply_state})` },
    { key: 'type', header: 'GST Type', render: (r) => r.supply_type.replace('_', '-') },
    { key: 'taxable', header: 'Taxable', align: 'right', render: (r) => formatINR(r.taxable_value) },
    { key: 'total', header: 'Total', align: 'right', render: (r) => <span className="font-semibold">{formatINR(r.total_amount)}</span> },
    { key: 'out', header: 'Outstanding', align: 'right', render: (r) => formatINR(r.outstanding_amount) },
    { key: 'fulfil', header: 'Fulfilment', render: (r) => <StatusBadge status={r.fulfilment_status} /> },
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
              onClick={() => setDispatchInv(r)}
              className="inline-flex items-center gap-1 rounded bg-emerald-600 px-2 py-1 text-xs font-medium text-white hover:bg-emerald-700"
            >
              <Truck className="h-3.5 w-3.5" />
              Dispatch
            </button>
          )}
          {isAdmin && r.status === 'POSTED' && r.fulfilment_status === 'PENDING' && (
            <button
              onClick={() => setCancelInv(r)}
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
        {errMsg && <ErrorState message={errMsg} />}
        {isLoading && <LoadingState />}
        {error && <ErrorState message={getApiErrorMessage(error)} />}
        {!isLoading && !error && <DataTable columns={columns} data={invoices} rowKey={(r) => r.id} />}
      </div>

      <Modal open={!!previewInv} onClose={() => setPreviewInv(null)} title="Tax Invoice Preview" maxWidth="max-w-3xl">
        {previewInv && <InvoicePreview invoice={previewInv} />}
      </Modal>

      <Modal open={!!dispatchInv} onClose={() => setDispatchInv(null)} title={`Dispatch Invoice ${dispatchInv?.invoice_number}`} maxWidth="max-w-md">
        <div className="space-y-4">
          <p className="text-xs text-slate-600">
            Posting dispatch will deduct finished goods from stock and mark the invoice as dispatched.
          </p>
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
              onClick={() => dispatchInv && dispatchMutation.mutate(dispatchInv.id)}
              className="rounded bg-emerald-600 px-3 py-1.5 text-sm font-medium text-white"
            >
              Confirm Dispatch
            </button>
          </div>
        </div>
      </Modal>

      <ConfirmationDialog
        open={!!cancelInv}
        onClose={() => setCancelInv(null)}
        onConfirm={() => cancelInv && cancelMutation.mutate(cancelInv.id)}
        title="Cancel Invoice & Issue Credit Note"
        message={`Cancel ${cancelInv?.invoice_number} and issue an accounting Credit Note? Posted invoices are never deleted.`}
        confirmLabel="Issue Credit Note"
        danger
        loading={cancelMutation.isPending}
      />
    </AppShell>
  );
};
