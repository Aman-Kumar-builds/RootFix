import React, { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Upload, Download, Mic, MicOff, CheckCircle2, AlertCircle, ShieldCheck } from 'lucide-react';
import { api } from '../api';

const BHOPAL_BLOCKS = ['Kolar', 'Huzur', 'Berasia', 'Phanda', 'Bairagarh'];
const CATEGORIES = [
  'Water Supply',
  'Electricity',
  'Ration / PDS',
  'Streetlights',
  'Roads & Drainage',
  'Sanitation',
  'Bribery / Corruption',
];
const CAT_TO_DEPT = {
  'Water Supply': 'PHE / Jal Nigam',
  Electricity: 'MPMKVVCL Power',
  'Ration / PDS': 'Food & Civil Supplies',
  Streetlights: 'Municipal Lighting',
  'Roads & Drainage': 'Public Works (PWD)',
  Sanitation: 'Swachhata Mission',
  'Bribery / Corruption': 'Vigilance & Admin',
};

export default function UploadDataPage() {
  const { i18n } = useTranslation();

  // Feature 1: CSV Upload state
  const [file, setFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [uploadStatus, setUploadStatus] = useState('');
  const [uploadResult, setUploadResult] = useState(null);
  const [uploadError, setUploadError] = useState('');

  // Feature 2: Voice Input state
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  const speechSupported = Boolean(SpeechRecognition);
  const [listening, setListening] = useState(false);
  const [voiceText, setVoiceText] = useState('');
  const [voiceBlock, setVoiceBlock] = useState('Kolar');
  const [voiceCat, setVoiceCat] = useState('Water Supply');
  const [voiceSubmitting, setVoiceSubmitting] = useState(false);
  const [voiceResult, setVoiceResult] = useState(null);
  const [voiceError, setVoiceError] = useState('');

  const handleTemplateDownload = () => {
    api.downloadFile('/api/complaints/template', 'rootfix_complaints_template.csv');
  };

  const handleCsvUpload = async (e) => {
    e.preventDefault();
    if (!file) return;
    setUploading(true);
    setUploadError('');
    setUploadResult(null);
    setUploadStatus('Redacting PII, validating rows, and re-running ML clustering...');
    try {
      const res = await api.uploadCsv(file);
      setUploadResult(res);
      setUploadStatus('');
    } catch (err) {
      setUploadError(err.message || 'CSV upload failed.');
      setUploadStatus('');
    } finally {
      setUploading(false);
    }
  };

  const startVoiceRecognition = () => {
    if (!SpeechRecognition) return;
    setVoiceError('');
    setVoiceResult(null);
    const recognition = new SpeechRecognition();
    recognition.lang = i18n.language === 'hi' ? 'hi-IN' : 'en-IN';
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;

    recognition.onstart = () => setListening(true);
    recognition.onend = () => setListening(false);
    recognition.onerror = (ev) => {
      setListening(false);
      setVoiceError(`Voice input error (${ev.error}). You can type or edit directly below.`);
    };
    recognition.onresult = (ev) => {
      const transcript = ev.results[0][0].transcript;
      setVoiceText((prev) => (prev ? `${prev} ${transcript}` : transcript));
    };
    recognition.start();
  };

  const handleVoiceSubmit = async (e) => {
    e.preventDefault();
    if (!voiceText.trim()) return;
    setVoiceSubmitting(true);
    setVoiceError('');
    setVoiceResult(null);
    try {
      const res = await api.submitVoiceComplaint({
        text: voiceText.trim(),
        department: CAT_TO_DEPT[voiceCat] || 'PHE / Jal Nigam',
        district: 'Bhopal',
        block: voiceBlock,
        category: voiceCat,
      });
      setVoiceResult(res);
      setVoiceText('');
    } catch (err) {
      setVoiceError(err.message || 'Submission failed.');
    } finally {
      setVoiceSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Feature 1: CSV Upload */}
      <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-bold text-slate-900">Upload Grievance CSV</h2>
            <p className="text-xs text-slate-500">
              Max 5 MB (.csv only). PII (names, phones, addresses) is redacted before storage or ML analysis.
            </p>
          </div>
          <button
            type="button"
            onClick={handleTemplateDownload}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-slate-300 bg-slate-50 hover:bg-slate-100 text-xs font-semibold text-slate-800 cursor-pointer"
          >
            <Download className="w-4 h-4 text-blue-600" />
            Download Sample CSV Template
          </button>
        </div>

        <form onSubmit={handleCsvUpload} className="flex flex-col sm:flex-row items-stretch sm:items-center gap-3">
          <input
            type="file"
            accept=".csv,text/csv"
            onChange={(e) => setFile(e.target.files?.[0] || null)}
            className="flex-1 text-sm text-slate-700 file:mr-3 file:py-2 file:px-4 file:rounded-lg file:border-0 file:text-xs file:font-semibold file:bg-blue-50 file:text-blue-700 hover:file:bg-blue-100 border border-slate-300 rounded-lg p-1.5"
            required
          />
          <button
            type="submit"
            disabled={uploading || !file}
            className="inline-flex items-center justify-center gap-2 px-5 py-2.5 bg-blue-600 hover:bg-blue-700 text-white text-sm font-semibold rounded-lg cursor-pointer disabled:opacity-60"
          >
            <Upload className="w-4 h-4" />
            {uploading ? 'Processing...' : 'Upload & Analyze'}
          </button>
        </form>

        {uploadStatus && (
          <div className="p-3 rounded-lg bg-blue-50 border border-blue-200 text-xs text-blue-800">
            {uploadStatus}
          </div>
        )}

        {uploadError && (
          <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-xs text-rose-800 flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{uploadError}</span>
          </div>
        )}

        {uploadResult && (
          <div className="space-y-3 p-4 rounded-xl bg-slate-50 border border-slate-200">
            <div className="flex flex-wrap gap-3 text-xs font-semibold">
              <span className="px-3 py-1 rounded-full bg-emerald-100 text-emerald-800">
                Rows Accepted: {uploadResult.rows_accepted}
              </span>
              <span className="px-3 py-1 rounded-full bg-rose-100 text-rose-800">
                Rows Rejected: {uploadResult.rows_rejected}
              </span>
              <span className="px-3 py-1 rounded-full bg-blue-100 text-blue-800">
                Clusters Updated: {uploadResult.clusters_count}
              </span>
            </div>

            {uploadResult.errors?.length > 0 && (
              <div className="space-y-1">
                <div className="text-xs font-bold text-rose-700">Row-Level Validation Errors:</div>
                <ul className="text-xs text-rose-800 list-disc pl-5 max-h-40 overflow-y-auto">
                  {uploadResult.errors.map((err, i) => (
                    <li key={i}>
                      Row {err.row}: {err.error}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Feature 2: Voice Complaint Input */}
      <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-bold text-slate-900">Voice Complaint Input (Hindi / English)</h2>
            <p className="text-xs text-slate-500">
              Uses browser Web Speech API ({i18n.language === 'hi' ? 'hi-IN' : 'en-IN'}). Audio is never stored—only PII-redacted text is saved.
            </p>
          </div>
          {speechSupported ? (
            <button
              type="button"
              onClick={startVoiceRecognition}
              disabled={listening}
              className={`inline-flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-semibold cursor-pointer ${
                listening
                  ? 'bg-rose-600 text-white animate-pulse'
                  : 'bg-indigo-600 hover:bg-indigo-700 text-white'
              }`}
            >
              {listening ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
              {listening ? 'Listening...' : `Speak (${i18n.language === 'hi' ? 'हिंदी' : 'English'})`}
            </button>
          ) : (
            <span className="text-xs px-3 py-1.5 rounded-lg bg-amber-50 border border-amber-200 text-amber-900">
              Web Speech API not supported in this browser — use the text box below.
            </span>
          )}
        </div>

        <form onSubmit={handleVoiceSubmit} className="space-y-3">
          <textarea
            rows={3}
            value={voiceText}
            onChange={(e) => setVoiceText(e.target.value)}
            placeholder="Speak using the microphone button or type a grievance here (e.g., 'कोलार में पानी की सप्लाई 3 दिन से बंद है')..."
            className="w-full px-3.5 py-2.5 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
            required
          />

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <select
              value={voiceBlock}
              onChange={(e) => setVoiceBlock(e.target.value)}
              className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
            >
              {BHOPAL_BLOCKS.map((b) => (
                <option key={b} value={b}>
                  Bhopal — {b}
                </option>
              ))}
            </select>

            <select
              value={voiceCat}
              onChange={(e) => setVoiceCat(e.target.value)}
              className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
            >
              {CATEGORIES.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>

            <button
              type="submit"
              disabled={voiceSubmitting || !voiceText.trim()}
              className="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white text-sm font-semibold rounded-lg cursor-pointer disabled:opacity-60"
            >
              {voiceSubmitting ? 'Saving...' : 'Submit Redacted Complaint'}
            </button>
          </div>
        </form>

        {voiceError && (
          <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-xs text-rose-800">
            {voiceError}
          </div>
        )}

        {voiceResult && (
          <div className="p-3.5 rounded-lg bg-emerald-50 border border-emerald-200 text-xs text-emerald-900 space-y-1">
            <div className="font-bold flex items-center gap-1.5">
              <CheckCircle2 className="w-4 h-4 text-emerald-600" />
              Saved as {voiceResult.id} (source: voice, {voiceResult.redacted_count} PII entities redacted)
            </div>
            <div>
              <strong>Stored Text:</strong> {voiceResult.redacted_text}
            </div>
          </div>
        )}

        <div className="flex items-center gap-2 text-[11px] text-slate-500 pt-1">
          <ShieldCheck className="w-4 h-4 text-emerald-600" />
          <span>All uploaded and voice-transcribed complaints are de-identified before storage.</span>
        </div>
      </div>
    </div>
  );
}
