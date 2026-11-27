import React, { useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Pencil, UserCheck, UserPlus, UserX } from 'lucide-react';
import { api, getApiErrorMessage } from '../api/client';
import { useAuth } from '../contexts/AuthContext';
import { AppShell } from '../components/layout/AppShell';
import { Column, DataTable } from '../components/ui/DataTable';
import { ErrorState } from '../components/ui/ErrorState';
import { LoadingState } from '../components/ui/LoadingState';
import { Modal } from '../components/ui/Modal';
import { SearchInput } from '../components/ui/SearchInput';
import { StatCard } from '../components/ui/StatCard';
import { StatusBadge } from '../components/ui/StatusBadge';
import { RoleOption, User, UserRole } from '../types';

const ROLE_OPTIONS_FALLBACK: UserRole[] = ['SALESMAN', 'ADMIN', 'PRODUCTION', 'AUDITOR', 'OWNER'];

export const UsersPage: React.FC = () => {
  const { user: currentUser } = useAuth();
  const qc = useQueryClient();

  const canManage = currentUser?.role_name === 'ADMIN' || currentUser?.role_name === 'OWNER';
  const isOwner = currentUser?.role_name === 'OWNER';

  const [search, setSearch] = useState('');
  const [roleFilter, setRoleFilter] = useState<string>('ALL');
  const [statusFilter, setStatusFilter] = useState<'ALL' | 'ACTIVE' | 'INACTIVE'>('ALL');
  const [errMsg, setErrMsg] = useState('');
  const [successMsg, setSuccessMsg] = useState('');

  // Create modal state
  const [openCreate, setOpenCreate] = useState(false);
  const [newUsername, setNewUsername] = useState('');
  const [newFullName, setNewFullName] = useState('');
  const [newEmail, setNewEmail] = useState('');
  const [newRole, setNewRole] = useState<UserRole>('SALESMAN');
  const [newPassword, setNewPassword] = useState('');
  const [newActive, setNewActive] = useState(true);

  // Edit modal state
  const [editingUser, setEditingUser] = useState<User | null>(null);
  const [editFullName, setEditFullName] = useState('');
  const [editEmail, setEditEmail] = useState('');
  const [editRole, setEditRole] = useState<UserRole>('SALESMAN');
  const [editPassword, setEditPassword] = useState('');
  const [editActive, setEditActive] = useState(true);

  const { data: users = [], isLoading, error } = useQuery<User[]>({
    queryKey: ['auth-users'],
    queryFn: async () => (await api.get('/auth/users')).data,
  });

  const { data: rolesData = [] } = useQuery<RoleOption[]>({
    queryKey: ['auth-roles'],
    queryFn: async () => (await api.get('/auth/roles')).data,
    enabled: canManage,
  });

  const assignableRoles = useMemo(() => {
    const names = rolesData.length > 0 ? rolesData.map((r) => r.name) : ROLE_OPTIONS_FALLBACK;
    return isOwner ? names : names.filter((r) => r !== 'OWNER');
  }, [rolesData, isOwner]);

  const filteredUsers = useMemo(() => {
    const q = search.trim().toLowerCase();
    return users.filter((u) => {
      if (roleFilter !== 'ALL' && u.role_name !== roleFilter) return false;
      if (statusFilter === 'ACTIVE' && !u.is_active) return false;
      if (statusFilter === 'INACTIVE' && u.is_active) return false;
      if (!q) return true;
      return (
        u.username.toLowerCase().includes(q) ||
        u.full_name.toLowerCase().includes(q) ||
        u.email.toLowerCase().includes(q) ||
        u.role_name.toLowerCase().includes(q)
      );
    });
  }, [users, search, roleFilter, statusFilter]);

  const activeCount = users.filter((u) => u.is_active).length;
  const inactiveCount = users.length - activeCount;

  const createMutation = useMutation({
    mutationFn: async () =>
      (
        await api.post<User>('/auth/users', {
          username: newUsername,
          full_name: newFullName,
          email: newEmail,
          role_name: newRole,
          password: newPassword,
          is_active: newActive,
        })
      ).data,
    onSuccess: (created) => {
      setOpenCreate(false);
      setNewUsername('');
      setNewFullName('');
      setNewEmail('');
      setNewPassword('');
      setNewRole('SALESMAN');
      setNewActive(true);
      setErrMsg('');
      setSuccessMsg(`Created user "${created.username}" (${created.role_name}).`);
      qc.invalidateQueries({ queryKey: ['auth-users'] });
    },
    onError: (err) => setErrMsg(getApiErrorMessage(err)),
  });

  const updateMutation = useMutation({
    mutationFn: async (payload: {
      id: number;
      body: {
        full_name?: string;
        email?: string;
        role_name?: UserRole;
        is_active?: boolean;
        password?: string;
      };
    }) => (await api.patch<User>(`/auth/users/${payload.id}`, payload.body)).data,
    onSuccess: (updated) => {
      setEditingUser(null);
      setEditPassword('');
      setErrMsg('');
      setSuccessMsg(`Updated user "${updated.username}".`);
      qc.invalidateQueries({ queryKey: ['auth-users'] });
    },
    onError: (err) => setErrMsg(getApiErrorMessage(err)),
  });

  const openEditModal = (u: User) => {
    setErrMsg('');
    setEditingUser(u);
    setEditFullName(u.full_name);
    setEditEmail(u.email);
    setEditRole(u.role_name);
    setEditActive(u.is_active);
    setEditPassword('');
  };

  const canModifyTarget = (target: User) => {
    if (!canManage) return false;
    if (target.role_name === 'OWNER' && !isOwner) return false;
    return true;
  };

  const columns: Column<User>[] = [
    { key: 'id', header: 'ID', render: (r) => <span className="font-mono text-xs">#{r.id}</span> },
    {
      key: 'username',
      header: 'Username',
      render: (r) => (
        <span className="font-semibold text-slate-900">
          {r.username}
          {currentUser?.id === r.id && (
            <span className="ml-2 rounded bg-blue-50 px-1.5 py-0.5 text-[10px] font-medium text-blue-700">You</span>
          )}
        </span>
      ),
    },
    { key: 'full_name', header: 'Full Name', render: (r) => r.full_name },
    { key: 'email', header: 'Email', render: (r) => <span className="text-slate-600">{r.email}</span> },
    { key: 'role', header: 'Role', render: (r) => <StatusBadge status={r.role_name} /> },
    {
      key: 'status',
      header: 'Status',
      render: (r) => <StatusBadge status={r.is_active ? 'ACTIVE' : 'INACTIVE'} />,
    },
  ];

  if (canManage) {
    columns.push({
      key: 'actions',
      header: 'Actions',
      align: 'right',
      render: (r) => {
        const editable = canModifyTarget(r);
        const isSelf = currentUser?.id === r.id;
        return (
          <div className="inline-flex items-center gap-2">
            <button
              type="button"
              disabled={!editable}
              onClick={() => openEditModal(r)}
              className="inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40"
              title={editable ? 'Edit user or reset password' : 'Only an Owner can edit an Owner account'}
            >
              <Pencil className="h-3 w-3" />
              Edit
            </button>
            <button
              type="button"
              disabled={!editable || isSelf}
              onClick={() =>
                updateMutation.mutate({
                  id: r.id,
                  body: { is_active: !r.is_active },
                })
              }
              className={`inline-flex items-center gap-1 rounded border px-2.5 py-1 text-xs font-medium disabled:cursor-not-allowed disabled:opacity-40 ${
                r.is_active
                  ? 'border-red-200 bg-red-50 text-red-700 hover:bg-red-100'
                  : 'border-emerald-200 bg-emerald-50 text-emerald-700 hover:bg-emerald-100'
              }`}
              title={isSelf ? 'You cannot deactivate your own account' : r.is_active ? 'Deactivate user' : 'Activate user'}
            >
              {r.is_active ? <UserX className="h-3 w-3" /> : <UserCheck className="h-3 w-3" />}
              {r.is_active ? 'Deactivate' : 'Activate'}
            </button>
          </div>
        );
      },
    });
  }

  return (
    <AppShell title="User Management & Access Control">
      <div className="space-y-5">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <StatCard title="Total Accounts" value={users.length} subtitle="All factory roles" />
          <StatCard title="Active Accounts" value={activeCount} subtitle="Authorized to sign in" tone="success" />
          <StatCard title="Inactive Accounts" value={inactiveCount} subtitle="Access revoked" tone={inactiveCount > 0 ? 'warning' : 'default'} />
        </div>

        {errMsg && <ErrorState message={errMsg} />}
        {error && <ErrorState message={getApiErrorMessage(error)} />}
        {successMsg && (
          <div className="rounded-md border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-800">
            {successMsg}
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-3">
            <SearchInput
              value={search}
              onChange={setSearch}
              placeholder="Search username, name, email..."
              className="w-64"
            />
            <select
              value={roleFilter}
              onChange={(e) => setRoleFilter(e.target.value)}
              className="rounded-md border border-slate-300 bg-white px-3 py-2 text-sm text-slate-700"
            >
              <option value="ALL">All Roles</option>
              {ROLE_OPTIONS_FALLBACK.map((role) => (
                <option key={role} value={role}>
                  {role}
                </option>
              ))}
            </select>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value as 'ALL' | 'ACTIVE' | 'INACTIVE')}
              className="rounded-md border border-slate-300 bg-white px-3 py-2 text-sm text-slate-700"
            >
              <option value="ALL">All Statuses</option>
              <option value="ACTIVE">Active Only</option>
              <option value="INACTIVE">Inactive Only</option>
            </select>
          </div>

          {canManage && (
            <button
              type="button"
              onClick={() => {
                setErrMsg('');
                setOpenCreate(true);
              }}
              className="inline-flex items-center gap-1.5 rounded-md bg-blue-600 px-3.5 py-2 text-sm font-semibold text-white hover:bg-blue-700"
            >
              <UserPlus className="h-4 w-4" />
              New User
            </button>
          )}
        </div>

        {isLoading ? (
          <LoadingState />
        ) : (
          <DataTable
            columns={columns}
            data={filteredUsers}
            rowKey={(r) => r.id}
            emptyTitle="No matching users"
            emptyDescription="Adjust the search or filters to view user accounts."
          />
        )}
      </div>

      {/* Create User Modal */}
      <Modal open={openCreate} onClose={() => setOpenCreate(false)} title="Create User Account" maxWidth="max-w-lg">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            createMutation.mutate();
          }}
          className="space-y-4"
        >
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold uppercase text-slate-600">Username</label>
              <input
                type="text"
                required
                minLength={3}
                value={newUsername}
                onChange={(e) => setNewUsername(e.target.value)}
                placeholder="e.g. salesman_c"
                className="w-full rounded border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold uppercase text-slate-600">Role</label>
              <select
                value={newRole}
                onChange={(e) => setNewRole(e.target.value as UserRole)}
                className="w-full rounded border border-slate-300 px-3 py-2 text-sm"
              >
                {assignableRoles.map((r) => (
                  <option key={r} value={r}>
                    {r}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold uppercase text-slate-600">Full Name</label>
            <input
              type="text"
              required
              minLength={2}
              value={newFullName}
              onChange={(e) => setNewFullName(e.target.value)}
              placeholder="e.g. Karthik Raman"
              className="w-full rounded border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold uppercase text-slate-600">Email</label>
            <input
              type="email"
              required
              value={newEmail}
              onChange={(e) => setNewEmail(e.target.value)}
              placeholder="karthik@factoryflow.in"
              className="w-full rounded border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold uppercase text-slate-600">Initial Password</label>
            <input
              type="password"
              required
              minLength={8}
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              placeholder="Minimum 8 characters"
              className="w-full rounded border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <label className="flex items-center gap-2 text-sm text-slate-700">
            <input type="checkbox" checked={newActive} onChange={(e) => setNewActive(e.target.checked)} />
            Account active immediately
          </label>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setOpenCreate(false)}
              className="rounded border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={createMutation.isPending}
              className="rounded bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-60"
            >
              {createMutation.isPending ? 'Creating...' : 'Create User'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Edit User Modal */}
      <Modal
        open={!!editingUser}
        onClose={() => setEditingUser(null)}
        title={`Edit User: ${editingUser?.username ?? ''}`}
        maxWidth="max-w-lg"
      >
        {editingUser && (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const body: {
                full_name?: string;
                email?: string;
                role_name?: UserRole;
                is_active?: boolean;
                password?: string;
              } = {
                full_name: editFullName,
                email: editEmail,
                is_active: editActive,
              };
              if (currentUser?.id !== editingUser.id) {
                body.role_name = editRole;
              }
              if (editPassword.trim()) {
                body.password = editPassword;
              }
              updateMutation.mutate({ id: editingUser.id, body });
            }}
            className="space-y-4"
          >
            <div>
              <label className="mb-1 block text-xs font-semibold uppercase text-slate-600">Full Name</label>
              <input
                type="text"
                required
                minLength={2}
                value={editFullName}
                onChange={(e) => setEditFullName(e.target.value)}
                className="w-full rounded border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold uppercase text-slate-600">Email</label>
              <input
                type="email"
                required
                value={editEmail}
                onChange={(e) => setEditEmail(e.target.value)}
                className="w-full rounded border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold uppercase text-slate-600">Role</label>
              <select
                value={editRole}
                disabled={currentUser?.id === editingUser.id}
                onChange={(e) => setEditRole(e.target.value as UserRole)}
                className="w-full rounded border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-100"
              >
                {(isOwner ? ROLE_OPTIONS_FALLBACK : assignableRoles).map((r) => (
                  <option key={r} value={r}>
                    {r}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold uppercase text-slate-600">
                Reset Password (leave blank to keep unchanged)
              </label>
              <input
                type="password"
                minLength={8}
                value={editPassword}
                onChange={(e) => setEditPassword(e.target.value)}
                placeholder="New password (min 8 chars)"
                className="w-full rounded border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <label className="flex items-center gap-2 text-sm text-slate-700">
              <input
                type="checkbox"
                checked={editActive}
                disabled={currentUser?.id === editingUser.id}
                onChange={(e) => setEditActive(e.target.checked)}
              />
              Account active
            </label>

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setEditingUser(null)}
                className="rounded border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={updateMutation.isPending}
                className="rounded bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-60"
              >
                {updateMutation.isPending ? 'Saving...' : 'Save Changes'}
              </button>
            </div>
          </form>
        )}
      </Modal>
    </AppShell>
  );
};
