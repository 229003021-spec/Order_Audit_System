import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Check, Edit3, FileText, XCircle } from 'lucide-react';
import { api, getApiErrorMessage } from '../api/client';
import { useAuth } from '../contexts/AuthContext';
import { AppShell } from '../components/layout/AppShell';
import { ConfirmationDialog } from '../components/ui/ConfirmationDialog';
import { DataTable, Column } from '../components/ui/DataTable';
import { ErrorState } from '../components/ui/ErrorState';
import { LoadingState } from '../components/ui/LoadingState';
import { Modal } from '../components/ui/Modal';
import { StatusBadge } from '../components/ui/StatusBadge';
import { StockIndicator } from '../components/ui/StockIndicator';
import { SalesOrder } from '../types';
import { formatINR, todayISO } from '../utils/format';

export const OrdersAdminPage: React.FC = () => {
  const { user } = useAuth();
  const qc = useQueryClient();
  const isAdmin = user?.role_name === 'ADMIN';

  const [actionError, setActionError] = useState('');
  const [editingOrder, setEditingOrder] = useState<SalesOrder | null>(null);
  const [rejectingOrder, setRejectingOrder] = useState<SalesOrder | null>(null);
  const [editQty, setEditQty] = useState('');
  const [editPrice, setEditPrice] = useState('');

  const { data: orders = [], isLoading, error, refetch } = useQuery<SalesOrder[]>({
    queryKey: ['orders'],
    queryFn: async () => (await api.get('/orders')).data,
  });

  const approveMutation = useMutation({
    mutationFn: async (id: number) => (await api.post(`/orders/${id}/approve`)).data,
    onSuccess: () => {
      setActionError('');
      qc.invalidateQueries({ queryKey: ['orders'] });
    },
    onError: (err) => setActionError(getApiErrorMessage(err)),
  });

  const rejectMutation = useMutation({
    mutationFn: async (id: number) =>
      (await api.post(`/orders/${id}/reject`, { reason: 'Rejected by Admin' })).data,
    onSuccess: () => {
      setActionError('');
      qc.invalidateQueries({ queryKey: ['orders'] });
    },
    onError: (err) => setActionError(getApiErrorMessage(err)),
  });

  const invoiceMutation = useMutation({
    mutationFn: async (id: number) =>
      (await api.post('/invoices', { order_id: id, invoice_date: todayISO() })).data,
    onSuccess: () => {
      setActionError('');
      qc.invalidateQueries({ queryKey: ['orders'] });
      qc.invalidateQueries({ queryKey: ['invoices'] });
    },
    onError: (err) => setActionError(getApiErrorMessage(err)),
  });

  const editMutation = useMutation({
    mutationFn: async () => {
      if (!editingOrder) return;
      const item = editingOrder.items[0];
      return (
        await api.put(`/orders/${editingOrder.id}/edit`, {
          items: [
            {
              product_id: item.product_id,
              quantity: editQty,
              unit_code: item.unit_code,
              unit_price: editPrice,
            },
          ],
          notes: editingOrder.notes,
        })
      ).data;
    },
    onSuccess: () => {
      setEditingOrder(null);
      setActionError('');
      qc.invalidateQueries({ queryKey: ['orders'] });
    },
    onError: (err) => setActionError(getApiErrorMessage(err)),
  });

  const columns: Column<SalesOrder>[] = [
    { key: 'num', header: 'Order #', render: (r) => <span className="font-semibold text-slate-900">{r.order_number}</span> },
    { key: 'date', header: 'Date', render: (r) => r.order_date },
    {
      key: 'cust',
      header: 'Customer',
      render: (r) => (
        <div>
          <div className="font-medium text-slate-900">{r.customer_name}</div>
          <div className="text-xs text-slate-500">{r.customer_state} • {r.salesman_name}</div>
        </div>
      ),
    },
    {
      key: 'items',
      header: 'Product & Qty',
      render: (r) => r.items.map((i) => `${i.product_name} × ${i.quantity}`).join(', '),
    },
    {
      key: 'stock',
      header: 'Stock Availability',
      render: (r) => {
        const av = r.stock_availability[0];
        if (!av) return null;
        return (
          <StockIndicator
            available={av.available_qty}
            shortage={av.shortage_qty}
            unit="pkt"
          />
        );
      },
    },
    { key: 'val', header: 'Order Value', align: 'right', render: (r) => formatINR(r.subtotal_amount) },
    { key: 'status', header: 'Status', render: (r) => <StatusBadge status={r.status} /> },
    {
      key: 'actions',
      header: 'Actions',
      render: (r) =>
        isAdmin ? (
          <div className="flex items-center gap-1.5">
            {r.status === 'SUBMITTED' && (
              <>
                <button
                  onClick={() => {
                    setEditingOrder(r);
                    setEditQty(r.items[0]?.quantity || '1');
                    setEditPrice(r.items[0]?.unit_price || '0');
                  }}
                  title="Edit Qty/Price"
                  className="rounded border border-slate-300 p-1 text-slate-600 hover:bg-slate-100"
                >
                  <Edit3 className="h-3.5 w-3.5" />
                </button>
                <button
                  onClick={() => approveMutation.mutate(r.id)}
                  className="inline-flex items-center gap-1 rounded bg-emerald-600 px-2 py-1 text-xs font-medium text-white hover:bg-emerald-700"
                >
                  <Check className="h-3 w-3" />
                  Approve
                </button>
                <button
                  onClick={() => setRejectingOrder(r)}
                  className="inline-flex items-center gap-1 rounded bg-red-600 px-2 py-1 text-xs font-medium text-white hover:bg-red-700"
                >
                  <XCircle className="h-3 w-3" />
                  Reject
                </button>
              </>
            )}
            {r.status === 'APPROVED' && (
              <button
                onClick={() => invoiceMutation.mutate(r.id)}
                className="inline-flex items-center gap-1 rounded bg-blue-600 px-2.5 py-1 text-xs font-medium text-white hover:bg-blue-700"
              >
                <FileText className="h-3 w-3" />
                Generate Invoice
              </button>
            )}
          </div>
        ) : (
          <span className="text-xs text-slate-400">Read-only</span>
        ),
    },
  ];

  return (
    <AppShell title="Incoming Orders & Approval Queue">
      <div className="space-y-4">
        {actionError && <ErrorState message={actionError} />}
        {isLoading && <LoadingState />}
        {error && <ErrorState message={getApiErrorMessage(error)} onRetry={() => refetch()} />}
        {!isLoading && !error && (
          <DataTable columns={columns} data={orders} rowKey={(r) => r.id} emptyTitle="No sales orders yet" />
        )}
      </div>

      <Modal open={!!editingOrder} onClose={() => setEditingOrder(null)} title={`Edit Order ${editingOrder?.order_number}`} maxWidth="max-w-md">
        <div className="space-y-4">
          <div>
            <label className="block text-xs font-semibold uppercase text-slate-600 mb-1">Quantity</label>
            <input type="number" value={editQty} onChange={(e) => setEditQty(e.target.value)} className="w-full rounded border border-slate-300 px-3 py-2 text-sm" />
          </div>
          <div>
            <label className="block text-xs font-semibold uppercase text-slate-600 mb-1">Unit Price (INR)</label>
            <input type="number" step="0.01" value={editPrice} onChange={(e) => setEditPrice(e.target.value)} className="w-full rounded border border-slate-300 px-3 py-2 text-sm" />
          </div>
          <div className="flex justify-end gap-2">
            <button onClick={() => setEditingOrder(null)} className="rounded border border-slate-300 px-3 py-1.5 text-sm">Cancel</button>
            <button onClick={() => editMutation.mutate()} className="rounded bg-blue-600 px-3 py-1.5 text-sm font-medium text-white">Save Audit Edit</button>
          </div>
        </div>
      </Modal>

      <ConfirmationDialog
        open={!!rejectingOrder}
        onClose={() => setRejectingOrder(null)}
        onConfirm={() => {
          if (rejectingOrder) rejectMutation.mutate(rejectingOrder.id);
          setRejectingOrder(null);
        }}
        title="Reject Sales Order"
        message={`Are you sure you want to reject order ${rejectingOrder?.order_number}? This action is recorded in the audit log.`}
        confirmLabel="Reject Order"
        danger
      />
    </AppShell>
  );
};
