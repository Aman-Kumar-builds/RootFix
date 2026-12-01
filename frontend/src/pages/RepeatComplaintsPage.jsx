import React, { useEffect, useState } from 'react';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import { AlertCircle, Repeat, Award } from 'lucide-react';
import { api } from '../api';

export default function RepeatComplaintsPage() {
  const [data, setData] = useState(null);

  useEffect(() => {
    api.getRepeats().then(setData);
  }, []);

  if (!data) return <div className="p-8 text-slate-500">Loading repeat complaint analysis...</div>;

  return (
    <div className="space-y-6">
      {/* Top Metrics */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
          <div className="flex items-center justify-between text-slate-500 text-sm">
            <span>Overall Repeat Rate</span>
            <Repeat className="w-5 h-5 text-rose-600" />
          </div>
          <div className="mt-2 text-3xl font-bold text-rose-600">{data.overall_repeat_rate}%</div>
          <div className="text-xs text-slate-500 mt-1">{data.total_repeats} complaints returned after closure</div>
        </div>

        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
          <div className="flex items-center justify-between text-slate-500 text-sm">
            <span>Avg Resolution Quality Score</span>
            <Award className="w-5 h-5 text-blue-600" />
          </div>
          <div className="mt-2 text-3xl font-bold text-slate-900">{data.avg_resolution_quality}/100</div>
          <div className="text-xs text-slate-500 mt-1">Scored on specificity & root-cause action</div>
        </div>

        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
          <div className="flex items-center justify-between text-slate-500 text-sm">
            <span>Vague Closures Flagged</span>
            <AlertCircle className="w-5 h-5 text-amber-600" />
          </div>
          <div className="mt-2 text-3xl font-bold text-amber-600">{data.vague_closure_count}</div>
          <div className="text-xs text-slate-500 mt-1">Notes like "resolved", "done", "ok" (&lt;45/100)</div>
        </div>
      </div>

      {/* Repeat Rate by Service & Location */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
          <h3 className="text-base font-bold text-slate-800 mb-3">Repeat Rate by Service (%)</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.by_service} layout="vertical" margin={{ left: 30 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis type="number" unit="%" tick={{ fontSize: 11 }} />
                <YAxis dataKey="category" type="category" width={125} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="repeat_rate" name="Repeat Rate %" fill="#e11d48" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
          <h3 className="text-base font-bold text-slate-800 mb-3">Top Repeating Locations</h3>
          <div className="overflow-y-auto max-h-64">
            <table className="w-full text-left text-xs">
              <thead className="text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="py-2">Block (District)</th>
                  <th className="py-2">Total</th>
                  <th className="py-2">Repeats</th>
                  <th className="py-2">Repeat Rate</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.by_location.slice(0, 10).map((loc, idx) => (
                  <tr key={idx}>
                    <td className="py-2 font-medium text-slate-800">{loc.block} ({loc.district})</td>
                    <td className="py-2 text-slate-600">{loc.total}</td>
                    <td className="py-2 text-rose-600 font-semibold">{loc.repeat_count}</td>
                    <td className="py-2">
                      <span className="px-2 py-0.5 rounded-full bg-rose-50 text-rose-700 font-bold">
                        {loc.repeat_rate}%
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {/* Vague Closures Table */}
      <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm space-y-3">
        <h3 className="text-base font-bold text-slate-800">
          Highlighted Vague Closures (Resolution Quality Score &lt; 45)
        </h3>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="text-slate-500 border-b border-slate-200">
              <tr>
                <th className="py-2 pr-3">ID</th>
                <th className="py-2 pr-3">Location</th>
                <th className="py-2 pr-3">Category</th>
                <th className="py-2 pr-3">Closure Note</th>
                <th className="py-2 pr-3">Quality Score</th>
                <th className="py-2">Reopened?</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.vague_samples.slice(0, 15).map((item) => (
                <tr key={item.id}>
                  <td className="py-2 pr-3 font-mono">{item.id}</td>
                  <td className="py-2 pr-3">{item.block}, {item.district}</td>
                  <td className="py-2 pr-3">{item.category}</td>
                  <td className="py-2 pr-3 italic text-rose-700">"{item.resolution_note || 'empty'}"</td>
                  <td className="py-2 pr-3">
                    <span className="px-2 py-0.5 rounded bg-rose-100 text-rose-800 font-bold">
                      {item.resolution_quality_score}/100
                    </span>
                  </td>
                  <td className="py-2 font-semibold">{item.reopened}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
