import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  Activity,
  AlertTriangle,
  Boxes,
  ClipboardList,
  Factory,
  IndianRupee,
  ShoppingBag,
  TrendingUp,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api, getApiErrorMessage } from '../api/client';
import { AppShell } from '../components/layout/AppShell';
import { DateRangePicker } from '../components/ui/DateRangePicker';
import { ErrorState } from '../components/ui/ErrorState';
import { LoadingState } from '../components/ui/LoadingState';
import { StatCard } from '../components/ui/StatCard';
import { StatusBadge } from '../components/ui/StatusBadge';
import { VarianceAlert } from '../components/ui/VarianceAlert';
import { formatINR, formatNumber, todayISO } from '../utils/format';

export const OwnerDashboardPage: React.FC = () => {
  const defaultEnd = todayISO() > '2026-11-30' ? todayISO() : '2026-11-30';
  const [startDate, setStartDate] = useState('2026-11-01');
  const [endDate, setEndDate] = useState(defaultEnd);

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['owner-dashboard', startDate, endDate],
    queryFn: async () => {
      const res = await api.get('/dashboard/owner', {
        params: { start_date: startDate || undefined, end_date: endDate || undefined },
      });
      return res.data;
    },
  });

  return (
    <AppShell title="Owner Executive Dashboard">
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-lg border border-slate-200 bg-white p-4">
          <div>
            <h2 className="text-sm font-semibold text-slate-800">Operational & Financial Overview</h2>
            <p className="text-xs text-slate-500">Live database-backed metrics across production, inventory, GST sales, purchases, and receivables</p>
          </div>
          <DateRangePicker
            startDate={startDate}
            endDate={endDate}
            onStartChange={setStartDate}
            onEndChange={setEndDate}
          />
        </div>

        {isLoading && <LoadingState />}
        {error && <ErrorState message={getApiErrorMessage(error)} onRetry={() => refetch()} />}

        {data && (
          <>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              <StatCard
                title="Total Sales (Period)"
                value={formatINR(data.total_sales ?? data.todays_sales)}
                subtitle={`Today/As-Of: ${formatINR(data.todays_sales)} (${data.todays_orders} orders)`}
                icon={<IndianRupee className="h-4 w-4" />}
                tone="success"
              />
              <StatCard
                title="Total Purchases (Period)"
                value={formatINR(data.total_purchases ?? '0.00')}
                subtitle="Posted material receipts"
                icon={<ShoppingBag className="h-4 w-4" />}
              />
              <StatCard
                title="Pending Orders"
                value={data.pending_approvals}
                subtitle="Submitted orders awaiting approval"
                icon={<ClipboardList className="h-4 w-4" />}
                tone={data.pending_approvals > 0 ? 'warning' : 'default'}
              />
              <StatCard
                title="Outstanding Payments"
                value={formatINR(data.customer_outstanding_balance)}
                subtitle={`Cost/Packet: ${formatINR(data.latest_cost_per_packet)}`}
                icon={<TrendingUp className="h-4 w-4" />}
                tone={Number(data.customer_outstanding_balance) > 0 ? 'warning' : 'default'}
              />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              <StatCard
                title="Finished Goods Stock"
                value={`${formatNumber(data.finished_goods_stock_qty)} pkt`}
                icon={<Boxes className="h-4 w-4" />}
              />
              <StatCard
                title="Raw Material Stock"
                value={formatINR(data.raw_material_stock_value)}
                icon={<Boxes className="h-4 w-4" />}
              />
              <StatCard
                title="Packaging Stock"
                value={formatINR(data.packaging_stock_value)}
                subtitle={`${formatNumber(data.packaging_stock_qty)} pieces on hand`}
                icon={<Boxes className="h-4 w-4" />}
              />
              <StatCard
                title="Production Runs"
                value={data.production_runs_count}
                subtitle={`Latest packet cost: ${formatINR(data.latest_cost_per_packet)}`}
                icon={<Factory className="h-4 w-4" />}
              />
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <div className="rounded-lg border border-slate-200 bg-white p-4">
                <h3 className="text-sm font-semibold text-slate-800 mb-3">Monthly Sales Trend (INR)</h3>
                <div className="h-60">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={data.monthly_sales_trend}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="month" fontSize={12} />
                      <YAxis fontSize={12} />
                      <Tooltip />
                      <Bar dataKey="sales" fill="#2563eb" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="rounded-lg border border-slate-200 bg-white p-4">
                <h3 className="text-sm font-semibold text-slate-800 mb-3">Production Output Trend (Packets)</h3>
                <div className="h-60">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={data.production_output_trend}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="month" fontSize={12} />
                      <YAxis fontSize={12} />
                      <Tooltip />
                      <Bar dataKey="good_output" fill="#059669" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              <div className="rounded-lg border border-slate-200 bg-white p-4">
                <h3 className="text-sm font-semibold text-slate-800 mb-3 flex items-center gap-2">
                  <AlertTriangle className="h-4 w-4 text-red-600" />
                  Production Variance Alerts ({data.variance_alerts.length})
                </h3>
                {data.variance_alerts.length === 0 ? (
                  <p className="text-xs text-slate-500">All production runs are within tolerance.</p>
                ) : (
                  <div className="space-y-2">
                    {data.variance_alerts.map((v: any) => (
                      <div key={v.run_id} className="rounded-md border border-slate-200 p-3 space-y-1">
                        <div className="flex justify-between text-xs font-semibold text-slate-800">
                          <span>{v.run_number} — {v.product_name}</span>
                          <span>{v.production_date}</span>
                        </div>
                        <VarianceAlert variancePct={v.yield_variance_pct} summary={v.summary} />
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="rounded-lg border border-slate-200 bg-white p-4">
                <h3 className="text-sm font-semibold text-slate-800 mb-3 flex items-center gap-2">
                  <AlertTriangle className="h-4 w-4 text-amber-600" />
                  Low-Stock Alerts ({data.low_stock_alerts.length})
                </h3>
                {data.low_stock_alerts.length === 0 ? (
                  <p className="text-xs text-slate-500">No items below reorder level.</p>
                ) : (
                  <div className="divide-y divide-slate-100">
                    {data.low_stock_alerts.map((a: any) => (
                      <div key={`${a.item_category}-${a.item_id}`} className="py-2 flex items-center justify-between text-xs">
                        <div>
                          <span className="font-semibold text-slate-800">{a.item_name}</span>
                          <span className="ml-2 text-slate-400">({a.item_category})</span>
                        </div>
                        <span className="font-medium text-amber-700">Available: {a.available}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="rounded-lg border border-slate-200 bg-white p-4">
                <h3 className="text-sm font-semibold text-slate-800 mb-3 flex items-center gap-2">
                  <Activity className="h-4 w-4 text-blue-600" />
                  Recent Transactions ({(data.recent_transactions || []).length})
                </h3>
                {(!data.recent_transactions || data.recent_transactions.length === 0) ? (
                  <p className="text-xs text-slate-500">No recent transactions logged yet.</p>
                ) : (
                  <div className="divide-y divide-slate-100">
                    {data.recent_transactions.map((tx: any) => (
                      <div key={tx.id} className="py-2 flex items-center justify-between gap-2 text-xs">
                        <div className="min-w-0">
                          <div className="font-medium text-slate-800 truncate">{tx.entity_type} #{tx.entity_id}</div>
                          <div className="text-[11px] text-slate-500">by {tx.username}</div>
                        </div>
                        <StatusBadge status={tx.action} />
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </>
        )}
      </div>
    </AppShell>
  );
};
