export type UserRole = 'SALESMAN' | 'ADMIN' | 'PRODUCTION' | 'AUDITOR' | 'OWNER';

export interface User {
  id: number;
  username: string;
  email: string;
  full_name: string;
  role_name: UserRole;
  is_active: boolean;
}

export interface RoleOption {
  id: number;
  name: UserRole;
  description: string | null;
}

export interface GstRate {
  id: number;
  name: string;
  rate_percent: string;
  cgst_percent: string;
  sgst_percent: string;
  igst_percent: string;
  hsn_code: string | null;
  description: string | null;
  is_active: boolean;
}

export interface Product {
  id: number;
  name: string;
  sku: string;
  category_id: number | null;
  gst_rate_id: number | null;
  pack_size_label: string;
  pack_weight_grams: string;
  packets_per_carton: number;
  selling_price: string;
  gst_rate: string;
  hsn_code: string;
  unit_id: number;
  unit_code: string;
  reorder_level: string;
  is_active: boolean;
}

export interface Customer {
  id: number;
  name: string;
  customer_type: 'RETAILER' | 'DISTRIBUTOR';
  gstin: string | null;
  billing_address: string;
  state: string;
  state_code: string;
  contact_name: string | null;
  phone: string | null;
  email: string | null;
  assigned_salesman_id: number | null;
  assigned_salesman_name: string | null;
  credit_terms_days: number;
}

export interface StockSummaryItem {
  item_category: 'RAW_MATERIAL' | 'PACKAGING_MATERIAL' | 'FINISHED_GOOD';
  item_id: number;
  item_name: string;
  sku: string;
  base_unit_code: string;
  quantity_on_hand_base: string;
  ledger_reconciled_qty_base: string;
  is_reconciled: boolean;
  display_unit_code: string;
  display_quantity: string;
  avg_unit_cost_base: string;
  display_avg_unit_cost: string;
  total_inventory_value: string;
  reorder_level_base: string;
  is_low_stock: boolean;
}

export interface OrderItem {
  id: number;
  product_id: number;
  product_name: string;
  quantity: string;
  unit_code: string;
  unit_price: string;
  line_total: string;
}

export interface OrderAvailability {
  product_id: number;
  product_name: string;
  requested_qty: string;
  available_qty: string;
  shortage_qty: string;
  is_sufficient: boolean;
}

export interface SalesOrder {
  id: number;
  order_number: string;
  idempotency_key: string | null;
  customer_id: number;
  customer_name: string;
  customer_state: string;
  customer_type: string;
  salesman_id: number;
  salesman_name: string;
  order_date: string;
  status: string;
  subtotal_amount: string;
  notes: string | null;
  rejection_reason: string | null;
  items: OrderItem[];
  stock_availability: OrderAvailability[];
  has_stock_shortage: boolean;
}

export interface InvoiceItem {
  id: number;
  product_id: number;
  product_name: string;
  hsn_code: string;
  quantity: string;
  dispatched_quantity: string;
  unit_code: string;
  unit_price: string;
  taxable_value: string;
  gst_rate: string;
  cgst_amount: string;
  sgst_amount: string;
  igst_amount: string;
  line_total: string;
}

export interface Invoice {
  id: number;
  invoice_number: string;
  financial_year: string;
  order_id: number;
  order_number: string;
  customer_id: number;
  customer_name: string;
  customer_gstin: string | null;
  invoice_date: string;
  due_date: string;
  supply_type: 'INTRA_STATE' | 'INTER_STATE';
  place_of_supply_state: string;
  place_of_supply_code: string;
  taxable_value: string;
  cgst_amount: string;
  sgst_amount: string;
  igst_amount: string;
  total_amount: string;
  paid_amount: string;
  outstanding_amount: string;
  status: string;
  fulfilment_status: string;
  items: InvoiceItem[];
}
