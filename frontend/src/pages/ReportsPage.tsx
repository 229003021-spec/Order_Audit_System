import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Download } from 'lucide-react';
import { api, getApiErrorMessage } from '../api/client';
import { useAuth } from '../contexts/AuthContext';
import { AppShell } from '../components/layout/AppShell';
import { DateRangePicker } from '../components/ui/DateRangePicker';
import { ErrorState } from '../components/ui/ErrorState';
import { LoadingState } from '../components/ui/LoadingState';
import { todayISO } from '../utils/format';

const REPORTS_META = [
  { key: 'sales_register', label: '1. Sales Register', prodAllowed: false },
  { key: 'customer_wise_sales', label: '2. Customer-wise Sales', prodAllowed: false },
  { key: 'product_wise_sales', label: '3. Product-wise Sales', prodAllowed: false },
  { key: 'gst_outward_summary', label: '4. GST Outward Supply Summary', prodAllowed: false },
  { key: 'purchase_register', label: '5. Purchase Register', prodAllowed: false },
  { key: 'raw_material_stock', label: '6. Raw-Material Stock Summary', prodAllowed: true },
  { key: 'packaging_stock', label: '7. Packaging Stock Summary', prodAllowed: true },
  { key: 'finished_goods_stock', label: '8. Finished-Goods Stock Summary', prodAllowed: true },
  { key: 'stock_ledger', label: '9. Stock Ledger', prodAllowed: true },
  { key: 'production_report', label: '10. Production Report', prodAllowed: true },
  { key: 'planned_vs_actual_consumption', label: '11. Planned vs Actual Consumption', prodAllowed: true },
  { key: 'yield_and_wastage', label: '12. Yield & Wastage Report', prodAllowed: true },
  { key: 'production_costing', label: '13. Production Costing Report', prodAllowed: true },
  { key: 'payments_collections', label: '14. Payments & Collections', prodAllowed: false },
  { key: 'outstanding_receivables', label: '15. Outstanding Receivables', prodAllowed: false },
  { key: 'customer_ageing', label: '16. Customer Ageing', prodAllowed: false },
];

export const ReportsPage: React.FC = () => {
  const { user } = useAuth();
  const isProd = user?.role_name === 'PRODUCTION';
  const availableReports = REPORTS_META.filter((r) => !isProd || r.prodAllowed);

  const defaultEnd = todayISO() > '2026-11-30' ? todayISO() : '2026-11-30';
  const [selectedKey, setSelectedKey] = useState(availableReports[0].key);
  const [startDate, setStartDate] = useState('2026-11-01');
  const [endDate, setEndDate] = useState(defaultEnd);
  const [customerId, setCustomerId] = useState('');
  const [productId, setProductId] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [exportErr, setExportErr] = useState('');

  const { data: customers = [] } = useQuery<any[]>({
    queryKey: ['customers'],
    queryFn: async () => (await api.get('/masters/customers')).data,
  });
  const { data: products = [] } = useQuery<any[]>({
    queryKey: ['products'],
    queryFn: async () => (await api.get('/masters/products')).data,
  });

  const filterParams = {
    start_date: startDate || undefined,
    end_date: endDate || undefined,
    customer_id: customerId ? Number(customerId) : undefined,
    product_id: productId ? Number(productId) : undefined,
    status: statusFilter || undefined,
  };

  const { data, isLoading, error } = useQuery({
    queryKey: ['report', selectedKey, filterParams],
    queryFn: async () => (await api.get(`/reports/${selectedKey}`, { params: filterParams })).data,
  });

  const handleExport = async (format: 'csv' | 'xlsx' | 'pdf') => {
    try {
      setExportErr('');
      const res = await api.get(`/reports/${selectedKey}/export`, {
        params: { format, ...filterParams },
        responseType: 'blob',
      });
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const a = document.createElement('a');
      a.href = url;
      a.download = `${selectedKey}.${format}`;
      a.click();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      setExportErr(getApiErrorMessage(err));
    }
  };

  return (
    <AppShell title="Accountant Reports & Exports">
      <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
        <div className="rounded-lg border border-slate-200 bg-white p-3 space-y-1 h-fit">
          <p className="px-2 py-1 text-xs font-semibold uppercase text-slate-500">All 16 ERP Reports</p>
          {availableReports.map((r) => (
            <button
              key={r.key}
              onClick={() => setSelectedKey(r.key)}
              className={`w-full text-left rounded-md px-3 py-2 text-xs font-medium transition ${
                selectedKey === r.key ? 'bg-blue-600 text-white' : 'text-slate-700 hover:bg-slate-100'
              }`}
            >
              {r.label}
            </button>
          ))}
        </div>

        <div className="lg:col-span-3 space-y-4">
          <div className="space-y-3 rounded-lg border border-slate-200 bg-white p-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <DateRangePicker
                startDate={startDate}
                endDate={endDate}
                onStartChange={setStartDate}
                onEndChange={setEndDate}
              />
              <div className="flex items-center gap-2">
                {(['csv', 'xlsx', 'pdf'] as const).map((fmt) => (
                  <button
                    key={fmt}
                    onClick={() => handleExport(fmt)}
                    className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 uppercase"
                  >
                    <Download className="h-3.5 w-3.5" />
                    {fmt}
                  </button>
                ))}
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 pt-2 border-t border-slate-100">
              <select value={customerId} onChange={(e) => setCustomerId(e.target.value)} className="rounded border border-slate-300 px-2.5 py-1.5 text-xs">
                <option value="">All Customers</option>
                {customers.map((c: any) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </select>
              <select value={productId} onChange={(e) => setProductId(e.target.value)} className="rounded border border-slate-300 px-2.5 py-1.5 text-xs">
                <option value="">All Products</option>
                {products.map((p: any) => <option key={p.id} value={p.id}>{p.name}</option>)}
              </select>
              <input
                type="text"
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                placeholder="Status / Movement filter (e.g. POSTED)"
                className="rounded border border-slate-300 px-2.5 py-1.5 text-xs"
              />
            </div>
          </div>

          {exportErr && <ErrorState message={exportErr} />}
          {isLoading && <LoadingState />}
          {error && <ErrorState message={getApiErrorMessage(error)} />}

          {data && (
            <div className="rounded-lg border border-slate-200 bg-white overflow-hidden shadow-sm">
              <div className="border-b border-slate-200 px-4 py-3 flex flex-wrap justify-between items-center gap-2">
                <div>
                  <h2 className="text-sm font-bold text-slate-900">{data.title}</h2>
                  {data.metadata && (
                    <p className="text-[11px] text-slate-500">
                      {data.metadata.company_name} (GSTIN: {data.metadata.company_gstin}) • Period: {data.metadata.period_start} to {data.metadata.period_end} • Generated: {new Date(data.metadata.generated_at).toLocaleString()}
                    </p>
                  )}
                </div>
                <span className="text-xs text-slate-500">{data.rows.length} rows</span>
              </div>
              {data.metadata?.disclaimer && (
                <div className="bg-slate-50 border-b border-slate-200 px-4 py-1.5 text-[11px] text-slate-600">
                  {data.metadata.disclaimer}
                </div>
              )}
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-slate-200 text-xs">
                  <thead className="bg-slate-50">
                    <tr>
                      {data.columns.map((col: string) => (
                        <th key={col} className="px-3 py-2.5 text-left font-semibold uppercase tracking-wider text-slate-600 whitespace-nowrap">
                          {col.replace(/_/g, ' ')}
                        </th>
                      ))}
                      <th className="px-3 py-2.5 text-left font-semibold uppercase tracking-wider text-slate-600">Source</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {data.rows.map((row: any, idx: number) => (
                      <tr key={idx} className="hover:bg-slate-50">
                        {data.columns.map((col: string) => (
                          <td key={col} className="px-3 py-2 whitespace-nowrap text-slate-700">
                            {String(row[col] ?? '')}
                          </td>
                        ))}
                        <td className="px-3 py-2 whitespace-nowrap text-slate-400">
                          {row.source_type} #{row.source_id}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      </div>
    </AppShell>
  );
};
