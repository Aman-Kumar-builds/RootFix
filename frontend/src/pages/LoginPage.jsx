import React, { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Languages, AlertCircle, ShieldCheck, CheckCircle2 } from 'lucide-react';
import { api, setAuthSession } from '../api';

export default function LoginPage({ onLoginSuccess, sessionMessage }) {
  const { t, i18n } = useTranslation();
  const [mode, setMode] = useState('login'); // 'login' | 'signup'
  const [username, setUsername] = useState('');
  const [fullName, setFullName] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [info, setInfo] = useState('');
  const [loading, setLoading] = useState(false);

  const toggleLanguage = () => {
    i18n.changeLanguage(i18n.language === 'en' ? 'hi' : 'en');
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setInfo('');
    setLoading(true);
    try {
      if (mode === 'login') {
        const res = await api.login(username.trim(), password);
        setAuthSession(res.access_token, res.user);
        onLoginSuccess(res.user);
      } else {
        const res = await api.signup(username.trim(), fullName.trim(), password);
        setInfo(res.message || 'Your account is waiting for admin approval.');
        setUsername('');
        setFullName('');
        setPassword('');
        setMode('login');
      }
    } catch (err) {
      setError(err.message || (mode === 'login' ? 'Login failed' : 'Sign up failed'));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-900 flex flex-col justify-center items-center p-4">
      <div className="w-full max-w-md space-y-4">
        <div className="flex justify-end">
          <button
            type="button"
            onClick={toggleLanguage}
            className="inline-flex items-center gap-2 px-3 py-1.5 rounded-lg border border-slate-700 bg-slate-800 hover:bg-slate-700 text-xs font-semibold text-slate-200 cursor-pointer"
          >
            <Languages className="w-4 h-4 text-blue-400" />
            {i18n.language === 'en' ? 'हिंदी में देखें' : 'Switch to English'}
          </button>
        </div>

        <div className="bg-white rounded-2xl shadow-xl p-8 space-y-5">
          <div className="text-center space-y-1.5">
            <img
              src="/logos/rootfix-logo.svg"
              alt="RootFix"
              className="h-24 w-24 mx-auto mb-2 object-contain"
            />
            <h1 className="text-2xl font-extrabold text-slate-900">{t('appName')}</h1>
            <p className="text-xs font-medium text-teal-700">{t('tagline')}</p>
            <p className="text-xs text-slate-500 pt-1">
              {mode === 'login' ? t('loginSubtitle') : t('signupSubtitle')}
            </p>
          </div>

          {sessionMessage && (
            <div className="p-3 rounded-lg bg-amber-50 border border-amber-200 text-amber-900 text-xs flex items-center gap-2">
              <AlertCircle className="w-4 h-4 shrink-0 text-amber-600" />
              <span>{sessionMessage}</span>
            </div>
          )}

          {info && (
            <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-900 text-xs flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 shrink-0 text-emerald-600" />
              <span>{info}</span>
            </div>
          )}

          {error && (
            <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-xs flex items-center gap-2">
              <AlertCircle className="w-4 h-4 shrink-0 text-rose-600" />
              <span>{error}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                {t('username')}
              </label>
              <input
                type="text"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder={mode === 'login' ? 'e.g. officer_demo' : '3-30 chars (letters, digits, _)'}
                className="w-full px-3.5 py-2.5 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
                required
                autoComplete="username"
              />
            </div>

            {mode === 'signup' && (
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  {t('fullName')}
                </label>
                <input
                  type="text"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="e.g. Priya Sharma (Block Officer)"
                  className="w-full px-3.5 py-2.5 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
                  required
                />
              </div>
            )}

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                {t('password')}
              </label>
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder={mode === 'signup' ? 'Min 8 chars, not containing username' : ''}
                className="w-full px-3.5 py-2.5 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
                required
                autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
              />
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 bg-blue-600 hover:bg-blue-700 text-white text-sm font-semibold rounded-lg transition-colors cursor-pointer disabled:opacity-60"
            >
              {loading
                ? 'Please wait...'
                : mode === 'login'
                ? t('signIn')
                : t('signupTitle')}
            </button>
          </form>

          <div className="text-center">
            <button
              type="button"
              onClick={() => {
                setError('');
                setInfo('');
                setMode(mode === 'login' ? 'signup' : 'login');
              }}
              className="text-xs font-semibold text-blue-600 hover:underline cursor-pointer"
            >
              {mode === 'login' ? t('createAccount') : t('backToLogin')}
            </button>
          </div>

          <div className="pt-3 border-t border-slate-100 flex items-center gap-2 text-[11px] text-slate-500">
            <ShieldCheck className="w-4 h-4 text-emerald-600 shrink-0" />
            <span>
              Protected by Argon2 hashing, 60-min JWT sessions, and 10-min lockout after 5 failed attempts. Synthetic Bhopal demo data only.
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
