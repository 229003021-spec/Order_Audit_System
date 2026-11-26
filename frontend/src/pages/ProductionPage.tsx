import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Plus, RotateCcw } from 'lucide-react';
import { api, getApiErrorMessage } from '../api/client';
import { useAuth } from '../contexts/AuthContext';
import { AppShell } from '../components/layout/AppShell';
import { ConfirmationDialog } from '../components/ui/ConfirmationDialog';
import { ErrorState } from '../components/ui/ErrorState';
import { LoadingState } from '../components/ui/LoadingState';
import { Modal } from '../components/ui/Modal';
import { StatusBadge } from '../components/ui/StatusBadge';
import { VarianceAlert } from '../components/ui/VarianceAlert';
import { Product } from '../types';
import { formatINR, todayISO } from '../utils/format';

export const ProductionPage: React.FC = () => {
  const { user } = useAuth();
  const qc = useQueryClient();
  const canEdit = user?.role_name === 'PRODUCTION' || user?.role_name === 'ADMIN';

  const [openRunModal, setOpenRunModal] = useState(false);
  const [expenseRunId, setExpenseRunId] = useState<number | null>(null);
  const [reverseRunTarget, setReverseRunTarget] = useState<any | null>(null);
  const [expType, setExpType] = useState<'LABOUR' | 'GAS_POWER' | 'OTHER_OVERHEAD'>('LABOUR');
  const [expDesc, setExpDesc] = useState('');
  const [expAmt, setExpAmt] = useState('');
  const [errMsg, setErrMsg] = useState('');

  const [productId, setProductId] = useState('');
  const [multiplier, setMultiplier] = useState('1');
  const [goodOutput, setGoodOutput] = useState('200');
  const [scrapQty, setScrapQty] = useState('0');
  const [consumptions, setConsumptions] = useState<any[]>([]);

  const { data: runs = [], isLoading } = useQuery<any[]>({
    queryKey: ['production-runs'],
    queryFn: async () => (await api.get('/production/runs')).data,
  });

  const { data: costing = [] } = useQuery<any[]>({
    queryKey: ['production-costing'],
    queryFn: async () => (await api.get('/production/costing')).data,
  });

  const { data: products = [] } = useQuery<Product[]>({
    queryKey: ['products'],
    queryFn: async () => (await api.get('/masters/products')).data,
  });

  const { data: boms = [] } = useQuery<any[]>({
    queryKey: ['boms'],
    queryFn: async () => (await api.get('/boms')).data,
  });

  const onSelectProduct = (pidStr: string) => {
    setProductId(pidStr);
    const activeBom = boms.find((b) => b.product_id === Number(pidStr) && b.is_active);
    if (activeBom) {
      setGoodOutput(String(Number(activeBom.expected_output_qty) * Number(multiplier || 1)));
      setConsumptions(
        activeBom.items.map((it: any) => ({
          item_category: it.item_category,
          item_id: it.item_id,
          item_name: it.item_name,
          unit_code: it.unit_code,
          actual_qty: String(Number(it.standard_quantity) * Number(multiplier || 1)),
          damaged_qty: '0',
        }))
      );
    } else {
      setConsumptions([]);
    }
  };

  const createRunMutation = useMutation({
    mutationFn: async () =>
      (
        await api.post('/production/runs', {
          product_id: Number(productId),
          batch_multiplier: multiplier,
          production_date: todayISO(),
          actual_good_output_qty: goodOutput,
          scrap_wastage_qty: scrapQty,
          idempotency_key: `prd-${Date.now()}`,
          material_consumptions: consumptions.map((c) => ({
            item_category: c.item_category,
            item_id: c.item_id,
            actual_qty: c.actual_qty,
            damaged_qty: c.damaged_qty || '0',
            unit_code: c.unit_code,
          })),
          post_immediately: true,
        })
      ).data,
    onSuccess: () => {
      setOpenRunModal(false);
      setErrMsg('');
      qc.invalidateQueries({ queryKey: ['production-runs'] });
      qc.invalidateQueries({ queryKey: ['production-costing'] });
      qc.invalidateQueries({ queryKey: ['inventory-summary'] });
    },
    onError: (err) => setErrMsg(getApiErrorMessage(err)),
  });

  const addExpenseMutation = useMutation({
    mutationFn: async () =>
      (
        await api.post(`/production/runs/${expenseRunId}/expenses`, {
          expense_type: expType,
          description: expDesc || expType,
          amount: expAmt,
          expense_date: todayISO(),
        })
      ).data,
    onSuccess: () => {
      setExpenseRunId(null);
      setExpAmt('');
      setExpDesc('');
      setErrMsg('');
      qc.invalidateQueries({ queryKey: ['production-runs'] });
      qc.invalidateQueries({ queryKey: ['production-costing'] });
    },
    onError: (err) => setErrMsg(getApiErrorMessage(err)),
  });

  const reverseMutation = useMutation({
    mutationFn: async (runId: number) =>
      (await api.post(`/production/runs/${runId}/reverse`, { reason: 'Supervisor reversal correction' })).data,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['production-runs'] });
      qc.invalidateQueries({ queryKey: ['inventory-summary'] });
    },
    onError: (err) => setErrMsg(getApiErrorMessage(err)),
  });

  return (
    <AppShell title="Production Runs & Costing">
      <div className="space-y-6">
        <div className="flex justify-between items-center">
          <p className="text-xs text-slate-500">Atomic BOM-based production posting with material & yield variance checks (±3% tolerance)</p>
          {canEdit && (
            <button
              onClick={() => setOpenRunModal(true)}
              className="inline-flex items-center gap-1.5 rounded-md bg-blue-600 px-3 py-2 text-xs font-semibold text-white hover:bg-blue-700"
            >
              <Plus className="h-4 w-4" />
              New Production Run
            </button>
          )}
        </div>

        {errMsg && <ErrorState message={errMsg} />}
        {isLoading && <LoadingState />}

        {/* Run Cards */}
        <div className="space-y-4">
          {runs.map((r) => {
            const costRow = costing.find((c) => c.production_run_id === r.id);
            return (
              <div key={r.id} className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 pb-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="text-base font-bold text-slate-900">{r.run_number}</span>
                      <StatusBadge status={r.status} />
                    </div>
                    <p className="text-xs text-slate-500">
                      {r.product_name} • BOM {r.bom_version} • Date: {r.production_date} • Batch × {r.batch_multiplier}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    {canEdit && r.status === 'POSTED' && (
                      <>
                        <button
                          onClick={() => setExpenseRunId(r.id)}
                          className="rounded border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                        >
                          + Add Expense
                        </button>
                        <button
                          onClick={() => setReverseRunTarget(r)}
                          className="inline-flex items-center gap-1 rounded border border-red-200 px-2.5 py-1 text-xs font-medium text-red-700 hover:bg-red-50"
                        >
                          <RotateCcw className="h-3 w-3" />
                          Reverse
                        </button>
                      </>
                    )}
                  </div>
                </div>

                {r.has_variance_alert && (
                  <VarianceAlert variancePct={r.yield_variance_pct} summary={r.variance_alert_summary} />
                )}

                <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 gap-3 text-xs">
                  <div className="rounded bg-slate-50 p-2.5">
                    <div className="text-slate-500">Planned / Good Output</div>
                    <div className="font-bold text-slate-900 mt-0.5">{r.planned_output_qty} / {r.actual_good_output_qty} pkt</div>
                  </div>
                  <div className="rounded bg-slate-50 p-2.5">
                    <div className="text-slate-500">Yield Variance</div>
                    <div className="font-bold text-slate-900 mt-0.5">{r.yield_variance_pct}%</div>
                  </div>
                  <div className="rounded bg-slate-50 p-2.5">
                    <div className="text-slate-500">RM + Pkg Cost</div>
                    <div className="font-bold text-slate-900 mt-0.5">{formatINR(Number(r.raw_material_cost) + Number(r.packaging_cost))}</div>
                  </div>
                  <div className="rounded bg-slate-50 p-2.5">
                    <div className="text-slate-500">Labour + Overheads</div>
                    <div className="font-bold text-slate-900 mt-0.5">{formatINR(Number(r.labour_cost) + Number(r.overhead_cost))}</div>
                  </div>
                  <div className="rounded bg-slate-50 p-2.5">
                    <div className="text-slate-500">Total Production Cost</div>
                    <div className="font-bold text-slate-900 mt-0.5">{formatINR(r.total_production_cost)}</div>
                  </div>
                  <div className="rounded bg-blue-50 p-2.5">
                    <div className="text-blue-700">Cost / Margin per Packet</div>
                    <div className="font-bold text-blue-900 mt-0.5">
                      {formatINR(costRow ? costRow.cost_per_packet : r.cost_per_good_unit)}
                      {costRow && ` (+${formatINR(costRow.approx_gross_margin_per_packet)})`}
                    </div>
                  </div>
                </div>

                <div className="overflow-x-auto border border-slate-200 rounded-md">
                  <table className="min-w-full divide-y divide-slate-200 text-xs">
                    <thead className="bg-slate-50">
                      <tr>
                        <th className="px-3 py-2 text-left font-semibold text-slate-600">Material</th>
                        <th className="px-3 py-2 text-right font-semibold text-slate-600">Planned</th>
                        <th className="px-3 py-2 text-right font-semibold text-slate-600">Actual</th>
                        <th className="px-3 py-2 text-right font-semibold text-slate-600">Damaged</th>
                        <th className="px-3 py-2 text-right font-semibold text-slate-600">Variance</th>
                        <th className="px-3 py-2 text-right font-semibold text-slate-600">Cost</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {r.material_issues.map((iss: any) => (
                        <tr key={iss.id}>
                          <td className="px-3 py-2 font-medium text-slate-900">{iss.item_name}</td>
                          <td className="px-3 py-2 text-right">{iss.planned_qty} {iss.unit_code}</td>
                          <td className="px-3 py-2 text-right">{iss.actual_qty} {iss.unit_code}</td>
                          <td className="px-3 py-2 text-right text-red-600">{iss.damaged_qty} {iss.unit_code}</td>
                          <td className={`px-3 py-2 text-right font-semibold ${iss.exceeds_tolerance ? 'text-red-600' : 'text-emerald-700'}`}>
                            {iss.variance_pct}%
                          </td>
                          <td className="px-3 py-2 text-right font-medium">{formatINR(iss.total_cost)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Create Run Modal */}
      <Modal open={openRunModal} onClose={() => setOpenRunModal(false)} title="Record Production Run" maxWidth="max-w-2xl">
        <div className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div>
              <label className="block text-xs font-semibold uppercase text-slate-600 mb-1">Product</label>
              <select value={productId} onChange={(e) => onSelectProduct(e.target.value)} className="w-full rounded border border-slate-300 px-3 py-2 text-sm">
                <option value="">Select product...</option>
                {products.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold uppercase text-slate-600 mb-1">Good Output (pkt)</label>
              <input type="number" value={goodOutput} onChange={(e) => setGoodOutput(e.target.value)} className="w-full rounded border border-slate-300 px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-xs font-semibold uppercase text-slate-600 mb-1">Scrap / Wastage</label>
              <input type="number" value={scrapQty} onChange={(e) => setScrapQty(e.target.value)} className="w-full rounded border border-slate-300 px-3 py-2 text-sm" />
            </div>
          </div>

          {consumptions.length > 0 && (
            <div className="space-y-2">
              <div className="text-xs font-semibold uppercase text-slate-600">Actual Material Consumption</div>
              {consumptions.map((c, idx) => (
                <div key={`${c.item_category}-${c.item_id}`} className="grid grid-cols-3 gap-2 items-center text-xs">
                  <span className="font-medium text-slate-800">{c.item_name} ({c.unit_code})</span>
                  <input
                    type="number"
                    step="0.01"
                    value={c.actual_qty}
                    onChange={(e) => {
                      const next = [...consumptions];
                      next[idx].actual_qty = e.target.value;
                      setConsumptions(next);
                    }}
                    placeholder="Actual"
                    className="rounded border border-slate-300 px-2 py-1.5"
                  />
                  <input
                    type="number"
                    step="0.01"
                    value={c.damaged_qty}
                    onChange={(e) => {
                      const next = [...consumptions];
                      next[idx].damaged_qty = e.target.value;
                      setConsumptions(next);
                    }}
                    placeholder="Damaged"
                    className="rounded border border-slate-300 px-2 py-1.5"
                  />
                </div>
              ))}
            </div>
          )}

          <div className="flex justify-end gap-2">
            <button onClick={() => setOpenRunModal(false)} className="rounded border border-slate-300 px-3 py-1.5 text-sm">Cancel</button>
            <button
              disabled={!productId || createRunMutation.isPending}
              onClick={() => createRunMutation.mutate()}
              className="rounded bg-blue-600 px-4 py-1.5 text-sm font-medium text-white disabled:opacity-50"
            >
              Post Production Run
            </button>
          </div>
        </div>
      </Modal>

      {/* Add Expense Modal */}
      <Modal open={expenseRunId !== null} onClose={() => setExpenseRunId(null)} title="Allocate Production Expense" maxWidth="max-w-md">
        <div className="space-y-3">
          <select value={expType} onChange={(e) => setExpType(e.target.value as any)} className="w-full rounded border border-slate-300 px-3 py-2 text-sm">
            <option value="LABOUR">Labour</option>
            <option value="GAS_POWER">Gas / Power</option>
            <option value="OTHER_OVERHEAD">Other Overhead</option>
          </select>
          <input type="text" value={expDesc} onChange={(e) => setExpDesc(e.target.value)} placeholder="Description" className="w-full rounded border border-slate-300 px-3 py-2 text-sm" />
          <input type="number" step="0.01" value={expAmt} onChange={(e) => setExpAmt(e.target.value)} placeholder="Amount (INR)" className="w-full rounded border border-slate-300 px-3 py-2 text-sm" />
          <div className="flex justify-end gap-2">
            <button onClick={() => setExpenseRunId(null)} className="rounded border border-slate-300 px-3 py-1.5 text-sm">Cancel</button>
            <button onClick={() => addExpenseMutation.mutate()} className="rounded bg-blue-600 px-3 py-1.5 text-sm font-medium text-white">Save Expense</button>
          </div>
        </div>
      </Modal>

      <ConfirmationDialog
        open={!!reverseRunTarget}
        onClose={() => setReverseRunTarget(null)}
        onConfirm={() => {
          if (reverseRunTarget) reverseMutation.mutate(reverseRunTarget.id);
          setReverseRunTarget(null);
        }}
        title="Reverse Production Run"
        message={`Reverse ${reverseRunTarget?.run_number}? This creates compensating stock movements restoring raw/packaging materials and deducting finished goods.`}
        confirmLabel="Reverse Run"
        danger
        loading={reverseMutation.isPending}
      />
    </AppShell>
  );
};
