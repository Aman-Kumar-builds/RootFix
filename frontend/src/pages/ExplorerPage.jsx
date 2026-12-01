import React, { useEffect, useState } from 'react';
import { Layers, ChevronDown, ChevronUp, MapPin, Repeat } from 'lucide-react';
import { api } from '../api';
import PdfDownloadButton from '../components/PdfDownloadButton';

export default function ExplorerPage({ initialClusterId = null }) {
  const [clusters, setClusters] = useState([]);
  const [deptFilter, setDeptFilter] = useState('');
  const [expandedId, setExpandedId] = useState(initialClusterId);
  const [complaints, setComplaints] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    api
      .getClusters(deptFilter ? { department: deptFilter } : {})
      .then((res) => setClusters(res.clusters || []))
      .finally(() => setLoading(false));
  }, [deptFilter]);

  useEffect(() => {
    if (initialClusterId) {
      setExpandedId(initialClusterId);
      api.getClusterComplaints(initialClusterId).then((res) => setComplaints(res.complaints || []));
    }
  }, [initialClusterId]);

  const toggleExpand = async (id) => {
    if (expandedId === id) {
      setExpandedId(null);
      return;
    }
    setExpandedId(id);
    const res = await api.getClusterComplaints(id);
    setComplaints(res.complaints || []);
  };

  const departments = [
    'PHE / Jal Nigam',
    'MPMKVVCL Power',
    'Food & Civil Supplies',
    'Municipal Lighting',
    'Public Works (PWD)',
    'Swachhata Mission',
    'Vigilance & Admin',
  ];

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-white p-4 rounded-xl border border-slate-200 shadow-sm">
        <div>
          <h2 className="text-lg font-bold text-slate-900">Multilingual Root-Cause Explorer</h2>
          <p className="text-xs text-slate-500">
            Hindi, English, and Hinglish grievances about the same systemic issue are grouped via multilingual embeddings.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={deptFilter}
            onChange={(e) => setDeptFilter(e.target.value)}
            className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
          >
            <option value="">All Departments</option>
            {departments.map((d) => (
              <option key={d} value={d}>
                {d}
              </option>
            ))}
          </select>
          <PdfDownloadButton />
        </div>
      </div>

      {loading ? (
        <div className="p-8 text-slate-500">Loading clusters...</div>
      ) : (
        <div className="grid grid-cols-1 gap-4">
          {clusters.map((c) => (
            <div key={c.id} className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
              <div className="p-5 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
                <div className="space-y-2 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="px-2.5 py-0.5 text-xs font-semibold rounded-full bg-blue-50 text-blue-700">
                      Cluster #{c.id}
                    </span>
                    <span className="px-2.5 py-0.5 text-xs font-medium rounded-full bg-slate-100 text-slate-700">
                      {c.department}
                    </span>
                    <span className="inline-flex items-center gap-1 text-xs text-slate-500">
                      <MapPin className="w-3.5 h-3.5" /> {c.block}, {c.district}
                    </span>
                  </div>
                  <h3 className="text-base font-bold text-slate-900">{c.title}</h3>
                  {c.title_hi && <div className="text-xs text-indigo-700 font-medium">{c.title_hi}</div>}
                  <p className="text-sm text-slate-700">
                    <span className="font-semibold">Likely Root Cause:</span> {c.root_cause}
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-4 shrink-0">
                  <div className="text-center px-3 py-2 bg-slate-50 rounded-lg border border-slate-100">
                    <div className="text-xs text-slate-500">Complaints</div>
                    <div className="text-lg font-bold text-slate-900">{c.complaint_count}</div>
                  </div>
                  <div className="text-center px-3 py-2 bg-rose-50 rounded-lg border border-rose-100">
                    <div className="text-xs text-rose-600 flex items-center gap-1">
                      <Repeat className="w-3 h-3" /> Repeat Rate
                    </div>
                    <div className="text-lg font-bold text-rose-700">{c.repeat_rate}%</div>
                  </div>
                  <button
                    onClick={() => toggleExpand(c.id)}
                    className="inline-flex items-center gap-1 px-3 py-2 text-sm font-medium text-blue-700 bg-blue-50 hover:bg-blue-100 rounded-lg cursor-pointer"
                  >
                    <Layers className="w-4 h-4" />
                    Inspect
                    {expandedId === c.id ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
                  </button>
                </div>
              </div>

              {expandedId === c.id && (
                <div className="border-t border-slate-200 bg-slate-50 p-4 space-y-2">
                  <div className="text-xs font-semibold text-slate-600 uppercase">
                    Sample De-identified Multilingual Complaints in Cluster #{c.id}
                  </div>
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead>
                        <tr className="text-slate-500 border-b border-slate-200">
                          <th className="py-2 pr-3">ID</th>
                          <th className="py-2 pr-3">Date</th>
                          <th className="py-2 pr-3">Block</th>
                          <th className="py-2 pr-3">Redacted Grievance Text</th>
                          <th className="py-2 pr-3">Repeat?</th>
                          <th className="py-2">Closure Score</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-200">
                        {complaints.slice(0, 12).map((item) => (
                          <tr key={item.id}>
                            <td className="py-2 pr-3 font-mono text-slate-700">{item.id}</td>
                            <td className="py-2 pr-3 text-slate-500 whitespace-nowrap">{item.created_date}</td>
                            <td className="py-2 pr-3 text-slate-700">{item.block}</td>
                            <td className="py-2 pr-3 text-slate-800 max-w-md">{item.text}</td>
                            <td className="py-2 pr-3">
                              {item.reopened === 'yes' ? (
                                <span className="px-2 py-0.5 rounded bg-rose-100 text-rose-700 font-semibold">Yes</span>
                              ) : (
                                <span className="text-slate-400">No</span>
                              )}
                            </td>
                            <td className="py-2">
                              {item.status === 'Closed' ? (
                                <span
                                  className={`font-semibold ${
                                    item.is_vague_closure ? 'text-rose-600' : 'text-emerald-700'
                                  }`}
                                >
                                  {item.resolution_quality_score}/100
                                </span>
                              ) : (
                                <span className="text-slate-400">{item.status}</span>
                              )}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
