import React from 'react';
import { Inbox } from 'lucide-react';

export const EmptyState: React.FC<{ title?: string; description?: string; action?: React.ReactNode }> = ({
  title = 'No records found',
  description = 'Try adjusting your filters or create a new entry.',
  action,
}) => (
  <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-slate-300 bg-white py-12 px-4 text-center">
    <Inbox className="h-9 w-9 text-slate-400 mb-2" />
    <h3 className="text-sm font-semibold text-slate-800">{title}</h3>
    <p className="mt-1 text-xs text-slate-500 max-w-sm">{description}</p>
    {action && <div className="mt-4">{action}</div>}
  </div>
);
