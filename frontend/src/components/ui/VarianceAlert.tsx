import React from 'react';
import { AlertTriangle } from 'lucide-react';

interface VarianceAlertProps {
  variancePct: string | number;
  summary?: string | null;
  tolerance?: number;
}

export const VarianceAlert: React.FC<VarianceAlertProps> = ({
  variancePct,
  summary,
  tolerance = 3,
}) => {
  const num = Number(variancePct);
  const exceeds = Math.abs(num) > tolerance;

  if (!exceeds && !summary) {
    return <span className="text-xs font-medium text-emerald-700">{num > 0 ? `+${num}%` : `${num}%`} (Within ±{tolerance}%)</span>;
  }

  return (
    <div className="inline-flex items-start gap-1.5 rounded-md border border-red-200 bg-red-50 px-2.5 py-1 text-xs font-medium text-red-700">
      <AlertTriangle className="h-3.5 w-3.5 shrink-0 mt-0.5" />
      <span>{summary || `Variance ${num > 0 ? `+${num}%` : `${num}%`} exceeds ±${tolerance}%`}</span>
    </div>
  );
};
