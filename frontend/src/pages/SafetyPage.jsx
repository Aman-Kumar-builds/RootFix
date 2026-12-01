import React from 'react';
import { ShieldCheck, AlertTriangle, CheckCircle2, Clock } from 'lucide-react';

const IMPLEMENTED = [
  {
    title: 'Environment-Based Secrets (.env)',
    desc: 'JWT_SECRET, LLM API keys, and initial demo passwords are read only from environment variables or .env (excluded via .gitignore).',
  },
  {
    title: 'Strict CORS & Security Headers',
    desc: 'CORS restricts access to the configured frontend origin only (not "*"). Responses include X-Content-Type-Options, X-Frame-Options, and Referrer-Policy; stack traces are suppressed.',
  },
  {
    title: 'Argon2 Password Hashing & 60-Min JWT + RBAC',
    desc: 'Passwords are hashed with Argon2. All data endpoints require a valid 60-minute JWT. Admin-only endpoints (Audit Log, User Management) enforce role checks (403 otherwise).',
  },
  {
    title: 'Login Rate Limiting & Password Rules',
    desc: 'Passwords must be at least 8 characters, cannot contain the username, and reject common passwords. Five failed login attempts lock out the username/IP for 10 minutes without revealing whether a username exists.',
  },
  {
    title: 'Self Sign-Up with Admin Approval & Password Management',
    desc: 'Public sign-ups always default to officer/pending and require admin approval before login (rate-limited to 5/hour/IP). Logged-in users can change their password, and admins manage roles, deactivations, and temporary resets.',
  },
  {
    title: 'Pydantic Validation & Parameterized SQL',
    desc: 'All request bodies and query parameters are validated with Pydantic; all SQLite queries use parameterized bindings to prevent SQL injection.',
  },
  {
    title: 'PII Redaction Before Storage & Gemini LLM Calls',
    desc: 'Names, phone numbers, emails, and street addresses are redacted to [NAME], [PHONE], and [ADDRESS] before storing, clustering, or sending any sample to the Google Gemini API (re-redacted before every LLM call with prompt-injection delimiters).',
  },
  {
    title: 'Auditable Gemini & Officer Outputs',
    desc: 'Every Gemini LLM output (including model name), rule-based fallback, login/logout, recommendation decision, and intervention is recorded in the append-only audit_log with a timestamp.',
  },
  {
    title: 'Human-in-the-Loop & Block-Level Geo Only',
    desc: 'No automated adverse action against citizens or officers. Officers make all final decisions, and maps/comparisons aggregate at block/district level only.',
  },
  {
    title: 'Validated CSV Upload & Audio-Free Voice Input',
    desc: 'CSV uploads enforce .csv type, 5 MB limit, and row-level validation with PII redaction before storage. Voice input uses browser SpeechRecognition and never stores audio.',
  },
  {
    title: 'Explainable Feedback Ranking & Offline PDF',
    desc: 'Officer Accept/Reject feedback adjusts recommendation ranking via a transparent threshold rule (logged in audit_log), and bilingual PDFs render offline with an officer-authority footer.',
  },
];

const NEEDED_FOR_GOV = [
  {
    title: 'HTTPS / TLS Termination',
    desc: 'Deploy behind a TLS-terminating reverse proxy (e.g., Nginx/NIC cloud load balancer) with HSTS enabled.',
  },
  {
    title: 'Government SSO / Identity Provider',
    desc: 'Integrate with NIC Parichay / e-Pramaan / departmental LDAP instead of local demo accounts.',
  },
  {
    title: 'Database Encryption at Rest & Backups',
    desc: 'Migrate from local SQLite to encrypted PostgreSQL with automated, geo-redundant backups.',
  },
  {
    title: 'Formal Security Audit & Penetration Test',
    desc: 'Complete CERT-In empanelled VAPT certification prior to production rollout.',
  },
  {
    title: 'Data Protection Law Compliance (DPDP Act 2023)',
    desc: 'Implement formal retention schedules, consent/notice records, and Data Protection Officer (DPO) workflows.',
  },
];

export default function SafetyPage() {
  return (
    <div className="space-y-6">
      <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm space-y-2">
        <div className="flex items-center gap-2">
          <ShieldCheck className="w-6 h-6 text-emerald-600" />
          <h2 className="text-xl font-bold text-slate-900">Safety, Security & Governance</h2>
        </div>
        <p className="text-sm text-slate-600">
          Honest disclosure: <strong>RootFix is a hackathon prototype running on 100% synthetic Bhopal/MP grievance data.</strong> Below is what is implemented today vs. what is required before real government deployment.
        </p>
      </div>

      {/* Group 1: Implemented */}
      <div className="space-y-3">
        <div className="flex items-center gap-2 text-emerald-800 font-bold text-base">
          <CheckCircle2 className="w-5 h-5 text-emerald-600" />
          <span>Implemented in This Prototype</span>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {IMPLEMENTED.map((item, i) => (
            <div key={i} className="bg-white p-4 rounded-xl border border-emerald-200 shadow-sm space-y-1">
              <div className="text-sm font-bold text-slate-900">{item.title}</div>
              <p className="text-xs text-slate-600 leading-relaxed">{item.desc}</p>
            </div>
          ))}
        </div>
      </div>

      {/* Group 2: Needed before real government use */}
      <div className="space-y-3">
        <div className="flex items-center gap-2 text-amber-800 font-bold text-base">
          <Clock className="w-5 h-5 text-amber-600" />
          <span>Needed Before Real Government Use</span>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {NEEDED_FOR_GOV.map((item, i) => (
            <div key={i} className="bg-amber-50/60 p-4 rounded-xl border border-amber-200 shadow-sm space-y-1">
              <div className="flex items-center gap-1.5 text-sm font-bold text-amber-950">
                <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0" />
                {item.title}
              </div>
              <p className="text-xs text-amber-900 leading-relaxed">{item.desc}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
