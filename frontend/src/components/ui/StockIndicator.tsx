import React from 'react';
import { AlertTriangle, CheckCircle2 } from 'lucide-react';

interface StockIndicatorProps {
  available: string | number;
  reorderLevel?: string | number;
  unit?: string;
  shortage?: string | number;
}

export const StockIndicator: React.FC<StockIndicatorProps> = ({
  available,
  reorderLevel = 0,
  unit = '',
  shortage,
}) => {
  const availNum = Number(available);
  const reorderNum = Number(reorderLevel);
  const shortageNum = shortage !== undefined ? Number(shortage) : 0;

  if (shortageNum > 0) {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-red-50 border border-red-200 px-2.5 py-0.5 text-xs font-medium text-red-700">
        <AlertTriangle className="h-3.5 w-3.5" />
        Short {shortageNum} {unit} (Avail: {availNum})
      </span>
    );
  }

  if (availNum <= reorderNum) {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 border border-amber-200 px-2.5 py-0.5 text-xs font-medium text-amber-800">
        <AlertTriangle className="h-3.5 w-3.5" />
        Low: {availNum} {unit}
      </span>
    );
  }

  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 text-xs font-medium text-emerald-700">
      <CheckCircle2 className="h-3.5 w-3.5" />
      {availNum} {unit}
    </span>
  );
};
