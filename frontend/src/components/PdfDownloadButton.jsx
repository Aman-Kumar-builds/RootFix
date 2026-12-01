import React, { useState } from 'react';
import { Download } from 'lucide-react';
import { api } from '../api';

export default function PdfDownloadButton() {
  const [lang, setLang] = useState('en');
  const [downloading, setDownloading] = useState(false);

  const handleDownload = async () => {
    setDownloading(true);
    try {
      await api.downloadFile(`/api/reports/pdf?lang=${lang}`, `rootfix_report_${lang}.pdf`);
    } finally {
      setDownloading(false);
    }
  };

  return (
    <div className="inline-flex items-center gap-2 bg-white border border-slate-300 rounded-lg px-2 py-1 shadow-xs">
      <select
        value={lang}
        onChange={(e) => setLang(e.target.value)}
        className="text-xs font-medium text-slate-700 bg-transparent focus:outline-none cursor-pointer"
        aria-label="Report Language"
      >
        <option value="en">PDF: English</option>
        <option value="hi">PDF: हिंदी (Hindi)</option>
      </select>
      <button
        onClick={handleDownload}
        disabled={downloading}
        className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold rounded-md cursor-pointer disabled:opacity-60"
      >
        <Download className="w-3.5 h-3.5" />
        {downloading ? 'Generating...' : 'Download Report'}
      </button>
    </div>
  );
}
