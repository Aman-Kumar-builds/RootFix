import React, { useEffect, useState } from 'react';
import { MapContainer, TileLayer, CircleMarker, Popup } from 'react-leaflet';
import { Flame, TrendingUp } from 'lucide-react';
import { api } from '../api';

export default function HotspotMapPage() {
  const [hotspots, setHotspots] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .getHotspots()
      .then((res) => {
        setHotspots(res.hotspots || []);
        setAlerts(res.trend_alerts || []);
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="p-8 text-slate-500">Loading hotspot map...</div>;

  const getColor = (rate) => {
    if (rate >= 35) return '#dc2626';
    if (rate >= 20) return '#ea580c';
    if (rate >= 12) return '#eab308';
    return '#16a34a';
  };

  return (
    <div className="space-y-6">
      {/* Emerging Trend Alerts */}
      <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm space-y-3">
        <div className="flex items-center gap-2">
          <TrendingUp className="w-5 h-5 text-rose-600" />
          <h2 className="text-base font-bold text-slate-900">Emerging Trend Alerts (Last 14 Days vs Baseline)</h2>
        </div>
        {alerts.length === 0 ? (
          <div className="text-sm text-slate-500">No sudden spikes detected in the last 14 days.</div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {alerts.map((a, idx) => (
              <div key={idx} className="p-3.5 rounded-lg bg-rose-50 border border-rose-200 space-y-1">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold uppercase text-rose-700">
                    {a.block}, {a.district} • {a.category}
                  </span>
                  <span className="px-2 py-0.5 text-xs font-bold bg-rose-600 text-white rounded-full">
                    {a.multiplier}x Spike
                  </span>
                </div>
                <p className="text-sm text-slate-800">{a.message}</p>
                <p className="text-xs text-rose-800">{a.message_hi}</p>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Block-Level Heatmap */}
      <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Flame className="w-5 h-5 text-amber-600" />
            <h3 className="text-base font-bold text-slate-900">
              District & Block Repeat-Complaint Heatmap (Block-Level Only)
            </h3>
          </div>
          <div className="flex items-center gap-3 text-xs text-slate-600">
            <span className="inline-flex items-center gap-1"><span className="w-3 h-3 rounded-full bg-red-600 inline-block" /> ≥35% Repeat</span>
            <span className="inline-flex items-center gap-1"><span className="w-3 h-3 rounded-full bg-orange-600 inline-block" /> 20–34%</span>
            <span className="inline-flex items-center gap-1"><span className="w-3 h-3 rounded-full bg-yellow-500 inline-block" /> 12–19%</span>
            <span className="inline-flex items-center gap-1"><span className="w-3 h-3 rounded-full bg-green-600 inline-block" /> &lt;12%</span>
          </div>
        </div>

        <div className="h-[440px] w-full rounded-xl overflow-hidden border border-slate-200">
          <MapContainer center={[23.26, 77.41]} zoom={9} style={{ height: '100%', width: '100%' }}>
            <TileLayer
              attribution="&copy; OpenStreetMap contributors"
              url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
            />
            {hotspots.map((h, i) => {
              const radius = Math.min(34, Math.max(10, 8 + h.repeat_complaints * 0.45));
              const color = getColor(h.repeat_rate);
              return (
                <CircleMarker
                  key={i}
                  center={[h.latitude, h.longitude]}
                  radius={radius}
                  pathOptions={{ color, fillColor: color, fillOpacity: 0.55, weight: 2 }}
                >
                  <Popup>
                    <div className="text-xs space-y-1">
                      <div className="font-bold text-sm">{h.block} Block, {h.district}</div>
                      <div>Total Complaints: <strong>{h.total_complaints}</strong></div>
                      <div>Repeat Complaints: <strong className="text-rose-600">{h.repeat_complaints}</strong></div>
                      <div>Repeat Rate: <strong>{h.repeat_rate}%</strong></div>
                      <div>Vague Closures: <strong>{h.vague_closures}</strong></div>
                    </div>
                  </Popup>
                </CircleMarker>
              );
            })}
          </MapContainer>
        </div>
      </div>
    </div>
  );
}
