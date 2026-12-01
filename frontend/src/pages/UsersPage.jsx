import React, { useEffect, useState } from 'react';
import { Users, Check, X, KeyRound, ShieldAlert } from 'lucide-react';
import { api } from '../api';

export default function UsersPage() {
  const [users, setUsers] = useState([]);
  const [tempReset, setTempReset] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  const load = () => {
    setLoading(true);
    api
      .getUsers()
      .then((res) => setUsers(res.users || []))
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(load, []);

  const handleAction = async (fn) => {
    setError('');
    try {
      await fn();
      load();
    } catch (e) {
      setError(e.message);
    }
  };

  const handleResetPassword = async (u) => {
    setError('');
    try {
      const res = await api.resetUserPassword(u.id);
      setTempReset({ username: res.username, password: res.temporary_password });
    } catch (e) {
      setError(e.message);
    }
  };

  if (loading) return <div className="p-8 text-slate-500">Loading users...</div>;

  return (
    <div className="space-y-5">
      <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm flex items-center gap-3">
        <Users className="w-5 h-5 text-indigo-600" />
        <div>
          <h2 className="text-lg font-bold text-slate-900">Admin User Management</h2>
          <p className="text-xs text-slate-500">
            Approve or reject self-registered officers, manage roles, deactivate accounts, or issue temporary password resets.
          </p>
        </div>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-xs flex items-center gap-2">
          <ShieldAlert className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {tempReset && (
        <div className="p-4 rounded-xl bg-amber-50 border border-amber-200 text-amber-950 text-xs flex items-center justify-between gap-4">
          <div>
            <strong>Temporary password generated for {tempReset.username}:</strong>{' '}
            <code className="px-2 py-0.5 bg-white border border-amber-300 rounded font-mono select-all">
              {tempReset.password}
            </code>{' '}
            <span className="text-amber-800">(Copy now — it is not stored in plain text.)</span>
          </div>
          <button
            onClick={() => setTempReset(null)}
            className="text-xs font-semibold text-amber-900 hover:underline cursor-pointer"
          >
            Dismiss
          </button>
        </div>
      )}

      <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="text-slate-500 border-b border-slate-200">
            <tr>
              <th className="py-2 pr-3">Username</th>
              <th className="py-2 pr-3">Full Name</th>
              <th className="py-2 pr-3">Status</th>
              <th className="py-2 pr-3">Role</th>
              <th className="py-2 pr-3">Approved By</th>
              <th className="py-2">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {users.map((u) => (
              <tr key={u.id}>
                <td className="py-3 pr-3 font-mono font-semibold text-slate-900">{u.username}</td>
                <td className="py-3 pr-3 text-slate-700">{u.full_name}</td>
                <td className="py-3 pr-3">
                  <span
                    className={`px-2 py-0.5 rounded-full text-[11px] font-bold uppercase ${
                      u.status === 'active'
                        ? 'bg-emerald-100 text-emerald-800'
                        : u.status === 'pending'
                        ? 'bg-amber-100 text-amber-800'
                        : 'bg-rose-100 text-rose-800'
                    }`}
                  >
                    {u.status}
                  </span>
                </td>
                <td className="py-3 pr-3">
                  <select
                    value={u.role}
                    onChange={(e) => handleAction(() => api.updateUserRole(u.id, e.target.value))}
                    className="px-2 py-1 border border-slate-300 rounded bg-white text-xs"
                  >
                    <option value="officer">officer</option>
                    <option value="admin">admin</option>
                  </select>
                </td>
                <td className="py-3 pr-3 text-slate-500">{u.approved_by || '—'}</td>
                <td className="py-3 flex flex-wrap items-center gap-1.5">
                  {u.status !== 'active' && (
                    <button
                      onClick={() => handleAction(() => api.approveUser(u.id))}
                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-emerald-600 hover:bg-emerald-700 text-white font-semibold cursor-pointer"
                    >
                      <Check className="w-3 h-3" /> Approve
                    </button>
                  )}
                  {u.status !== 'rejected' && (
                    <button
                      onClick={() => handleAction(() => api.rejectUser(u.id))}
                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-rose-600 hover:bg-rose-700 text-white font-semibold cursor-pointer"
                    >
                      <X className="w-3 h-3" /> {u.status === 'pending' ? 'Reject' : 'Deactivate'}
                    </button>
                  )}
                  <button
                    onClick={() => handleResetPassword(u)}
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-white font-semibold cursor-pointer"
                  >
                    <KeyRound className="w-3 h-3" /> Reset Password
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
