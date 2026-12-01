import React, { useEffect, useState } from 'react';
import { Bell, Check, EyeOff, ArrowRight } from 'lucide-react';
import { api } from '../api';

export default function AlertsPage({ onOpenCluster, onAlertsChanged }) {
  const [alerts, setAlerts] = useState([]);
  const [loading, setLoading] = useState(true);

  const load = () => {
    setLoading(true);
    api
      .getAlerts()
      .then((res) => {
        setAlerts(res.alerts || []);
        if (onAlertsChanged) onAlertsChanged(res.active_count || 0);
      })
      .finally(() => setLoading(false));
  };

  useEffect(load, []);

  const handleStatus = async (id, status) => {
    await api.updateAlertStatus(id, status);
    load();
  };

  if (loading) return <div className="p-8 text-slate-500">Checking emerging alerts...</div>;

  return (
    <div className="space-y-5">
      <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <Bell className="w-5 h-5 text-rose-600" />
          <div>
            <h2 className="text-lg font-bold text-slate-900">Emerging Issue & Repeat Alerts</h2>
            <p className="text-xs text-slate-500">
              Rule-based alerts triggered on ≥3x spikes (14-day window) or repeated reopenings (synthetic data).
            </p>
          </div>
        </div>
      </div>

      {alerts.length === 0 ? (
        <div className="bg-white p-6 rounded-xl border border-slate-200 text-sm text-slate-500">
          No alerts currently triggered.
        </div>
      ) : (
        <div className="space-y-3">
          {alerts.map((a) => (
            <div
              key={a.id}
              className={`p-5 rounded-xl border shadow-sm space-y-3 ${
                a.status === 'active'
                  ? 'bg-rose-50/60 border-rose-200'
                  : a.status === 'seen'
                  ? 'bg-white border-slate-200'
                  : 'bg-slate-100 border-slate-200 opacity-70'
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span
                    className={`px-2.5 py-0.5 text-xs font-bold rounded-full uppercase ${
                      a.alert_type === 'surge'
                        ? 'bg-rose-600 text-white'
                        : 'bg-amber-600 text-white'
                    }`}
                  >
                    {a.alert_type}
                  </span>
                  <span className="text-sm font-bold text-slate-900">
                    {a.block}, {a.district} • {a.category}
                  </span>
                  <span className="px-2 py-0.5 text-xs font-semibold rounded bg-white border border-slate-200 text-slate-700">
                    {a.change_summary}
                  </span>
                </div>

                <span className="text-xs font-bold uppercase text-slate-600">
                  Status: {a.status}
                  {a.updated_by ? ` (${a.updated_by})` : ''}
                </span>
              </div>

              <div className="space-y-1">
                <p className="text-sm text-slate-800">{a.message_en}</p>
                <p className="text-xs font-medium text-indigo-800">{a.message_hi}</p>
              </div>

              <div className="flex flex-wrap items-center gap-2 pt-1">
                {a.cluster_id && (
                  <button
                    onClick={() => onOpenCluster && onOpenCluster(a.cluster_id)}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-blue-50 hover:bg-blue-100 text-blue-700 text-xs font-semibold cursor-pointer"
                  >
                    View Related Cluster #{a.cluster_id}
                    <ArrowRight className="w-3.5 h-3.5" />
                  </button>
                )}

                {a.status !== 'seen' && (
                  <button
                    onClick={() => handleStatus(a.id, 'seen')}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold cursor-pointer"
                  >
                    <Check className="w-3.5 h-3.5" /> Mark Seen
                  </button>
                )}

                {a.status !== 'dismissed' && (
                  <button
                    onClick={() => handleStatus(a.id, 'dismissed')}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-slate-700 hover:bg-slate-800 text-white text-xs font-semibold cursor-pointer"
                  >
                    <EyeOff className="w-3.5 h-3.5" /> Dismiss
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
