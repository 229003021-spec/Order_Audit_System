import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { api, getApiErrorMessage } from '../api/client';
import { AppShell } from '../components/layout/AppShell';
import { DataTable, Column } from '../components/ui/DataTable';
import { ErrorState } from '../components/ui/ErrorState';
import { LoadingState } from '../components/ui/LoadingState';
import { StatusBadge } from '../components/ui/StatusBadge';

export const AuditLogsPage: React.FC = () => {
  const { data: logs = [], isLoading, error } = useQuery<any[]>({
    queryKey: ['audit-logs'],
    queryFn: async () => (await api.get('/audit-logs')).data,
  });

  const columns: Column<any>[] = [
    { key: 'time', header: 'Timestamp', render: (r) => new Date(r.created_at).toLocaleString() },
    { key: 'user', header: 'Actor', render: (r) => <span className="font-medium">{r.username}</span> },
    { key: 'act', header: 'Action', render: (r) => <StatusBadge status={r.action} /> },
    { key: 'ent', header: 'Entity', render: (r) => `${r.entity_type} #${r.entity_id}` },
    {
      key: 'vals',
      header: 'Details',
      render: (r) => (
        <span className="text-xs text-slate-600 max-w-md truncate block">
          {r.new_values ? JSON.stringify(r.new_values) : '-'}
        </span>
      ),
    },
  ];

  return (
    <AppShell title="Immutable Audit Trail">
      {isLoading && <LoadingState />}
      {error && <ErrorState message={getApiErrorMessage(error)} />}
      {!isLoading && !error && <DataTable columns={columns} data={logs} rowKey={(r) => r.id} />}
    </AppShell>
  );
};
