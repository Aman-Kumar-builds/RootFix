import React, { useEffect, useState } from 'react';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend } from 'recharts';
import { MapPin, Filter } from 'lucide-react';
import { api } from '../api';

const CATEGORIES = [
  'Water Supply',
  'Electricity',
  'Ration / PDS',
  'Streetlights',
  'Roads & Drainage',
  'Sanitation',
  'Bribery / Corruption',
];

export default function CompareBlocksPage() {
  const [category, setCategory] = useState('');
  const [startDate, setStartDate] = useState('2026-06-01');
  const [endDate, setEndDate] = useState('2026-11-30');
  const [data, setData] = useState(null);
  const [selectedBlock, setSelectedBlock] = useState(null);

  useEffect(() => {
    const params = { district: 'Bhopal' };
    if (category) params.category = category;
    if (startDate) params.start_date = startDate;
    if (endDate) params.end_date = endDate;
    api.compareBlocks(params).then(setData);
  }, [category, startDate, endDate]);

  if (!data) return <div className="p-8 text-slate-500">Loading Bhopal block comparison...</div>;

  const { blocks, matrix, clusters, geo_note } = data;
  const blockNames = blocks.map((b) => b.block);

  const getCell = (blk, cat) => {
    const found = matrix.find((m) => m.block === blk && m.category === cat);
    return found ? found : { count: 0, repeat_count: 0 };
  };

  const getCellBg = (rep) => {
    if (rep >= 20) return 'bg-rose-600 text-white font-bold';
    if (rep >= 10) return 'bg-orange-400 text-white font-semibold';
    if (rep >= 4) return 'bg-amber-200 text-amber-950 font-medium';
    if (rep >= 1) return 'bg-emerald-50 text-emerald-900';
    return 'bg-slate-50 text-slate-400';
  };

  const blockClusters = selectedBlock
    ? clusters.filter((c) => c.block === selectedBlock)
    : [];

  return (
    <div className="space-y-6">
      {/* Filters */}
      <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-sm flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-bold text-slate-900">Compare Bhopal Blocks</h2>
          <p className="text-xs text-slate-500">{geo_note}</p>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          <Filter className="w-4 h-4 text-slate-500" />
          <select
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="px-3 py-2 border border-slate-300 rounded-lg bg-white"
          >
            <option value="">All Categories</option>
            {CATEGORIES.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
          <input
            type="date"
            value={startDate}
            onChange={(e) => setStartDate(e.target.value)}
            className="px-2.5 py-2 border border-slate-300 rounded-lg"
          />
          <span className="text-slate-400">to</span>
          <input
            type="date"
            value={endDate}
            onChange={(e) => setEndDate(e.target.value)}
            className="px-2.5 py-2 border border-slate-300 rounded-lg"
          />
        </div>
      </div>

      {/* Table + Chart */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
          <h3 className="text-base font-bold text-slate-800 mb-3">
            Bhopal Block Metrics (Click a block to inspect)
          </h3>
          <table className="w-full text-left text-xs">
            <thead className="text-slate-500 border-b border-slate-200">
              <tr>
                <th className="py-2 pr-2">Block</th>
                <th className="py-2 pr-2">Total</th>
                <th className="py-2 pr-2">Repeat Rate</th>
                <th className="py-2 pr-2">Avg Quality</th>
                <th className="py-2">Top Recurring</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {blocks.map((b) => (
                <tr
                  key={b.block}
                  onClick={() => setSelectedBlock(b.block)}
                  className={`cursor-pointer hover:bg-blue-50 ${
                    selectedBlock === b.block ? 'bg-blue-50' : ''
                  }`}
                >
                  <td className="py-2.5 pr-2 font-bold text-blue-700 flex items-center gap-1">
                    <MapPin className="w-3.5 h-3.5" /> {b.block}
                  </td>
                  <td className="py-2.5 pr-2 font-semibold">{b.total_complaints}</td>
                  <td className="py-2.5 pr-2 text-rose-600 font-bold">{b.repeat_rate}%</td>
                  <td className="py-2.5 pr-2">{b.avg_resolution_score}/100</td>
                  <td className="py-2.5">{b.top_category}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
          <h3 className="text-base font-bold text-slate-800 mb-3">
            Repeat Rate & Resolution Quality by Block
          </h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={blocks}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="block" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="repeat_rate" name="Repeat Rate %" fill="#e11d48" radius={[4, 4, 0, 0]} />
                <Bar
                  dataKey="avg_resolution_score"
                  name="Avg Quality Score"
                  fill="#2563eb"
                  radius={[4, 4, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Block x Category Heatmap Matrix */}
      <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm overflow-x-auto space-y-3">
        <h3 className="text-base font-bold text-slate-800">
          Block × Category Matrix (Repeat Count / Total)
        </h3>
        <table className="w-full text-center text-xs border-collapse">
          <thead>
            <tr className="text-slate-600 border-b border-slate-200">
              <th className="py-2 px-3 text-left">Block</th>
              {CATEGORIES.map((cat) => (
                <th key={cat} className="py-2 px-2">
                  {cat}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {blockNames.map((blk) => (
              <tr key={blk}>
                <td
                  onClick={() => setSelectedBlock(blk)}
                  className="py-2.5 px-3 text-left font-bold text-blue-700 cursor-pointer hover:underline"
                >
                  {blk}
                </td>
                {CATEGORIES.map((cat) => {
                  const cell = getCell(blk, cat);
                  return (
                    <td key={cat} className={`py-2 px-2 border border-white rounded ${getCellBg(cell.repeat_count)}`}>
                      {cell.repeat_count} / {cell.count}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Selected Block Clusters & Recommendations */}
      {selectedBlock && (
        <div className="bg-white p-5 rounded-xl border border-blue-200 shadow-sm space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-bold text-slate-900">
              Clusters & Recommendations for {selectedBlock} Block (Bhopal)
            </h3>
            <button
              onClick={() => setSelectedBlock(null)}
              className="text-xs text-slate-500 hover:text-slate-800 cursor-pointer"
            >
              Close
            </button>
          </div>

          {blockClusters.length === 0 ? (
            <p className="text-xs text-slate-500">
              No dominant clusters centered solely on {selectedBlock}; check Root-Cause Explorer for cross-block clusters.
            </p>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {blockClusters.map((c) => (
                <div key={c.id} className="p-4 rounded-lg bg-slate-50 border border-slate-200 space-y-1.5">
                  <div className="text-xs font-bold text-blue-700">
                    Cluster #{c.id} • {c.category} ({c.repeat_rate}% repeat)
                  </div>
                  <div className="text-sm font-bold text-slate-900">{c.title}</div>
                  {c.action_en && (
                    <div className="text-xs text-slate-700">
                      <strong>Action:</strong> {c.action_en}
                    </div>
                  )}
                  {c.why_hi && <div className="text-xs text-amber-900">{c.why_hi}</div>}
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
