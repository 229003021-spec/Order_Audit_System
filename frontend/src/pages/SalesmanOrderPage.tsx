import React, { useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CloudOff, Plus, RefreshCw, Send, Trash2, Wifi, WifiOff } from 'lucide-react';
import { api, getApiErrorMessage } from '../api/client';
import { AppShell } from '../components/layout/AppShell';
import { SearchInput } from '../components/ui/SearchInput';
import { StatusBadge } from '../components/ui/StatusBadge';
import { Customer, Product, SalesOrder } from '../types';
import { formatINR, todayISO } from '../utils/format';
import {
  listOfflineOrders,
  OfflineOrderDraft,
  removeOfflineOrder,
  saveOfflineOrder,
} from '../utils/offlineOrders';

interface LineDraft {
  productId: number | '';
  quantity: string;
}

export const SalesmanOrderPage: React.FC = () => {
  const qc = useQueryClient();
  const [customerSearch, setCustomerSearch] = useState('');
  const [selectedCustomerId, setSelectedCustomerId] = useState<number | ''>('');
  const [lines, setLines] = useState<LineDraft[]>([{ productId: '', quantity: '20' }]);
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [notes, setNotes] = useState('');
  const [feedback, setFeedback] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);
  const [isOnline, setIsOnline] = useState(navigator.onLine);
  const [offlineDrafts, setOfflineDrafts] = useState<OfflineOrderDraft[]>([]);

  const { data: customers = [] } = useQuery<Customer[]>({
    queryKey: ['customers'],
    queryFn: async () => (await api.get('/masters/customers')).data,
  });

  const { data: products = [] } = useQuery<Product[]>({
    queryKey: ['products'],
    queryFn: async () => (await api.get('/masters/products')).data,
  });

  const { data: orders = [] } = useQuery<SalesOrder[]>({
    queryKey: ['my-orders'],
    queryFn: async () => (await api.get('/orders')).data,
  });

  const loadDrafts = async () => {
    const drafts = await listOfflineOrders();
    setOfflineDrafts(drafts);
  };

  useEffect(() => {
    loadDrafts();
    const onOnline = () => setIsOnline(true);
    const onOffline = () => setIsOnline(false);
    window.addEventListener('online', onOnline);
    window.addEventListener('offline', onOffline);
    return () => {
      window.removeEventListener('online', onOnline);
      window.removeEventListener('offline', onOffline);
    };
  }, []);

  const syncOfflineDrafts = async () => {
    const drafts = await listOfflineOrders();
    let synced = 0;
    let failed = 0;
    for (const d of drafts) {
      try {
        await api.post('/orders', {
          customer_id: d.customer_id,
          order_date: d.order_date,
          notes: d.notes,
          idempotency_key: d.idempotencyKey,
          submit_immediately: true,
          items: d.items.map((it) => ({
            product_id: it.product_id,
            quantity: it.quantity,
            unit_code: it.unit_code,
          })),
        });
        await removeOfflineOrder(d.localId);
        synced += 1;
      } catch (err) {
        failed += 1;
        await saveOfflineOrder({ ...d, syncError: getApiErrorMessage(err) });
      }
    }
    await loadDrafts();
    qc.invalidateQueries({ queryKey: ['my-orders'] });
    setFeedback({
      type: failed > 0 ? 'err' : 'ok',
      text: `Synced ${synced} offline order(s)${failed > 0 ? `; ${failed} failed server validation` : ''}.`,
    });
  };

  useEffect(() => {
    if (isOnline && offlineDrafts.length > 0) {
      syncOfflineDrafts();
    }
  }, [isOnline]);

  const createOrderMutation = useMutation({
    mutationFn: async () => {
      const cust = customers.find((c) => c.id === Number(selectedCustomerId));
      if (!cust) throw new Error('Select a customer');

      const resolvedItems = lines.map((line) => {
        const prod = products.find((p) => p.id === Number(line.productId));
        if (!prod || Number(line.quantity) <= 0) {
          throw new Error('Select valid products and positive quantities');
        }
        return {
          product_id: prod.id,
          product_name: prod.name,
          quantity: line.quantity,
          unit_code: prod.unit_code,
          unit_price: prod.selling_price,
        };
      });

      const key = `ord-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;

      if (!navigator.onLine) {
        await saveOfflineOrder({
          localId: key,
          idempotencyKey: key,
          customer_id: cust.id,
          customer_name: cust.name,
          order_date: todayISO(),
          notes,
          items: resolvedItems,
          createdAt: new Date().toISOString(),
        });
        await loadDrafts();
        return { offline: true };
      }

      const res = await api.post('/orders', {
        customer_id: cust.id,
        order_date: todayISO(),
        notes,
        idempotency_key: key,
        submit_immediately: true,
        items: resolvedItems.map((it) => ({
          product_id: it.product_id,
          quantity: it.quantity,
          unit_code: it.unit_code,
        })),
      });
      return { offline: false, order: res.data };
    },
    onSuccess: (res) => {
      if (res.offline) {
        setFeedback({ type: 'ok', text: 'Offline mode: order saved locally in IndexedDB and will sync automatically.' });
      } else {
        setFeedback({ type: 'ok', text: `Order ${res.order.order_number} submitted successfully!` });
        qc.invalidateQueries({ queryKey: ['my-orders'] });
      }
      setNotes('');
      setLines([{ productId: '', quantity: '20' }]);
    },
    onError: (err) => setFeedback({ type: 'err', text: getApiErrorMessage(err) }),
  });

  const filteredCustomers = customers.filter((c) =>
    c.name.toLowerCase().includes(customerSearch.toLowerCase()) ||
    c.state.toLowerCase().includes(customerSearch.toLowerCase())
  );

  const estSubtotal = lines.reduce((sum, line) => {
    const prod = products.find((p) => p.id === Number(line.productId));
    return sum + (prod ? Number(prod.selling_price) * Number(line.quantity || 0) : 0);
  }, 0);

  const hasValidLines = lines.length > 0 && lines.every((l) => l.productId && Number(l.quantity) > 0);
  const visibleOrders = orders.filter((o) => statusFilter === 'ALL' || o.status === statusFilter);

  return (
    <AppShell title="Mobile Field Order Entry">
      <div className="max-w-3xl mx-auto space-y-6">
        <div
          className={`flex items-center justify-between rounded-lg border px-4 py-2.5 text-xs font-medium ${
            isOnline
              ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
              : 'border-amber-200 bg-amber-50 text-amber-800'
          }`}
        >
          <span className="flex items-center gap-2">
            {isOnline ? <Wifi className="h-4 w-4" /> : <WifiOff className="h-4 w-4" />}
            {isOnline ? 'Connected to FactoryFlow Server' : 'Offline Mode — Orders saved locally in IndexedDB'}
          </span>
          {offlineDrafts.length > 0 && (
            <button
              onClick={syncOfflineDrafts}
              className="inline-flex items-center gap-1 rounded bg-amber-700 px-2.5 py-1 text-white"
            >
              <RefreshCw className="h-3 w-3" />
              Sync {offlineDrafts.length} Pending
            </button>
          )}
        </div>

        {feedback && (
          <div
            className={`rounded-lg border px-4 py-3 text-sm ${
              feedback.type === 'ok'
                ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
                : 'border-red-200 bg-red-50 text-red-700'
            }`}
          >
            {feedback.text}
          </div>
        )}

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
          <h2 className="text-base font-bold text-slate-900">New Customer Order</h2>

          <div>
            <label className="block text-xs font-semibold uppercase text-slate-600 mb-1.5">Search & Select Customer</label>
            <SearchInput
              value={customerSearch}
              onChange={setCustomerSearch}
              placeholder="Filter assigned customers..."
              className="mb-2"
            />
            <select
              value={selectedCustomerId}
              onChange={(e) => setSelectedCustomerId(e.target.value ? Number(e.target.value) : '')}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-3 text-base text-slate-900 focus:border-blue-500 focus:outline-none"
            >
              <option value="">-- Choose Customer --</option>
              {filteredCustomers.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name} ({c.customer_type} — {c.state})
                </option>
              ))}
            </select>
          </div>

          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <label className="block text-xs font-semibold uppercase text-slate-600">Products & Quantities</label>
              <button
                type="button"
                onClick={() => setLines((prev) => [...prev, { productId: '', quantity: '10' }])}
                className="inline-flex items-center gap-1 text-xs font-semibold text-blue-600 hover:text-blue-700"
              >
                <Plus className="h-3.5 w-3.5" /> Add Product
              </button>
            </div>
            {lines.map((line, idx) => (
              <div key={idx} className="grid grid-cols-12 gap-2 items-center">
                <select
                  value={line.productId}
                  onChange={(e) => {
                    const next = [...lines];
                    next[idx].productId = e.target.value ? Number(e.target.value) : '';
                    setLines(next);
                  }}
                  className="col-span-7 rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm text-slate-900 focus:border-blue-500 focus:outline-none"
                >
                  <option value="">-- Choose Product --</option>
                  {products.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name} — {formatINR(p.selling_price)} / {p.unit_code}
                    </option>
                  ))}
                </select>
                <input
                  type="number"
                  min="1"
                  step="1"
                  value={line.quantity}
                  onChange={(e) => {
                    const next = [...lines];
                    next[idx].quantity = e.target.value;
                    setLines(next);
                  }}
                  className="col-span-4 rounded-lg border border-slate-300 px-3 py-2.5 text-sm font-semibold text-slate-900 focus:border-blue-500 focus:outline-none"
                />
                <button
                  type="button"
                  disabled={lines.length === 1}
                  onClick={() => setLines((prev) => prev.filter((_, i) => i !== idx))}
                  className="col-span-1 flex justify-center text-slate-400 hover:text-red-600 disabled:opacity-30"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            ))}
          </div>

          <div className="rounded-lg bg-slate-50 border border-slate-200 p-3 flex items-center justify-between">
            <span className="text-xs text-slate-500">Order Subtotal (Excl. GST)</span>
            <span className="text-xl font-bold text-slate-900">{formatINR(estSubtotal)}</span>
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase text-slate-600 mb-1.5">Notes</label>
            <input
              type="text"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Delivery instructions or PO reference..."
              className="w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm"
            />
          </div>

          <button
            type="button"
            disabled={createOrderMutation.isPending || !selectedCustomerId || !hasValidLines}
            onClick={() => createOrderMutation.mutate()}
            className="flex w-full items-center justify-center gap-2 rounded-lg bg-blue-600 py-3.5 text-base font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
          >
            <Send className="h-5 w-5" />
            {createOrderMutation.isPending ? 'Submitting...' : 'Submit Order'}
          </button>
        </div>

        {offlineDrafts.length > 0 && (
          <div className="rounded-lg border border-amber-200 bg-amber-50 p-4 space-y-2">
            <div className="flex items-center gap-2 text-sm font-semibold text-amber-900">
              <CloudOff className="h-4 w-4" />
              Offline Pending Queue ({offlineDrafts.length})
            </div>
            {offlineDrafts.map((d) => (
              <div key={d.localId} className="rounded bg-white p-2.5 text-xs flex flex-wrap justify-between gap-2 border border-amber-200">
                <div>
                  <span className="font-medium">{d.customer_name}</span> — {d.items.map((i) => `${i.product_name} x ${i.quantity}`).join(', ')}
                  {d.syncError && <div className="text-red-600 mt-0.5">Sync error: {d.syncError}</div>}
                </div>
                <span className={d.syncError ? 'text-red-700 font-semibold' : 'text-amber-700 font-medium'}>
                  {d.syncError ? 'Failed' : 'Queued'}
                </span>
              </div>
            ))}
          </div>
        )}

        <div className="rounded-lg border border-slate-200 bg-white p-4 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h3 className="text-sm font-semibold text-slate-900">My Order History ({visibleOrders.length})</h3>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="rounded border border-slate-300 px-2.5 py-1 text-xs text-slate-700"
            >
              <option value="ALL">All Statuses</option>
              <option value="SUBMITTED">SUBMITTED</option>
              <option value="APPROVED">APPROVED</option>
              <option value="INVOICED">INVOICED</option>
              <option value="DISPATCHED">DISPATCHED</option>
              <option value="REJECTED">REJECTED</option>
            </select>
          </div>
          <div className="divide-y divide-slate-100">
            {visibleOrders.map((ord) => (
              <div key={ord.id} className="py-3 flex flex-wrap items-center justify-between gap-2">
                <div>
                  <div className="text-sm font-semibold text-slate-900">
                    {ord.order_number} — {ord.customer_name}
                  </div>
                  <div className="text-xs text-slate-500">
                    {ord.order_date} • {ord.items.map((i) => `${i.product_name} (${i.quantity})`).join(', ')}
                  </div>
                </div>
                <div className="flex items-center gap-3">
                  <span className="text-sm font-bold text-slate-900">{formatINR(ord.subtotal_amount)}</span>
                  <StatusBadge status={ord.status} />
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </AppShell>
  );
};
