import React, { useEffect, useState } from 'react';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import { BarChart3, Info } from 'lucide-react';
import { api } from '../api';

export default function EvaluationPage() {
  const [data, setData] = useState(null);

  useEffect(() => {
    api.getEvaluation().then(setData);
  }, []);

  if (!data) return <div className="p-8 text-slate-500">Loading evaluation metrics...</div>;

  return (
    <div className="space-y-6">
      <div className="bg-amber-50 border border-amber-200 p-4 rounded-xl flex items-start gap-3">
        <Info className="w-5 h-5 text-amber-700 shrink-0 mt-0.5" />
        <div className="text-xs text-amber-900 space-y-1">
          <div className="font-bold">Honest Evaluation Note (Synthetic Dataset)</div>
          <p>{data.synthetic_note || 'Evaluated on synthetic multilingual grievance data with class imbalance.'}</p>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
          <div className="text-xs text-slate-500">Classification Macro F1</div>
          <div className="mt-2 text-3xl font-bold text-blue-700">{data.macro_f1 ?? 'N/A'}</div>
          <div className="text-xs text-slate-500 mt-1">Unweighted mean across all 7 classes</div>
        </div>

        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
          <div className="text-xs text-slate-500">Weighted F1</div>
          <div className="mt-2 text-3xl font-bold text-slate-900">{data.weighted_f1 ?? 'N/A'}</div>
          <div className="text-xs text-slate-500 mt-1">Model: {data.model_name}</div>
        </div>

        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
          <div className="text-xs text-slate-500">Repeat Complaint Rate</div>
          <div className="mt-2 text-3xl font-bold text-rose-600">{data.repeat_complaint_rate}%</div>
          <div className="text-xs text-slate-500 mt-1">North-star metric to reduce</div>
        </div>

        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
          <div className="text-xs text-slate-500">Officer Acceptance Rate</div>
          <div className="mt-2 text-3xl font-bold text-emerald-600">
            {data.officer_acceptance_rate !== null ? `${data.officer_acceptance_rate}%` : 'Pending'}
          </div>
          <div className="text-xs text-slate-500 mt-1">
            {data.decided_recommendations} of {data.total_recommendations} reviewed ({data.feedback_note || 'Based on synthetic demo decisions.'})
          </div>
        </div>
      </div>

      {/* Per-Class F1 & Support */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
          <div className="flex items-center gap-2 mb-4">
            <BarChart3 className="w-5 h-5 text-blue-600" />
            <h3 className="text-base font-bold text-slate-800">Per-Class F1 Score (Imbalanced Data)</h3>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.per_class || []} layout="vertical" margin={{ left: 30 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis type="number" domain={[0, 1]} tick={{ fontSize: 11 }} />
                <YAxis dataKey="category" type="category" width={130} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="f1" name="F1 Score" fill="#2563eb" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
          <h3 className="text-base font-bold text-slate-800 mb-3">Per-Class Precision, Recall & Support</h3>
          <table className="w-full text-left text-xs">
            <thead className="text-slate-500 border-b border-slate-200">
              <tr>
                <th className="py-2 pr-3">Category</th>
                <th className="py-2 pr-3">Support (Test)</th>
                <th className="py-2 pr-3">Precision</th>
                <th className="py-2 pr-3">Recall</th>
                <th className="py-2">F1</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(data.per_class || []).map((row) => (
                <tr key={row.category}>
                  <td className="py-2 pr-3 font-medium text-slate-800">{row.category}</td>
                  <td className="py-2 pr-3 text-slate-600">{row.support}</td>
                  <td className="py-2 pr-3">{row.precision}</td>
                  <td className="py-2 pr-3">{row.recall}</td>
                  <td className="py-2 font-bold text-blue-700">{row.f1}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Feature 6: Acceptance Rate per Recommendation Type & Rejection Reasons */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm overflow-x-auto space-y-2">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-bold text-slate-800">Acceptance Rate by Recommendation Type</h3>
            <span className="text-[11px] text-slate-500">{data.feedback_note}</span>
          </div>
          {(data.per_type_acceptance || []).length === 0 ? (
            <p className="text-xs text-slate-500">No officer decisions recorded yet. Accept or reject items on Recommendations.</p>
          ) : (
            <table className="w-full text-left text-xs">
              <thead className="text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="py-2 pr-3">Type</th>
                  <th className="py-2 pr-3">Accepted</th>
                  <th className="py-2 pr-3">Rejected</th>
                  <th className="py-2">Acceptance Rate</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.per_type_acceptance.map((t) => (
                  <tr key={t.rec_type}>
                    <td className="py-2 pr-3 font-medium text-slate-800">
                      {t.rec_type}{' '}
                      {t.often_rejected && (
                        <span className="ml-1 px-1.5 py-0.5 rounded bg-amber-100 text-amber-800 text-[10px] font-bold">
                          Down-ranked
                        </span>
                      )}
                    </td>
                    <td className="py-2 pr-3 text-emerald-700 font-semibold">{t.accepted}</td>
                    <td className="py-2 pr-3 text-rose-600 font-semibold">{t.rejected}</td>
                    <td className="py-2 font-bold">{t.acceptance_rate}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm space-y-2">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-bold text-slate-800">Rejection Reasons</h3>
            <span className="text-[11px] text-slate-500">{data.feedback_note}</span>
          </div>
          {(data.rejection_reasons || []).length === 0 ? (
            <p className="text-xs text-slate-500">No rejections with reasons recorded yet.</p>
          ) : (
            <div className="h-52">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.rejection_reasons}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="reason" tick={{ fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="count" name="Rejections" fill="#e11d48" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
