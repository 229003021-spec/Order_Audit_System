import React, { useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CloudOff, RefreshCw, Send, Wifi, WifiOff } from 'lucide-react';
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

export const SalesmanOrderPage: React.FC = () => {
  const qc = useQueryClient();
  const [customerSearch, setCustomerSearch] = useState('');
  const [selectedCustomerId, setSelectedCustomerId] = useState<number | ''>('');
  const [selectedProductId, setSelectedProductId] = useState<number | ''>('');
  const [quantity, setQuantity] = useState('20');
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
      const prod = products.find((p) => p.id === Number(selectedProductId));
      if (!cust || !prod) throw new Error('Select both a customer and a product');

      const key = `ord-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;

      if (!navigator.onLine) {
        await saveOfflineOrder({
          localId: key,
          idempotencyKey: key,
          customer_id: cust.id,
          customer_name: cust.name,
          order_date: todayISO(),
          notes,
          items: [
            {
              product_id: prod.id,
              product_name: prod.name,
              quantity,
              unit_code: prod.unit_code,
              unit_price: prod.selling_price,
            },
          ],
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
        items: [{ product_id: prod.id, quantity, unit_code: prod.unit_code }],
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
    },
    onError: (err) => setFeedback({ type: 'err', text: getApiErrorMessage(err) }),
  });

  const filteredCustomers = customers.filter((c) =>
    c.name.toLowerCase().includes(customerSearch.toLowerCase()) ||
    c.state.toLowerCase().includes(customerSearch.toLowerCase())
  );

  const selectedProduct = products.find((p) => p.id === Number(selectedProductId));
  const estSubtotal = selectedProduct ? Number(selectedProduct.selling_price) * Number(quantity || 0) : 0;

  return (
    <AppShell title="Mobile Field Order Entry">
      <div className="max-w-3xl mx-auto space-y-6">
        {/* Connectivity Banner */}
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

        {/* Touch-friendly Order Entry Card */}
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

          <div>
            <label className="block text-xs font-semibold uppercase text-slate-600 mb-1.5">Product</label>
            <select
              value={selectedProductId}
              onChange={(e) => setSelectedProductId(e.target.value ? Number(e.target.value) : '')}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-3 text-base text-slate-900 focus:border-blue-500 focus:outline-none"
            >
              <option value="">-- Choose Product --</option>
              {products.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} — {formatINR(p.selling_price)} / {p.unit_code}
                </option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold uppercase text-slate-600 mb-1.5">
                Quantity ({selectedProduct?.unit_code || 'packets'})
              </label>
              <input
                type="number"
                min="1"
                step="1"
                value={quantity}
                onChange={(e) => setQuantity(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-3 text-lg font-semibold text-slate-900 focus:border-blue-500 focus:outline-none"
              />
            </div>

            <div className="rounded-lg bg-slate-50 border border-slate-200 p-3 flex flex-col justify-center">
              <span className="text-xs text-slate-500">Order Subtotal (Excl. GST)</span>
              <span className="text-xl font-bold text-slate-900">{formatINR(estSubtotal)}</span>
              {selectedProduct && (
                <span className="text-[11px] text-slate-500">+{selectedProduct.gst_rate}% GST on invoicing</span>
              )}
            </div>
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
            disabled={createOrderMutation.isPending || !selectedCustomerId || !selectedProductId}
            onClick={() => createOrderMutation.mutate()}
            className="flex w-full items-center justify-center gap-2 rounded-lg bg-blue-600 py-3.5 text-base font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
          >
            <Send className="h-5 w-5" />
            {createOrderMutation.isPending ? 'Submitting...' : 'Submit Order'}
          </button>
        </div>

        {/* Offline Queue */}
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

        {/* Order History */}
        <div className="rounded-lg border border-slate-200 bg-white p-4 space-y-3">
          <h3 className="text-sm font-semibold text-slate-900">My Order History ({orders.length})</h3>
          <div className="divide-y divide-slate-100">
            {orders.map((ord) => (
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
