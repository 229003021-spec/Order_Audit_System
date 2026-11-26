import React from 'react';
import { Download } from 'lucide-react';
import { Invoice } from '../../types';
import { formatINR } from '../../utils/format';
import { StatusBadge } from './StatusBadge';
import { api } from '../../api/client';

export const InvoicePreview: React.FC<{ invoice: Invoice }> = ({ invoice }) => {
  const handleDownloadPdf = async () => {
    const res = await api.get(`/invoices/${invoice.id}/pdf`, { responseType: 'blob' });
    const url = window.URL.createObjectURL(new Blob([res.data], { type: 'application/pdf' }));
    const link = document.createElement('a');
    link.href = url;
    link.download = `${invoice.invoice_number.replace(/\//g, '-')}.pdf`;
    link.click();
    window.URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-4 text-sm">
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-200 pb-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Tax Invoice</p>
          <h4 className="text-lg font-bold text-slate-900">{invoice.invoice_number}</h4>
          <p className="text-xs text-slate-500">
            FY {invoice.financial_year} • Date: {invoice.invoice_date} • Due: {invoice.due_date}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <StatusBadge status={invoice.status} />
          <StatusBadge status={invoice.fulfilment_status} />
          <button
            onClick={handleDownloadPdf}
            className="inline-flex items-center gap-1.5 rounded-md bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
          >
            <Download className="h-3.5 w-3.5" />
            PDF
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 rounded-md bg-slate-50 p-3 text-xs">
        <div>
          <p className="font-semibold text-slate-700">Customer</p>
          <p className="text-slate-900 font-medium">{invoice.customer_name}</p>
          <p className="text-slate-500">GSTIN: {invoice.customer_gstin || 'Unregistered'}</p>
        </div>
        <div>
          <p className="font-semibold text-slate-700">Place of Supply</p>
          <p className="text-slate-900">{invoice.place_of_supply_state} ({invoice.place_of_supply_code})</p>
          <p className="text-slate-500">Supply Type: {invoice.supply_type.replace('_', '-')}</p>
        </div>
      </div>

      <div className="overflow-x-auto border border-slate-200 rounded-md">
        <table className="min-w-full divide-y divide-slate-200 text-xs">
          <thead className="bg-slate-100">
            <tr>
              <th className="px-3 py-2 text-left font-semibold text-slate-600">Product</th>
              <th className="px-3 py-2 text-left font-semibold text-slate-600">HSN</th>
              <th className="px-3 py-2 text-right font-semibold text-slate-600">Qty</th>
              <th className="px-3 py-2 text-right font-semibold text-slate-600">Rate</th>
              <th className="px-3 py-2 text-right font-semibold text-slate-600">Taxable</th>
              <th className="px-3 py-2 text-right font-semibold text-slate-600">CGST</th>
              <th className="px-3 py-2 text-right font-semibold text-slate-600">SGST</th>
              <th className="px-3 py-2 text-right font-semibold text-slate-600">IGST</th>
              <th className="px-3 py-2 text-right font-semibold text-slate-600">Total</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {invoice.items.map((it) => (
              <tr key={it.id}>
                <td className="px-3 py-2 font-medium text-slate-900">{it.product_name}</td>
                <td className="px-3 py-2 text-slate-500">{it.hsn_code}</td>
                <td className="px-3 py-2 text-right">{it.quantity} {it.unit_code}</td>
                <td className="px-3 py-2 text-right">{formatINR(it.unit_price)}</td>
                <td className="px-3 py-2 text-right">{formatINR(it.taxable_value)}</td>
                <td className="px-3 py-2 text-right">{formatINR(it.cgst_amount)}</td>
                <td className="px-3 py-2 text-right">{formatINR(it.sgst_amount)}</td>
                <td className="px-3 py-2 text-right">{formatINR(it.igst_amount)}</td>
                <td className="px-3 py-2 text-right font-semibold">{formatINR(it.line_total)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="flex justify-end">
        <div className="w-64 space-y-1.5 text-xs">
          <div className="flex justify-between text-slate-600"><span>Taxable Value</span><span>{formatINR(invoice.taxable_value)}</span></div>
          <div className="flex justify-between text-slate-600"><span>CGST</span><span>{formatINR(invoice.cgst_amount)}</span></div>
          <div className="flex justify-between text-slate-600"><span>SGST</span><span>{formatINR(invoice.sgst_amount)}</span></div>
          <div className="flex justify-between text-slate-600"><span>IGST</span><span>{formatINR(invoice.igst_amount)}</span></div>
          <div className="flex justify-between border-t border-slate-200 pt-1.5 text-sm font-bold text-slate-900">
            <span>Grand Total</span><span>{formatINR(invoice.total_amount)}</span>
          </div>
          <div className="flex justify-between text-emerald-700"><span>Paid</span><span>{formatINR(invoice.paid_amount)}</span></div>
          <div className="flex justify-between font-semibold text-red-700"><span>Outstanding</span><span>{formatINR(invoice.outstanding_amount)}</span></div>
        </div>
      </div>
    </div>
  );
};
