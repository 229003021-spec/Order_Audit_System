import React, { useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Check, Edit3, FileText, XCircle } from 'lucide-react';
import { api, getApiErrorMessage } from '../api/client';
import { useAuth } from '../contexts/AuthContext';
import { AppShell } from '../components/layout/AppShell';
import { DataTable, Column } from '../components/ui/DataTable';
import { ErrorState } from '../components/ui/ErrorState';
import { LoadingState } from '../components/ui/LoadingState';
import { Modal } from '../components/ui/Modal';
import { SearchInput } from '../components/ui/SearchInput';
import { StatusBadge } from '../components/ui/StatusBadge';
import { StockIndicator } from '../components/ui/StockIndicator';
import { SalesOrder } from '../types';
import { formatINR, todayISO } from '../utils/format';

export const OrdersAdminPage: React.FC = () => {
  const { user } = useAuth();
  const qc = useQueryClient();
  const isAdmin = user?.role_name === 'ADMIN';

  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [actionError, setActionError] = useState('');
  const [editingOrder, setEditingOrder] = useState<SalesOrder | null>(null);
  const [editItems, setEditItems] = useState<{ product_id: number; product_name: string; quantity: string; unit_code: string; unit_price: string }[]>([]);
  const [rejectingOrder, setRejectingOrder] = useState<SalesOrder | null>(null);
  const [rejectReason, setRejectReason] = useState('Insufficient stock or customer hold');

  const { data: orders = [], isLoading, error, refetch } = useQuery<SalesOrder[]>({
    queryKey: ['orders'],
    queryFn: async () => (await api.get('/orders')).data,
  });

  const filteredOrders = useMemo(() => {
    const q = search.trim().toLowerCase();
    return orders.filter((o) => {
      if (statusFilter !== 'ALL' && o.status !== statusFilter) return false;
      if (!q) return true;
      return (
        o.order_number.toLowerCase().includes(q) ||
        o.customer_name.toLowerCase().includes(q) ||
        o.salesman_name.toLowerCase().includes(q) ||
        o.items.some((i) => i.product_name.toLowerCase().includes(q))
      );
    });
  }, [orders, search, statusFilter]);

  const approveMutation = useMutation({
    mutationFn: async (id: number) => (await api.post(`/orders/${id}/approve`)).data,
    onSuccess: () => {
      setActionError('');
      qc.invalidateQueries({ queryKey: ['orders'] });
    },
    onError: (err) => setActionError(getApiErrorMessage(err)),
  });

  const rejectMutation = useMutation({
    mutationFn: async ({ id, reason }: { id: number; reason: string }) =>
      (await api.post(`/orders/${id}/reject`, { reason: reason || 'Rejected by Admin' })).data,
    onSuccess: () => {
      setRejectingOrder(null);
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
      return (
        await api.put(`/orders/${editingOrder.id}/edit`, {
          items: editItems.map((it) => ({
            product_id: it.product_id,
            quantity: it.quantity,
            unit_code: it.unit_code,
            unit_price: it.unit_price,
          })),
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
                    setEditItems(
                      r.items.map((it) => ({
                        product_id: it.product_id,
                        product_name: it.product_name,
                        quantity: it.quantity,
                        unit_code: it.unit_code,
                        unit_price: it.unit_price,
                      }))
                    );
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
                  onClick={() => {
                    setRejectReason('Insufficient stock or customer hold');
                    setRejectingOrder(r);
                  }}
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
        <div className="flex flex-wrap items-center gap-3">
          <SearchInput
            value={search}
            onChange={setSearch}
            placeholder="Search order #, customer, salesman, product..."
            className="w-72"
          />
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-md border border-slate-300 bg-white px-3 py-2 text-sm text-slate-700"
          >
            <option value="ALL">All Statuses</option>
            <option value="SUBMITTED">SUBMITTED</option>
            <option value="APPROVED">APPROVED</option>
            <option value="INVOICED">INVOICED</option>
            <option value="DISPATCHED">DISPATCHED</option>
            <option value="REJECTED">REJECTED</option>
          </select>
        </div>

        {actionError && <ErrorState message={actionError} />}
        {isLoading && <LoadingState />}
        {error && <ErrorState message={getApiErrorMessage(error)} onRetry={() => refetch()} />}
        {!isLoading && !error && (
          <DataTable columns={columns} data={filteredOrders} rowKey={(r) => r.id} emptyTitle="No sales orders found" />
        )}
      </div>

      <Modal open={!!editingOrder} onClose={() => setEditingOrder(null)} title={`Edit Order ${editingOrder?.order_number}`} maxWidth="max-w-lg">
        <div className="space-y-3">
          {editItems.map((it, idx) => (
            <div key={it.product_id} className="grid grid-cols-12 gap-2 items-center">
              <span className="col-span-5 text-xs font-medium text-slate-800">{it.product_name}</span>
              <input
                type="number"
                value={it.quantity}
                onChange={(e) => {
                  const next = [...editItems];
                  next[idx].quantity = e.target.value;
                  setEditItems(next);
                }}
                placeholder="Qty"
                className="col-span-3 rounded border border-slate-300 px-2.5 py-1.5 text-sm"
              />
              <input
                type="number"
                step="0.01"
                value={it.unit_price}
                onChange={(e) => {
                  const next = [...editItems];
                  next[idx].unit_price = e.target.value;
                  setEditItems(next);
                }}
                placeholder="Unit Price"
                className="col-span-4 rounded border border-slate-300 px-2.5 py-1.5 text-sm"
              />
            </div>
          ))}
          <div className="flex justify-end gap-2 pt-2">
            <button onClick={() => setEditingOrder(null)} className="rounded border border-slate-300 px-3 py-1.5 text-sm">Cancel</button>
            <button onClick={() => editMutation.mutate()} className="rounded bg-blue-600 px-3 py-1.5 text-sm font-medium text-white">Save Audit Edit</button>
          </div>
        </div>
      </Modal>

      <Modal open={!!rejectingOrder} onClose={() => setRejectingOrder(null)} title={`Reject Order ${rejectingOrder?.order_number}`} maxWidth="max-w-md">
        <div className="space-y-4">
          <p className="text-xs text-slate-600">
            Provide a reason for rejecting order <b>{rejectingOrder?.order_number}</b>. This is recorded in the audit log.
          </p>
          <input
            type="text"
            value={rejectReason}
            onChange={(e) => setRejectReason(e.target.value)}
            placeholder="Rejection reason..."
            className="w-full rounded border border-slate-300 px-3 py-2 text-sm"
          />
          <div className="flex justify-end gap-2">
            <button onClick={() => setRejectingOrder(null)} className="rounded border border-slate-300 px-3 py-1.5 text-sm">Cancel</button>
            <button
              onClick={() => rejectingOrder && rejectMutation.mutate({ id: rejectingOrder.id, reason: rejectReason })}
              className="rounded bg-red-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-red-700"
            >
              Confirm Reject
            </button>
          </div>
        </div>
      </Modal>
    </AppShell>
  );
};
