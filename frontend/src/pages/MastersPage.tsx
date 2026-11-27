import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Plus } from 'lucide-react';
import { api, getApiErrorMessage } from '../api/client';
import { useAuth } from '../contexts/AuthContext';
import { AppShell } from '../components/layout/AppShell';
import { DataTable, Column } from '../components/ui/DataTable';
import { ErrorState } from '../components/ui/ErrorState';
import { Modal } from '../components/ui/Modal';
import { StatusBadge } from '../components/ui/StatusBadge';
import { formatINR } from '../utils/format';

export const MastersPage: React.FC = () => {
  const { user } = useAuth();
  const qc = useQueryClient();
  const canCreate = user?.role_name === 'ADMIN' || user?.role_name === 'OWNER';

  const [tab, setTab] = useState<'products' | 'customers' | 'suppliers' | 'raw' | 'pkg' | 'gst'>('products');
  const [openCreate, setOpenCreate] = useState(false);
  const [errMsg, setErrMsg] = useState('');

  // Form states
  const [name, setName] = useState('');
  const [sku, setSku] = useState('');
  const [price, setPrice] = useState('50');
  const [packLabel, setPackLabel] = useState('200 g');
  const [hsnCode, setHsnCode] = useState('21069099');
  const [selectedGstId, setSelectedGstId] = useState<string>('');
  const [gstPercent, setGstPercent] = useState('5.00');
  const [gstDesc, setGstDesc] = useState('');
  const [stateName, setStateName] = useState('Tamil Nadu');
  const [stateCode, setStateCode] = useState('33');
  const [custType, setCustType] = useState<'RETAILER' | 'DISTRIBUTOR'>('RETAILER');
  const [address, setAddress] = useState('');
  const [gstin, setGstin] = useState('');

  const { data: products = [] } = useQuery<any[]>({ queryKey: ['products'], queryFn: async () => (await api.get('/masters/products?include_inactive=true')).data });
  const { data: customers = [] } = useQuery<any[]>({ queryKey: ['customers'], queryFn: async () => (await api.get('/masters/customers')).data });
  const { data: suppliers = [] } = useQuery<any[]>({ queryKey: ['suppliers'], queryFn: async () => (await api.get('/masters/suppliers')).data });
  const { data: rawMaterials = [] } = useQuery<any[]>({ queryKey: ['raw-materials'], queryFn: async () => (await api.get('/masters/raw-materials')).data });
  const { data: pkgMaterials = [] } = useQuery<any[]>({ queryKey: ['pkg-materials'], queryFn: async () => (await api.get('/masters/packaging-materials')).data });
  const { data: units = [] } = useQuery<any[]>({ queryKey: ['units'], queryFn: async () => (await api.get('/masters/units')).data });
  const { data: gstRates = [] } = useQuery<any[]>({ queryKey: ['gst-rates'], queryFn: async () => (await api.get('/masters/gst-rates?include_inactive=true')).data });

  const createMutation = useMutation({
    mutationFn: async () => {
      if (tab === 'gst') {
        return (await api.post('/masters/gst-rates', {
          name,
          rate_percent: gstPercent,
          hsn_code: hsnCode || null,
          description: gstDesc || null,
          is_active: true,
        })).data;
      }
      if (tab === 'products') {
        const pktUnit = units.find((u: any) => u.code === 'packet')?.id || 6;
        const chosenSlab = gstRates.find((g: any) => String(g.id) === selectedGstId);
        return (await api.post('/masters/products', {
          name,
          sku,
          pack_size_label: packLabel,
          selling_price: price,
          gst_rate_id: chosenSlab ? chosenSlab.id : null,
          gst_rate: chosenSlab ? chosenSlab.rate_percent : '5.00',
          hsn_code: hsnCode || '21069099',
          unit_id: pktUnit,
        })).data;
      }
      if (tab === 'customers') {
        return (await api.post('/masters/customers', {
          name,
          customer_type: custType,
          gstin: gstin || null,
          billing_address: address || stateName,
          state: stateName,
          state_code: stateCode,
        })).data;
      }
      if (tab === 'suppliers') {
        return (await api.post('/masters/suppliers', {
          name,
          gstin: gstin || null,
          address: address || stateName,
          state: stateName,
          state_code: stateCode,
        })).data;
      }
      if (tab === 'raw') {
        const gUnit = units.find((u: any) => u.code === 'g')?.id || 1;
        return (await api.post('/masters/raw-materials', {
          name,
          sku,
          base_unit_id: gUnit,
          display_unit_code: 'kg',
        })).data;
      }
      const pcUnit = units.find((u: any) => u.code === 'piece')?.id || 5;
      return (await api.post('/masters/packaging-materials', {
        name,
        sku,
        base_unit_id: pcUnit,
        default_purchase_rate: price,
      })).data;
    },
    onSuccess: () => {
      setOpenCreate(false);
      setName('');
      setSku('');
      setGstDesc('');
      setErrMsg('');
      qc.invalidateQueries({ queryKey: ['products'] });
      qc.invalidateQueries({ queryKey: ['customers'] });
      qc.invalidateQueries({ queryKey: ['suppliers'] });
      qc.invalidateQueries({ queryKey: ['raw-materials'] });
      qc.invalidateQueries({ queryKey: ['pkg-materials'] });
      qc.invalidateQueries({ queryKey: ['gst-rates'] });
    },
    onError: (err) => setErrMsg(getApiErrorMessage(err)),
  });

  const toggleProductActive = useMutation({
    mutationFn: async (row: any) =>
      (await api.patch(`/masters/products/${row.id}`, { is_active: !row.is_active })).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: ['products'] }),
    onError: (err) => setErrMsg(getApiErrorMessage(err)),
  });

  const toggleGstActive = useMutation({
    mutationFn: async (row: any) =>
      (await api.patch(`/masters/gst-rates/${row.id}`, { is_active: !row.is_active })).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: ['gst-rates'] }),
    onError: (err) => setErrMsg(getApiErrorMessage(err)),
  });

  const prodCols: Column<any>[] = [
    { key: 'sku', header: 'SKU', render: (r) => r.sku },
    { key: 'name', header: 'Product', render: (r) => <span className="font-semibold">{r.name}</span> },
    { key: 'pack', header: 'Pack', render: (r) => `${r.pack_size_label} (${r.packets_per_carton}/carton)` },
    { key: 'hsn', header: 'HSN', render: (r) => r.hsn_code },
    { key: 'price', header: 'Selling Price', align: 'right', render: (r) => formatINR(r.selling_price) },
    { key: 'gst', header: 'GST %', align: 'right', render: (r) => `${r.gst_rate}%` },
    { key: 'status', header: 'Status', render: (r) => <StatusBadge status={r.is_active ? 'ACTIVE' : 'INACTIVE'} /> },
    ...(canCreate
      ? [
          {
            key: 'action',
            header: 'Action',
            align: 'right' as const,
            render: (r: any) => (
              <button
                type="button"
                onClick={() => toggleProductActive.mutate(r)}
                className="rounded border border-slate-300 px-2 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                {r.is_active ? 'Deactivate' : 'Activate'}
              </button>
            ),
          },
        ]
      : []),
  ];

  const gstCols: Column<any>[] = [
    { key: 'name', header: 'GST Slab', render: (r) => <span className="font-semibold">{r.name}</span> },
    { key: 'hsn', header: 'HSN Code', render: (r) => r.hsn_code || '-' },
    { key: 'rate', header: 'Total GST %', align: 'right', render: (r) => `${r.rate_percent}%` },
    { key: 'split', header: 'CGST / SGST / IGST', render: (r) => `${r.cgst_percent}% / ${r.sgst_percent}% / ${r.igst_percent}%` },
    { key: 'status', header: 'Status', render: (r) => <StatusBadge status={r.is_active ? 'ACTIVE' : 'INACTIVE'} /> },
    ...(canCreate
      ? [
          {
            key: 'action',
            header: 'Action',
            align: 'right' as const,
            render: (r: any) => (
              <button
                type="button"
                onClick={() => toggleGstActive.mutate(r)}
                className="rounded border border-slate-300 px-2 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                {r.is_active ? 'Deactivate' : 'Activate'}
              </button>
            ),
          },
        ]
      : []),
  ];

  const custCols: Column<any>[] = [
    { key: 'name', header: 'Customer', render: (r) => <span className="font-semibold">{r.name}</span> },
    { key: 'type', header: 'Type', render: (r) => r.customer_type },
    { key: 'gstin', header: 'GSTIN', render: (r) => r.gstin || 'Unregistered' },
    { key: 'state', header: 'State', render: (r) => `${r.state} (${r.state_code})` },
    { key: 'salesman', header: 'Assigned Salesman', render: (r) => r.assigned_salesman_name || '-' },
  ];

  const supCols: Column<any>[] = [
    { key: 'name', header: 'Supplier', render: (r) => <span className="font-semibold">{r.name}</span> },
    { key: 'gstin', header: 'GSTIN', render: (r) => r.gstin || '-' },
    { key: 'state', header: 'State', render: (r) => `${r.state} (${r.state_code})` },
    { key: 'phone', header: 'Phone', render: (r) => r.phone || '-' },
  ];

  const rmCols: Column<any>[] = [
    { key: 'sku', header: 'SKU', render: (r) => r.sku },
    { key: 'name', header: 'Raw Material', render: (r) => <span className="font-semibold">{r.name}</span> },
    { key: 'unit', header: 'Base / Display Unit', render: (r) => `${r.base_unit_code} / ${r.display_unit_code}` },
    { key: 'val', header: 'Valuation', render: (r) => r.valuation_method },
  ];

  const pkgCols: Column<any>[] = [
    { key: 'sku', header: 'SKU', render: (r) => r.sku },
    { key: 'name', header: 'Packaging Material', render: (r) => <span className="font-semibold">{r.name}</span> },
    { key: 'unit', header: 'Unit', render: (r) => r.base_unit_code },
    { key: 'rate', header: 'Default Rate', align: 'right', render: (r) => formatINR(r.default_purchase_rate) },
  ];

  return (
    <AppShell title="Master Data Directory">
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap gap-2">
            {[
              ['products', 'Products'],
              ['customers', 'Customers'],
              ['suppliers', 'Suppliers'],
              ['raw', 'Raw Materials'],
              ['pkg', 'Packaging Materials'],
              ['gst', 'GST Rates'],
            ].map(([key, label]) => (
              <button
                key={key}
                onClick={() => setTab(key as any)}
                className={`rounded-md px-3 py-1.5 text-xs font-semibold ${
                  tab === key ? 'bg-navy-900 text-white' : 'bg-white border border-slate-200 text-slate-700'
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          {canCreate && (
            <button
              onClick={() => setOpenCreate(true)}
              className="inline-flex items-center gap-1 rounded-md bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-700"
            >
              <Plus className="h-3.5 w-3.5" /> Add {tab.toUpperCase()}
            </button>
          )}
        </div>

        {errMsg && <ErrorState message={errMsg} />}
        {tab === 'products' && <DataTable columns={prodCols} data={products} rowKey={(r) => r.id} />}
        {tab === 'customers' && <DataTable columns={custCols} data={customers} rowKey={(r) => r.id} />}
        {tab === 'suppliers' && <DataTable columns={supCols} data={suppliers} rowKey={(r) => r.id} />}
        {tab === 'raw' && <DataTable columns={rmCols} data={rawMaterials} rowKey={(r) => r.id} />}
        {tab === 'pkg' && <DataTable columns={pkgCols} data={pkgMaterials} rowKey={(r) => r.id} />}
        {tab === 'gst' && <DataTable columns={gstCols} data={gstRates} rowKey={(r) => r.id} />}
      </div>

      <Modal open={openCreate} onClose={() => setOpenCreate(false)} title={`Create ${tab}`} maxWidth="max-w-md">
        <div className="space-y-3">
          <input type="text" value={name} onChange={(e) => setName(e.target.value)} placeholder="Name" className="w-full rounded border border-slate-300 px-3 py-2 text-sm" />
          {(tab === 'products' || tab === 'raw' || tab === 'pkg') && (
            <input type="text" value={sku} onChange={(e) => setSku(e.target.value)} placeholder="SKU" className="w-full rounded border border-slate-300 px-3 py-2 text-sm" />
          )}
          {tab === 'products' && (
            <>
              <div className="grid grid-cols-2 gap-2">
                <input type="text" value={packLabel} onChange={(e) => setPackLabel(e.target.value)} placeholder="Pack size (e.g. 500 g)" className="rounded border border-slate-300 px-3 py-2 text-sm" />
                <input type="number" step="0.01" value={price} onChange={(e) => setPrice(e.target.value)} placeholder="Selling Price" className="rounded border border-slate-300 px-3 py-2 text-sm" />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <select value={selectedGstId} onChange={(e) => setSelectedGstId(e.target.value)} className="rounded border border-slate-300 px-3 py-2 text-sm">
                  <option value="">Default 5% GST</option>
                  {gstRates.filter((g: any) => g.is_active).map((g: any) => (
                    <option key={g.id} value={g.id}>{g.name} ({g.rate_percent}%)</option>
                  ))}
                </select>
                <input type="text" value={hsnCode} onChange={(e) => setHsnCode(e.target.value)} placeholder="HSN Code" className="rounded border border-slate-300 px-3 py-2 text-sm" />
              </div>
            </>
          )}
          {tab === 'gst' && (
            <>
              <div className="grid grid-cols-2 gap-2">
                <input type="number" step="0.01" min="0" max="28" value={gstPercent} onChange={(e) => setGstPercent(e.target.value)} placeholder="GST Rate %" className="rounded border border-slate-300 px-3 py-2 text-sm" />
                <input type="text" value={hsnCode} onChange={(e) => setHsnCode(e.target.value)} placeholder="HSN Code (optional)" className="rounded border border-slate-300 px-3 py-2 text-sm" />
              </div>
              <input type="text" value={gstDesc} onChange={(e) => setGstDesc(e.target.value)} placeholder="Description (optional)" className="w-full rounded border border-slate-300 px-3 py-2 text-sm" />
            </>
          )}
          {tab === 'pkg' && (
            <input type="number" step="0.01" value={price} onChange={(e) => setPrice(e.target.value)} placeholder="Purchase Rate" className="w-full rounded border border-slate-300 px-3 py-2 text-sm" />
          )}
          {(tab === 'customers' || tab === 'suppliers') && (
            <>
              {tab === 'customers' && (
                <select value={custType} onChange={(e) => setCustType(e.target.value as any)} className="w-full rounded border border-slate-300 px-3 py-2 text-sm">
                  <option value="RETAILER">RETAILER</option>
                  <option value="DISTRIBUTOR">DISTRIBUTOR</option>
                </select>
              )}
              <input type="text" value={gstin} onChange={(e) => setGstin(e.target.value)} placeholder="GSTIN (optional)" className="w-full rounded border border-slate-300 px-3 py-2 text-sm" />
              <input type="text" value={address} onChange={(e) => setAddress(e.target.value)} placeholder="Billing Address" className="w-full rounded border border-slate-300 px-3 py-2 text-sm" />
              <div className="grid grid-cols-2 gap-2">
                <input type="text" value={stateName} onChange={(e) => setStateName(e.target.value)} placeholder="State" className="rounded border border-slate-300 px-3 py-2 text-sm" />
                <input type="text" value={stateCode} onChange={(e) => setStateCode(e.target.value)} placeholder="State Code (e.g. 33)" className="rounded border border-slate-300 px-3 py-2 text-sm" />
              </div>
            </>
          )}
          <div className="flex justify-end gap-2">
            <button onClick={() => setOpenCreate(false)} className="rounded border border-slate-300 px-3 py-1.5 text-sm">Cancel</button>
            <button disabled={!name} onClick={() => createMutation.mutate()} className="rounded bg-blue-600 px-3 py-1.5 text-sm font-medium text-white disabled:opacity-50">Create</button>
          </div>
        </div>
      </Modal>
    </AppShell>
  );
};
