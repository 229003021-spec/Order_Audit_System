export function formatINR(val: string | number): string {
  const num = typeof val === 'string' ? parseFloat(val) : val;
  if (Number.isNaN(num)) return '₹0.00';
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(num);
}

export function formatNumber(val: string | number, decimals = 2): string {
  const num = typeof val === 'string' ? parseFloat(val) : val;
  if (Number.isNaN(num)) return '0';
  return num.toLocaleString('en-IN', {
    minimumFractionDigits: 0,
    maximumFractionDigits: decimals,
  });
}

export function todayISO(): string {
  return new Date().toISOString().slice(0, 10);
}
