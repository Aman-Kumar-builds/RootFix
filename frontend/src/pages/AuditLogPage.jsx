import React, { useEffect, useState } from 'react';
import { ClipboardList } from 'lucide-react';
import { api } from '../api';

export default function AuditLogPage() {
  const [logs, setLogs] = useState([]);

  useEffect(() => {
    api.getAuditLog().then((res) => setLogs(res.logs || []));
  }, []);

  return (
    <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm space-y-4">
      <div className="flex items-center gap-2">
        <ClipboardList className="w-5 h-5 text-slate-700" />
        <div>
          <h2 className="text-lg font-bold text-slate-900">System & Officer Audit Log</h2>
          <p className="text-xs text-slate-500">
            Every ML clustering run, PII redaction, model recommendation, and officer decision is recorded with a timestamp.
          </p>
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="text-slate-500 border-b border-slate-200">
            <tr>
              <th className="py-2 pr-3">Timestamp</th>
              <th className="py-2 pr-3">Actor</th>
              <th className="py-2 pr-3">Event Type</th>
              <th className="py-2 pr-3">Entity</th>
              <th className="py-2 pr-3">Summary</th>
              <th className="py-2">Details</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {logs.map((log) => (
              <tr key={log.id}>
                <td className="py-2.5 pr-3 font-mono text-slate-500 whitespace-nowrap">{log.timestamp}</td>
                <td className="py-2.5 pr-3">
                  <span
                    className={`px-2 py-0.5 rounded font-semibold ${
                      log.actor === 'Officer'
                        ? 'bg-emerald-100 text-emerald-800'
                        : log.actor === 'Model'
                        ? 'bg-indigo-100 text-indigo-800'
                        : 'bg-slate-100 text-slate-800'
                    }`}
                  >
                    {log.actor}
                  </span>
                </td>
                <td className="py-2.5 pr-3 font-mono text-slate-700">{log.event_type}</td>
                <td className="py-2.5 pr-3 text-slate-600">
                  {log.entity_type} #{log.entity_id}
                </td>
                <td className="py-2.5 pr-3 text-slate-900 font-medium">{log.summary}</td>
                <td className="py-2.5 text-slate-500">{log.details}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
