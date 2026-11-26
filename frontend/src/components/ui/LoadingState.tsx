import React from 'react';
import { Loader2 } from 'lucide-react';

export const LoadingState: React.FC<{ message?: string }> = ({ message = 'Loading data...' }) => (
  <div className="flex flex-col items-center justify-center py-12 text-slate-500">
    <Loader2 className="h-7 w-7 animate-spin text-blue-600 mb-2" />
    <p className="text-sm font-medium">{message}</p>
  </div>
);
