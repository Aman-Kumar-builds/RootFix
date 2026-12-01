import React, { useEffect, useState } from 'react';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import { Wrench, PlusCircle } from 'lucide-react';
import { api } from '../api';

export default function InterventionsPage() {
  const [interventions, setInterventions] = useState([]);
  const [clusters, setClusters] = useState([]);
  const [form, setForm] = useState({
    cluster_id: '',
    action_taken: '',
    action_date: '2026-11-15',
    officer_name: '',
    notes: '',
  });
  const [saving, setSaving] = useState(false);

  const load = async () => {
    const [intRes, clRes] = await Promise.all([api.getInterventions(), api.getClusters()]);
    setInterventions(intRes.interventions || []);
    const cls = clRes.clusters || [];
    setClusters(cls);
    if (cls.length && !form.cluster_id) {
      setForm((f) => ({ ...f, cluster_id: String(cls[0].id) }));
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!form.cluster_id || !form.action_taken || !form.officer_name) return;
    setSaving(true);
    try {
      await api.createIntervention({
        ...form,
        cluster_id: Number(form.cluster_id),
      });
      setForm((f) => ({ ...f, action_taken: '', officer_name: '', notes: '' }));
      await load();
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Log New Intervention Form */}
      <form
        onSubmit={handleSubmit}
        className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm space-y-4"
      >
        <div className="flex items-center gap-2">
          <PlusCircle className="w-5 h-5 text-blue-600" />
          <h2 className="text-base font-bold text-slate-900">Log Field Intervention for a Cluster</h2>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3">
          <select
            value={form.cluster_id}
            onChange={(e) => setForm({ ...form, cluster_id: e.target.value })}
            className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
            required
          >
            {clusters.map((c) => (
              <option key={c.id} value={c.id}>
                #{c.id}: {c.block} ({c.category})
              </option>
            ))}
          </select>

          <input
            type="text"
            placeholder="Action taken (e.g., Replaced 100kVA transformer)"
            value={form.action_taken}
            onChange={(e) => setForm({ ...form, action_taken: e.target.value })}
            className="px-3 py-2 text-sm border border-slate-300 rounded-lg"
            required
          />

          <input
            type="date"
            value={form.action_date}
            onChange={(e) => setForm({ ...form, action_date: e.target.value })}
            className="px-3 py-2 text-sm border border-slate-300 rounded-lg"
            required
          />

          <input
            type="text"
            placeholder="Officer Name & Rank"
            value={form.officer_name}
            onChange={(e) => setForm({ ...form, officer_name: e.target.value })}
            className="px-3 py-2 text-sm border border-slate-300 rounded-lg"
            required
          />
        </div>

        <div className="flex flex-col sm:flex-row gap-3">
          <input
            type="text"
            placeholder="Verification notes (optional)"
            value={form.notes}
            onChange={(e) => setForm({ ...form, notes: e.target.value })}
            className="flex-1 px-3 py-2 text-sm border border-slate-300 rounded-lg"
          />
          <button
            type="submit"
            disabled={saving}
            className="px-5 py-2 bg-blue-600 hover:bg-blue-700 text-white text-sm font-semibold rounded-lg cursor-pointer"
          >
            {saving ? 'Saving...' : 'Log Intervention'}
          </button>
        </div>
      </form>

      {/* Logged Interventions with Before/After Charts */}
      <div className="space-y-4">
        {interventions.map((item) => (
          <div key={item.id} className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 items-center">
              <div className="lg:col-span-2 space-y-2">
                <div className="flex flex-wrap items-center gap-2 text-xs">
                  <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-emerald-100 text-emerald-800 font-semibold">
                    <Wrench className="w-3 h-3" /> {item.block}, {item.district}
                  </span>
                  <span className="text-slate-500">{item.department}</span>
                  <span className="text-slate-500">• Action Date: {item.action_date}</span>
                </div>
                <h3 className="text-base font-bold text-slate-900">{item.action_taken}</h3>
                <div className="text-xs text-slate-600">
                  Logged by: <strong>{item.officer_name}</strong>
                  {item.notes ? ` — ${item.notes}` : ''}
                </div>
                <div className="flex gap-4 pt-2">
                  <div className="px-3 py-1.5 rounded-lg bg-rose-50 border border-rose-100 text-xs">
                    Before Action Month: <strong className="text-rose-700">{item.before_count}</strong> complaints
                  </div>
                  <div className="px-3 py-1.5 rounded-lg bg-emerald-50 border border-emerald-100 text-xs">
                    From Action Month Onward: <strong className="text-emerald-700">{item.after_count}</strong> complaints
                  </div>
                </div>
              </div>

              <div className="h-44 bg-slate-50 rounded-lg p-3 border border-slate-100">
                <div className="text-xs font-semibold text-slate-600 mb-1">
                  Before / After Monthly Complaints ({item.block})
                </div>
                <ResponsiveContainer width="100%" height="85%">
                  <BarChart data={item.monthly_series}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="month" tick={{ fontSize: 10 }} />
                    <YAxis tick={{ fontSize: 10 }} />
                    <Tooltip />
                    <Bar dataKey="count" name="Complaints" fill="#2563eb" radius={[3, 3, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
