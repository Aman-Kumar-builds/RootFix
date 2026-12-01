import React, { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import {
  AreaChart, Area, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend
} from 'recharts';
import { AlertTriangle, CheckCircle2, FileText, Repeat, ShieldCheck, Sparkles } from 'lucide-react';
import { api } from '../api';
import PdfDownloadButton from '../components/PdfDownloadButton';

export default function OverviewPage() {
  const { t } = useTranslation();
  const [data, setData] = useState(null);
  const [privacyExamples, setPrivacyExamples] = useState([]);
  const [customInput, setCustomInput] = useState(
    'My name is Ramesh Kumar, phone 9876543210, H.No. 42, Gandhi Nagar. Paani ki supply 4 din se band hai.'
  );
  const [redactedResult, setRedactedResult] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    Promise.all([api.getOverview(), api.getPrivacyDemo()])
      .then(([ov, priv]) => {
        setData(ov);
        setPrivacyExamples(priv.examples || []);
      })
      .catch((e) => setError(e.message));
  }, []);

  const handleTestRedact = async () => {
    try {
      const res = await api.redactText(customInput);
      setRedactedResult(res);
    } catch (e) {
      setError(e.message);
    }
  };

  if (error) {
    return <div className="p-6 bg-red-50 border border-red-200 rounded-xl text-red-700">{error}</div>;
  }
  if (!data) {
    return <div className="p-8 text-slate-500">Loading RootFix overview...</div>;
  }

  const { kpis, monthly_trend, category_distribution, demo_story } = data;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-xs text-slate-500">
          Synthetic Bhopal/MP dataset (~1,500 grievances). Officer is the final decision maker.
        </span>
        <PdfDownloadButton />
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
          <div className="flex items-center justify-between text-slate-500 text-sm">
            <span>{t('kpi.total')}</span>
            <FileText className="w-5 h-5 text-blue-600" />
          </div>
          <div className="mt-2 text-3xl font-bold text-slate-900">{kpis.total_complaints}</div>
          <div className="mt-1 text-xs text-slate-500">6-month synthetic window</div>
        </div>

        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
          <div className="flex items-center justify-between text-slate-500 text-sm">
            <span>{t('kpi.repeatRate')}</span>
            <Repeat className="w-5 h-5 text-rose-600" />
          </div>
          <div className="mt-2 text-3xl font-bold text-rose-600">{kpis.repeat_rate}%</div>
          <div className="mt-1 text-xs text-slate-500">{kpis.repeat_complaints} repeat / reopened tickets</div>
        </div>

        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
          <div className="flex items-center justify-between text-slate-500 text-sm">
            <span>{t('kpi.hotspots')}</span>
            <AlertTriangle className="w-5 h-5 text-amber-600" />
          </div>
          <div className="mt-2 text-3xl font-bold text-amber-600">{kpis.active_hotspots}</div>
          <div className="mt-1 text-xs text-slate-500">Clusters with ≥20% repeat rate</div>
        </div>

        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
          <div className="flex items-center justify-between text-slate-500 text-sm">
            <span>{t('kpi.actionsClosed')}</span>
            <CheckCircle2 className="w-5 h-5 text-emerald-600" />
          </div>
          <div className="mt-2 text-3xl font-bold text-emerald-600">{kpis.actions_closed}</div>
          <div className="mt-1 text-xs text-slate-500">{kpis.vague_closures} vague closures flagged</div>
        </div>
      </div>

      {/* Ready-Made Demo Story */}
      <div className="bg-gradient-to-r from-indigo-900 via-blue-900 to-slate-900 text-white rounded-2xl p-6 shadow-md">
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 items-center">
          <div className="lg:col-span-2 space-y-3">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-emerald-500/20 text-emerald-300 text-xs font-semibold">
              <Sparkles className="w-3.5 h-3.5" />
              Case Study • {demo_story.location}
            </div>
            <h2 className="text-xl font-bold">{t('demoStoryTitle')}</h2>
            <p className="text-blue-100 text-sm leading-relaxed">{t('demoStoryBody')}</p>
            <div className="flex flex-wrap gap-4 pt-1">
              <div className="bg-white/10 px-4 py-2 rounded-lg">
                <div className="text-xs text-blue-200">Before Intervention (Jun–Aug)</div>
                <div className="text-2xl font-bold text-rose-300">{demo_story.before_count} complaints</div>
              </div>
              <div className="bg-white/10 px-4 py-2 rounded-lg">
                <div className="text-xs text-blue-200">After Intervention (Sep–Nov)</div>
                <div className="text-2xl font-bold text-emerald-300">{demo_story.after_count} complaints</div>
              </div>
            </div>
          </div>

          <div className="bg-white/95 text-slate-900 rounded-xl p-4 h-52">
            <div className="text-xs font-semibold text-slate-600 mb-2">
              Kolar Water Complaints (Before vs After Sep 1)
            </div>
            <ResponsiveContainer width="100%" height="85%">
              <BarChart data={demo_story.series}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" name="Water Complaints" fill="#2563eb" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Trend & Category Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
          <h3 className="text-base font-semibold text-slate-800 mb-4">
            6-Month Trend: Total vs Repeat Complaints
          </h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={monthly_trend}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="month" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 12 }} />
                <Tooltip />
                <Legend />
                <Area type="monotone" dataKey="total" name="Total" stroke="#2563eb" fill="#dbeafe" />
                <Area type="monotone" dataKey="repeats" name="Repeats" stroke="#e11d48" fill="#ffe4e6" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
          <h3 className="text-base font-semibold text-slate-800 mb-4">
            Complaints by Service Category (Realistic Imbalance)
          </h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={category_distribution} layout="vertical" margin={{ left: 30 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis type="number" tick={{ fontSize: 11 }} />
                <YAxis dataKey="category" type="category" width={125} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="count" name="Total" fill="#3b82f6" radius={[0, 4, 4, 0]} />
                <Bar dataKey="repeats" name="Repeats" fill="#f43f5e" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Privacy Layer Before/After */}
      <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm space-y-4">
        <div className="flex items-center gap-2">
          <ShieldCheck className="w-5 h-5 text-emerald-600" />
          <h3 className="text-base font-semibold text-slate-800">{t('privacyTitle')}</h3>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {privacyExamples.map((ex, i) => (
            <div key={i} className="border border-slate-200 rounded-lg p-3.5 bg-slate-50 space-y-2 text-xs">
              <div>
                <span className="font-semibold text-rose-700 uppercase">Before: </span>
                <span className="text-slate-700">{ex.before}</span>
              </div>
              <div className="border-t border-slate-200 pt-2">
                <span className="font-semibold text-emerald-700 uppercase">After: </span>
                <span className="text-slate-900 font-medium">{ex.after}</span>
              </div>
            </div>
          ))}
        </div>

        <div className="pt-2 border-t border-slate-100">
          <div className="text-xs font-semibold text-slate-600 mb-2">Try Live PII Redaction:</div>
          <div className="flex flex-col sm:flex-row gap-2">
            <input
              type="text"
              value={customInput}
              onChange={(e) => setCustomInput(e.target.value)}
              className="flex-1 px-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
            <button
              onClick={handleTestRedact}
              className="px-4 py-2 bg-slate-900 text-white text-sm font-medium rounded-lg hover:bg-slate-800 cursor-pointer"
            >
              Redact PII
            </button>
          </div>
          {redactedResult && (
            <div className="mt-2 p-3 bg-emerald-50 border border-emerald-200 rounded-lg text-sm text-emerald-900">
              <strong>Redacted Output:</strong> {redactedResult.after}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
