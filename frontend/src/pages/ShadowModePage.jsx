import React, { useEffect, useState } from 'react';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend } from 'recharts';
import { History } from 'lucide-react';
import { api } from '../api';

export default function ShadowModePage() {
  const [data, setData] = useState(null);

  useEffect(() => {
    api.getShadowMode().then(setData);
  }, []);

  if (!data) return <div className="p-8 text-slate-500">Running shadow-mode historical replay...</div>;

  const { replay, summary } = data;

  return (
    <div className="space-y-6">
      <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <History className="w-5 h-5 text-indigo-600" />
            <h2 className="text-lg font-bold text-slate-900">Shadow-Mode Simulator (6-Month Replay)</h2>
          </div>
          <p className="text-xs text-slate-500 mt-1">{summary.methodology}</p>
        </div>

        <div className="flex gap-3 shrink-0">
          <div className="px-4 py-2 rounded-lg bg-rose-50 border border-rose-100 text-center">
            <div className="text-xs text-rose-600">Actual Repeats</div>
            <div className="text-xl font-bold text-rose-700">{summary.total_actual_repeats}</div>
          </div>
          <div className="px-4 py-2 rounded-lg bg-emerald-50 border border-emerald-100 text-center">
            <div className="text-xs text-emerald-600">Preventable with RootFix</div>
            <div className="text-xl font-bold text-emerald-700">
              {summary.total_prevented} ({summary.reduction_pct}%)
            </div>
          </div>
        </div>
      </div>

      <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
        <h3 className="text-base font-bold text-slate-800 mb-4">
          Month-by-Month Replay: Actual Repeats vs Simulated Repeats with RootFix
        </h3>
        <div className="h-72">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={replay}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="month" tick={{ fontSize: 12 }} />
              <YAxis tick={{ fontSize: 12 }} />
              <Tooltip />
              <Legend />
              <Line
                type="monotone"
                dataKey="actual_repeats"
                name="Actual Repeat Complaints"
                stroke="#e11d48"
                strokeWidth={2.5}
              />
              <Line
                type="monotone"
                dataKey="simulated_repeats_with_rootfix"
                name="Simulated Repeats (With RootFix)"
                stroke="#10b981"
                strokeWidth={2.5}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="text-slate-500 border-b border-slate-200">
            <tr>
              <th className="py-2 pr-3">Month</th>
              <th className="py-2 pr-3">Total Complaints</th>
              <th className="py-2 pr-3">Actual Repeats</th>
              <th className="py-2 pr-3">With RootFix</th>
              <th className="py-2 pr-3">Prevented This Month</th>
              <th className="py-2">Cumulative Prevented</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {replay.map((r) => (
              <tr key={r.month}>
                <td className="py-2 pr-3 font-semibold">{r.month}</td>
                <td className="py-2 pr-3">{r.total_complaints}</td>
                <td className="py-2 pr-3 text-rose-600 font-semibold">{r.actual_repeats}</td>
                <td className="py-2 pr-3 text-emerald-700 font-semibold">{r.simulated_repeats_with_rootfix}</td>
                <td className="py-2 pr-3 font-bold text-indigo-700">+{r.prevented_this_month}</td>
                <td className="py-2 font-bold text-slate-900">{r.cumulative_prevented}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
