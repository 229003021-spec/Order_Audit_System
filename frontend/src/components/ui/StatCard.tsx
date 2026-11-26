import React from 'react';

interface StatCardProps {
  title: string;
  value: string | number;
  subtitle?: string;
  icon?: React.ReactNode;
  tone?: 'default' | 'success' | 'warning' | 'danger';
}

export const StatCard: React.FC<StatCardProps> = ({ title, value, subtitle, icon, tone = 'default' }) => {
  const accent = {
    default: 'border-slate-200',
    success: 'border-l-4 border-l-emerald-500 border-slate-200',
    warning: 'border-l-4 border-l-amber-500 border-slate-200',
    danger: 'border-l-4 border-l-red-500 border-slate-200',
  }[tone];

  return (
    <div className={`rounded-lg border bg-white p-4 shadow-sm ${accent}`}>
      <div className="flex items-center justify-between">
        <span className="text-xs font-medium uppercase tracking-wider text-slate-500">{title}</span>
        {icon && <span className="text-slate-400">{icon}</span>}
      </div>
      <div className="mt-2 text-2xl font-bold text-slate-900">{value}</div>
      {subtitle && <p className="mt-1 text-xs text-slate-500">{subtitle}</p>}
    </div>
  );
};
