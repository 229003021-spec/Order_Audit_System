import React, { useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Plus } from 'lucide-react';
import { api, getApiErrorMessage } from '../api/client';
import { useAuth } from '../contexts/AuthContext';
import { AppShell } from '../components/layout/AppShell';
import { DataTable, Column } from '../components/ui/DataTable';
import { ErrorState } from '../components/ui/ErrorState';
import { LoadingState } from '../components/ui/LoadingState';
import { Modal } from '../components/ui/Modal';
import { Customer, Invoice } from '../types';
import { formatINR, todayISO } from '../utils/format';

export const PaymentsPage: React.FC = () => {
  const { user } = useAuth();
  const qc = useQueryClient();
  const isAdmin = user?.role_name === 'ADMIN';

  const [openModal, setOpenModal] = useState(false);
  const [filterCustomerId, setFilterCustomerId] = useState('');
  const [customerId, setCustomerId] = useState('');
  const [targetInvoiceId, setTargetInvoiceId] = useState('');
  const [amount, setAmount] = useState('');
  const [method, setMethod] = useState('NEFT');
  const [reference, setReference] = useState('');
  const [errMsg, setErrMsg] = useState('');

  const { data: payments = [], isLoading } = useQuery<any[]>({
    queryKey: ['payments'],
    queryFn: async () => (await api.get('/payments')).data,
  });

  const { data: ageing = [] } = useQuery<any[]>({
    queryKey: ['receivables'],
    queryFn: async () => (await api.get('/payments/receivables')).data,
  });

  const { data: customers = [] } = useQuery<Customer[]>({
    queryKey: ['customers'],
    queryFn: async () => (await api.get('/masters/customers')).data,
  });

  const { data: invoices = [] } = useQuery<Invoice[]>({
    queryKey: ['invoices'],
    queryFn: async () => (await api.get('/invoices')).data,
  });

  const customerOpenInvoices = useMemo(
    () =>
      invoices.filter(
        (inv) =>
          inv.customer_id === Number(customerId) &&
          inv.status === 'POSTED' &&
          Number(inv.outstanding_amount) > 0
      ),
    [invoices, customerId]
  );

  const filteredPayments = useMemo(
    () =>
      payments.filter(
        (p) => !filterCustomerId || p.customer_id === Number(filterCustomerId)
      ),
    [payments, filterCustomerId]
  );

  const createPayment = useMutation({
    mutationFn: async () =>
      (
        await api.post('/payments', {
          customer_id: Number(customerId),
          payment_date: todayISO(),
          amount,
          payment_method: method,
          transaction_reference: reference || undefined,
          allocations: targetInvoiceId
            ? [{ invoice_id: Number(targetInvoiceId), amount }]
            : undefined,
        })
      ).data,
    onSuccess: () => {
      setOpenModal(false);
      setAmount('');
      setReference('');
      setTargetInvoiceId('');
      setErrMsg('');
      qc.invalidateQueries({ queryKey: ['payments'] });
      qc.invalidateQueries({ queryKey: ['receivables'] });
      qc.invalidateQueries({ queryKey: ['invoices'] });
    },
    onError: (err) => setErrMsg(getApiErrorMessage(err)),
  });

  const paymentCols: Column<any>[] = [
    { key: 'num', header: 'Payment #', render: (r) => <span className="font-semibold">{r.payment_number}</span> },
    { key: 'date', header: 'Date', render: (r) => r.payment_date },
    { key: 'cust', header: 'Customer', render: (r) => r.customer_name },
    { key: 'method', header: 'Method', render: (r) => r.payment_method },
    { key: 'ref', header: 'Reference', render: (r) => r.transaction_reference || '-' },
    { key: 'amt', header: 'Amount', align: 'right', render: (r) => <span className="font-semibold text-emerald-700">{formatINR(r.amount)}</span> },
  ];

  const ageingCols: Column<any>[] = [
    { key: 'cust', header: 'Customer', render: (r) => <span className="font-semibold">{r.customer_name}</span> },
    { key: 'inv', header: 'Invoiced', align: 'right', render: (r) => formatINR(r.total_invoiced) },
    { key: 'paid', header: 'Paid', align: 'right', render: (r) => formatINR(r.total_paid) },
    { key: 'out', header: 'Outstanding', align: 'right', render: (r) => <span className="font-bold text-red-700">{formatINR(r.total_outstanding)}</span> },
    { key: 'b0', header: '0–30d', align: 'right', render: (r) => formatINR(r.bucket_0_30) },
    { key: 'b31', header: '31–60d', align: 'right', render: (r) => formatINR(r.bucket_31_60) },
    { key: 'b61', header: '61–90d', align: 'right', render: (r) => formatINR(r.bucket_61_90) },
    { key: 'b90', header: '90+d', align: 'right', render: (r) => formatINR(r.bucket_above_90) },
  ];

  return (
    <AppShell title="Customer Payments & Receivables Ageing">
      <div className="space-y-6">
        <div className="flex justify-between items-center">
          <h2 className="text-sm font-semibold text-slate-800">Receivables Ageing Summary</h2>
          {isAdmin && (
            <button
              onClick={() => {
                setErrMsg('');
                setOpenModal(true);
              }}
              className="inline-flex items-center gap-1.5 rounded-md bg-blue-600 px-3 py-2 text-xs font-semibold text-white hover:bg-blue-700"
            >
              <Plus className="h-4 w-4" />
              Record Payment
            </button>
          )}
        </div>

        {errMsg && <ErrorState message={errMsg} />}
        {isLoading ? <LoadingState /> : <DataTable columns={ageingCols} data={ageing} rowKey={(r) => r.customer_id} />}

        <div className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-sm font-semibold text-slate-800">Payment History Ledger ({filteredPayments.length})</h2>
            <select
              value={filterCustomerId}
              onChange={(e) => setFilterCustomerId(e.target.value)}
              className="rounded border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-700"
            >
              <option value="">All Customers</option>
              {customers.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
          </div>
          <DataTable columns={paymentCols} data={filteredPayments} rowKey={(r) => r.id} />
        </div>
      </div>

      <Modal open={openModal} onClose={() => setOpenModal(false)} title="Record Customer Payment" maxWidth="max-w-md">
        <div className="space-y-4">
          <div>
            <label className="block text-xs font-semibold uppercase text-slate-600 mb-1">Customer</label>
            <select
              value={customerId}
              onChange={(e) => {
                setCustomerId(e.target.value);
                setTargetInvoiceId('');
              }}
              className="w-full rounded border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="">Select customer...</option>
              {customers.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
          </div>
          {customerId && (
            <div>
              <label className="block text-xs font-semibold uppercase text-slate-600 mb-1">Allocate to Invoice</label>
              <select
                value={targetInvoiceId}
                onChange={(e) => {
                  const invId = e.target.value;
                  setTargetInvoiceId(invId);
                  const chosen = customerOpenInvoices.find((i) => String(i.id) === invId);
                  if (chosen && !amount) {
                    setAmount(chosen.outstanding_amount);
                  }
                }}
                className="w-full rounded border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="">Auto-allocate FIFO across open invoices</option>
                {customerOpenInvoices.map((inv) => (
                  <option key={inv.id} value={inv.id}>
                    {inv.invoice_number} — Outstanding {formatINR(inv.outstanding_amount)}
                  </option>
                ))}
              </select>
            </div>
          )}
          <div>
            <label className="block text-xs font-semibold uppercase text-slate-600 mb-1">Amount (INR)</label>
            <input type="number" step="0.01" min="0.01" value={amount} onChange={(e) => setAmount(e.target.value)} className="w-full rounded border border-slate-300 px-3 py-2 text-sm" />
          </div>
          <div>
            <label className="block text-xs font-semibold uppercase text-slate-600 mb-1">Payment Method</label>
            <select value={method} onChange={(e) => setMethod(e.target.value)} className="w-full rounded border border-slate-300 px-3 py-2 text-sm">
              <option value="NEFT">NEFT / RTGS</option>
              <option value="UPI">UPI</option>
              <option value="CHEQUE">Cheque</option>
              <option value="CASH">Cash</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold uppercase text-slate-600 mb-1">Transaction Reference</label>
            <input type="text" value={reference} onChange={(e) => setReference(e.target.value)} className="w-full rounded border border-slate-300 px-3 py-2 text-sm" />
          </div>
          <div className="flex justify-end gap-2">
            <button onClick={() => setOpenModal(false)} className="rounded border border-slate-300 px-3 py-1.5 text-sm">Cancel</button>
            <button
              disabled={!customerId || !amount || Number(amount) <= 0 || createPayment.isPending}
              onClick={() => createPayment.mutate()}
              className="rounded bg-blue-600 px-3 py-1.5 text-sm font-medium text-white disabled:opacity-50"
            >
              {createPayment.isPending ? 'Saving...' : 'Save & Allocate'}
            </button>
          </div>
        </div>
      </Modal>
    </AppShell>
  );
};
