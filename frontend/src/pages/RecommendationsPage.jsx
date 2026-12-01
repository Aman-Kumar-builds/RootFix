import React, { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Check, X, Sparkles, MapPin, AlertTriangle } from 'lucide-react';
import { api } from '../api';
import PdfDownloadButton from '../components/PdfDownloadButton';

const REJECTION_REASONS = [
  { value: '', label: 'Reason for rejection (optional)...' },
  { value: 'not_relevant', label: 'Not relevant to cluster' },
  { value: 'already_done', label: 'Already done in field' },
  { value: 'not_enough_resources', label: 'Not enough resources / budget' },
  { value: 'other', label: 'Other' },
];

export default function RecommendationsPage() {
  const { t } = useTranslation();
  const [recs, setRecs] = useState([]);
  const [rankingRule, setRankingRule] = useState('');
  const [notes, setNotes] = useState({});
  const [reasons, setReasons] = useState({});
  const [loading, setLoading] = useState(true);

  const load = () => {
    setLoading(true);
    api
      .getRecommendations()
      .then((res) => {
        setRecs(res.recommendations || []);
        setRankingRule(res.ranking_rule || '');
      })
      .finally(() => setLoading(false));
  };

  useEffect(load, []);

  const handleDecision = async (recId, decision) => {
    await api.submitFeedback(
      recId,
      decision,
      notes[recId] || '',
      decision === 'rejected' ? reasons[recId] || '' : ''
    );
    load();
  };

  if (loading) return <div className="p-8 text-slate-500">Loading preventive recommendations...</div>;

  return (
    <div className="space-y-5">
      <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-bold text-slate-900">Officer Action Recommender</h2>
          <p className="text-xs text-slate-500">
            Preventive recommendations per root-cause cluster with plain Hindi explanations. {rankingRule}
          </p>
        </div>
        <PdfDownloadButton />
      </div>

      <div className="grid grid-cols-1 gap-4">
        {recs.map((r) => (
          <div key={r.id} className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <span
                  className={`px-2.5 py-0.5 text-xs font-bold rounded-full ${
                    r.priority === 'High'
                      ? 'bg-rose-100 text-rose-700'
                      : r.priority === 'Medium'
                      ? 'bg-amber-100 text-amber-700'
                      : 'bg-slate-100 text-slate-700'
                  }`}
                >
                  {r.priority} Priority
                </span>
                <span className="text-xs font-medium text-slate-600">{r.department}</span>
                <span className="inline-flex items-center gap-1 text-xs text-slate-500">
                  <MapPin className="w-3.5 h-3.5" /> {r.block}, {r.district}
                </span>
                <span
                  className={`inline-flex items-center gap-1 text-xs px-2.5 py-0.5 rounded-full font-semibold ${
                    r.llm_source === 'gemini'
                      ? 'bg-teal-100 text-teal-800 border border-teal-200'
                      : 'bg-slate-100 text-slate-700 border border-slate-200'
                  }`}
                >
                  <Sparkles className="w-3 h-3" /> {r.llm_source === 'gemini' ? 'Gemini' : 'Rule-based'}
                </span>
                {r.often_rejected && (
                  <span className="inline-flex items-center gap-1 text-xs px-2.5 py-0.5 rounded-full bg-amber-100 text-amber-900 font-bold">
                    <AlertTriangle className="w-3 h-3" /> Often rejected by officers ({r.type_acceptance_rate}%)
                  </span>
                )}
              </div>

              <span
                className={`px-2.5 py-1 text-xs font-bold rounded-lg uppercase ${
                  r.status === 'accepted'
                    ? 'bg-emerald-100 text-emerald-800'
                    : r.status === 'rejected'
                    ? 'bg-rose-100 text-rose-800'
                    : 'bg-slate-100 text-slate-700'
                }`}
              >
                {t(r.status)}
              </span>
            </div>

            <div>
              <h3 className="text-base font-bold text-slate-900">{r.cluster_title}</h3>
              <p className="text-sm text-slate-800 mt-1">
                <strong>Recommended Preventive Action:</strong> {r.action_en}
              </p>
              <p className="text-xs text-slate-600 mt-1">{r.why_en}</p>
            </div>

            {/* Mandatory Simple Hindi Explanation */}
            <div className="p-3.5 rounded-lg bg-amber-50 border border-amber-200 space-y-1">
              <div className="text-xs font-bold text-amber-900">सरल हिंदी व्याख्या (क्यों सुझाया गया):</div>
              <div className="text-sm text-amber-950 font-medium">{r.why_hi}</div>
              <div className="text-xs text-amber-900 pt-1">
                <strong>सुझावित कार्रवाई:</strong> {r.action_hi}
              </div>
            </div>

            <div className="flex flex-col lg:flex-row items-stretch lg:items-center gap-2.5 pt-1">
              <input
                type="text"
                placeholder="Optional officer note (saved in audit log)..."
                value={notes[r.id] || ''}
                onChange={(e) => setNotes({ ...notes, [r.id]: e.target.value })}
                className="flex-1 px-3 py-2 text-xs border border-slate-300 rounded-lg"
              />
              <select
                value={reasons[r.id] || ''}
                onChange={(e) => setReasons({ ...reasons, [r.id]: e.target.value })}
                className="px-3 py-2 text-xs border border-slate-300 rounded-lg bg-white"
              >
                {REJECTION_REASONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
              <div className="flex items-center gap-2">
                <button
                  onClick={() => handleDecision(r.id, 'accepted')}
                  className="inline-flex items-center gap-1.5 px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold rounded-lg cursor-pointer"
                >
                  <Check className="w-4 h-4" /> {t('accept')}
                </button>
                <button
                  onClick={() => handleDecision(r.id, 'rejected')}
                  className="inline-flex items-center gap-1.5 px-4 py-2 bg-rose-600 hover:bg-rose-700 text-white text-xs font-semibold rounded-lg cursor-pointer"
                >
                  <X className="w-4 h-4" /> {t('reject')}
                </button>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
