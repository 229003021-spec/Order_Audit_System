import React from 'react';
import { AlertCircle } from 'lucide-react';

export const ErrorState: React.FC<{ message: string; onRetry?: () => void }> = ({ message, onRetry }) => (
  <div className="rounded-lg border border-red-200 bg-red-50 p-4 flex items-start gap-3 text-red-800">
    <AlertCircle className="h-5 w-5 text-red-600 shrink-0 mt-0.5" />
    <div className="flex-1 text-sm">
      <p className="font-semibold">Operation failed</p>
      <p className="mt-0.5 text-red-700">{message}</p>
      {onRetry && (
        <button
          onClick={onRetry}
          className="mt-2 inline-flex items-center rounded bg-red-600 px-2.5 py-1 text-xs font-medium text-white hover:bg-red-700"
        >
          Retry
        </button>
      )}
    </div>
  </div>
);
