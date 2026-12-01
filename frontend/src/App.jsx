import React, { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import {
  LayoutDashboard,
  Layers,
  Map,
  Columns3,
  Repeat,
  Lightbulb,
  Wrench,
  Bell,
  Upload,
  History,
  BarChart3,
  ClipboardList,
  Users,
  ShieldCheck,
  Languages,
  LogOut,
  Menu,
  X,
  UserCircle2,
  KeyRound,
  ChevronDown,
} from 'lucide-react';

import {
  api,
  clearAuthSession,
  getStoredToken,
  setUnauthorizedHandler,
} from './api';
import LoginPage from './pages/LoginPage';
import OverviewPage from './pages/OverviewPage';
import ExplorerPage from './pages/ExplorerPage';
import HotspotMapPage from './pages/HotspotMapPage';
import CompareBlocksPage from './pages/CompareBlocksPage';
import RepeatComplaintsPage from './pages/RepeatComplaintsPage';
import RecommendationsPage from './pages/RecommendationsPage';
import InterventionsPage from './pages/InterventionsPage';
import AlertsPage from './pages/AlertsPage';
import UploadDataPage from './pages/UploadDataPage';
import ShadowModePage from './pages/ShadowModePage';
import EvaluationPage from './pages/EvaluationPage';
import AuditLogPage from './pages/AuditLogPage';
import UsersPage from './pages/UsersPage';
import SafetyPage from './pages/SafetyPage';

const NAV_ITEMS = [
  { id: 'overview', icon: LayoutDashboard, key: 'nav.overview', adminOnly: false },
  { id: 'explorer', icon: Layers, key: 'nav.explorer', adminOnly: false },
  { id: 'hotspot', icon: Map, key: 'nav.hotspot', adminOnly: false },
  { id: 'compare', icon: Columns3, key: 'nav.compare', adminOnly: false },
  { id: 'repeats', icon: Repeat, key: 'nav.repeats', adminOnly: false },
  { id: 'recommendations', icon: Lightbulb, key: 'nav.recommendations', adminOnly: false },
  { id: 'interventions', icon: Wrench, key: 'nav.interventions', adminOnly: false },
  { id: 'alerts', icon: Bell, key: 'nav.alerts', adminOnly: false },
  { id: 'upload', icon: Upload, key: 'nav.upload', adminOnly: false },
  { id: 'shadow', icon: History, key: 'nav.shadow', adminOnly: false },
  { id: 'evaluation', icon: BarChart3, key: 'nav.evaluation', adminOnly: false },
  { id: 'audit', icon: ClipboardList, key: 'nav.audit', adminOnly: true },
  { id: 'users', icon: Users, key: 'nav.users', adminOnly: true },
  { id: 'safety', icon: ShieldCheck, key: 'nav.safety', adminOnly: false },
];

export default function App() {
  const { t, i18n } = useTranslation();
  const [user, setUser] = useState(null);
  const [authChecking, setAuthChecking] = useState(() => Boolean(getStoredToken()));
  const [sessionMessage, setSessionMessage] = useState('');
  const [activePage, setActivePage] = useState('overview');
  const [selectedClusterId, setSelectedClusterId] = useState(null);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [activeAlerts, setActiveAlerts] = useState([]);
  const [bellOpen, setBellOpen] = useState(false);
  const [userMenuOpen, setUserMenuOpen] = useState(false);
  const [pwModalOpen, setPwModalOpen] = useState(false);
  const [currPw, setCurrPw] = useState('');
  const [newPw, setNewPw] = useState('');
  const [pwMsg, setPwMsg] = useState({ type: '', text: '' });

  const refreshAlerts = () => {
    if (!getStoredToken()) return;
    api
      .getAlerts()
      .then((res) => setActiveAlerts((res.alerts || []).filter((a) => a.status === 'active')))
      .catch(() => {});
  };

  useEffect(() => {
    setUnauthorizedHandler((msg) => {
      setUser(null);
      setActiveAlerts([]);
      setSessionMessage(msg || 'Session expired. Please log in again.');
      setActivePage('overview');
      window.history.replaceState(null, '', '/');
    });

    const onPopState = () => {
      if (!getStoredToken()) {
        setUser(null);
        setActiveAlerts([]);
      }
    };
    window.addEventListener('popstate', onPopState);

    if (getStoredToken()) {
      api
        .getMe()
        .then((res) => {
          setUser(res.user);
          refreshAlerts();
        })
        .catch(() => {
          clearAuthSession();
          setUser(null);
          setSessionMessage('Session expired. Please log in again.');
        })
        .finally(() => setAuthChecking(false));
    } else {
      setAuthChecking(false);
    }

    return () => window.removeEventListener('popstate', onPopState);
  }, []);

  const handleLoginSuccess = (loggedInUser) => {
    setSessionMessage('');
    setUser(loggedInUser);
    setActivePage('overview');
    window.history.pushState({ authed: true }, '', '/');
    refreshAlerts();
  };

  const handleLogout = async () => {
    try {
      await api.logout();
    } catch {
      // ignore if token already expired
    }
    clearAuthSession();
    setUser(null);
    setActiveAlerts([]);
    setSessionMessage('');
    setActivePage('overview');
    setBellOpen(false);
    setUserMenuOpen(false);
    window.history.replaceState(null, '', '/');
  };

  const handleChangePassword = async (e) => {
    e.preventDefault();
    setPwMsg({ type: '', text: '' });
    try {
      const res = await api.changePassword(currPw, newPw);
      setPwMsg({ type: 'ok', text: res.message || 'Password updated.' });
      setCurrPw('');
      setNewPw('');
    } catch (err) {
      setPwMsg({ type: 'err', text: err.message || 'Failed to update password.' });
    }
  };

  const toggleLanguage = () => {
    i18n.changeLanguage(i18n.language === 'en' ? 'hi' : 'en');
  };

  if (authChecking) {
    return (
      <div className="min-h-screen bg-slate-900 flex items-center justify-center text-slate-200 text-sm">
        Verifying session...
      </div>
    );
  }

  // Strict Login Gate: no sidebar, header, dashboard, or data API calls when unauthenticated
  if (!user) {
    return <LoginPage onLoginSuccess={handleLoginSuccess} sessionMessage={sessionMessage} />;
  }

  const visibleNav = NAV_ITEMS.filter((item) => !item.adminOnly || user.role === 'admin');

  const renderPage = () => {
    if ((activePage === 'audit' || activePage === 'users') && user.role !== 'admin') {
      return (
        <div className="p-6 bg-rose-50 border border-rose-200 rounded-xl text-rose-800 text-sm font-medium">
          Access Denied (403): Only users with the <strong>admin</strong> role can view this page.
        </div>
      );
    }
    switch (activePage) {
      case 'overview':
        return <OverviewPage />;
      case 'explorer':
        return <ExplorerPage initialClusterId={selectedClusterId} />;
      case 'hotspot':
        return <HotspotMapPage />;
      case 'compare':
        return <CompareBlocksPage />;
      case 'repeats':
        return <RepeatComplaintsPage />;
      case 'recommendations':
        return <RecommendationsPage />;
      case 'interventions':
        return <InterventionsPage />;
      case 'alerts':
        return (
          <AlertsPage
            onOpenCluster={(cid) => {
              setSelectedClusterId(cid);
              setActivePage('explorer');
            }}
            onAlertsChanged={refreshAlerts}
          />
        );
      case 'upload':
        return <UploadDataPage />;
      case 'shadow':
        return <ShadowModePage />;
      case 'evaluation':
        return <EvaluationPage />;
      case 'audit':
        return <AuditLogPage />;
      case 'users':
        return <UsersPage />;
      case 'safety':
        return <SafetyPage />;
      default:
        return <OverviewPage />;
    }
  };

  return (
    <div className="min-h-screen flex bg-slate-50">
      {sidebarOpen && (
        <div
          className="fixed inset-0 bg-slate-900/40 z-20 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      <aside
        className={`fixed lg:static inset-y-0 left-0 z-30 w-64 bg-slate-900 text-slate-100 flex flex-col transition-transform duration-200 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
        }`}
      >
        <div className="p-4 border-b border-slate-800 flex items-center justify-between gap-2">
          <div className="flex items-center gap-3 min-w-0">
            <img
              src="/logos/rootfix-logo.svg"
              alt="RootFix"
              className="h-10 w-10 shrink-0 object-contain"
            />
            <div className="min-w-0">
              <div className="text-lg font-extrabold tracking-tight text-white truncate">
                {t('appName')}
              </div>
              <div className="text-[11px] text-slate-400 truncate">{t('tagline')}</div>
            </div>
          </div>
          <button
            className="lg:hidden text-slate-400 hover:text-white shrink-0"
            onClick={() => setSidebarOpen(false)}
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="flex-1 p-3 space-y-1 overflow-y-auto">
          {visibleNav.map((item) => {
            const Icon = item.icon;
            const active = activePage === item.id;
            return (
              <button
                key={item.id}
                onClick={() => {
                  setActivePage(item.id);
                  if (item.id !== 'explorer') setSelectedClusterId(null);
                  setSidebarOpen(false);
                }}
                className={`w-full flex items-center justify-between px-3 py-2.5 rounded-lg text-sm font-medium transition-colors cursor-pointer ${
                  active
                    ? 'bg-blue-600 text-white shadow-sm'
                    : 'text-slate-300 hover:bg-slate-800 hover:text-white'
                }`}
              >
                <span className="flex items-center gap-3 truncate">
                  <Icon className="w-4 h-4 shrink-0" />
                  <span className="truncate">{t(item.key)}</span>
                </span>
                {item.id === 'alerts' && activeAlerts.length > 0 && (
                  <span className="px-1.5 py-0.5 text-[10px] font-bold rounded-full bg-rose-500 text-white">
                    {activeAlerts.length}
                  </span>
                )}
              </button>
            );
          })}
        </nav>

        <div className="p-4 border-t border-slate-800 text-[11px] text-slate-400">
          {t('syntheticBadge')}
        </div>
      </aside>

      <div className="flex-1 flex flex-col min-w-0">
        <header className="bg-white border-b border-slate-200 px-4 sm:px-6 py-3 flex items-center justify-between sticky top-0 z-10 gap-3">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setSidebarOpen(true)}
              className="lg:hidden p-2 rounded-lg text-slate-600 hover:bg-slate-100"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div>
              <h1 className="text-base sm:text-lg font-bold text-slate-900">
                {t(NAV_ITEMS.find((n) => n.id === activePage)?.key || 'nav.overview')}
              </h1>
              <p className="text-xs text-slate-500 hidden sm:block">{t('govPortal')}</p>
            </div>
          </div>

          <div className="flex items-center gap-2.5 relative">
            {/* Alerts Bell */}
            <div className="relative">
              <button
                onClick={() => setBellOpen((o) => !o)}
                className="relative p-2 rounded-lg border border-slate-300 bg-white hover:bg-slate-50 text-slate-700 cursor-pointer"
                aria-label="Alerts"
              >
                <Bell className="w-4 h-4" />
                {activeAlerts.length > 0 && (
                  <span className="absolute -top-1.5 -right-1.5 px-1.5 py-0.5 text-[10px] font-bold rounded-full bg-rose-600 text-white">
                    {activeAlerts.length}
                  </span>
                )}
              </button>

              {bellOpen && (
                <div className="absolute right-0 mt-2 w-80 bg-white border border-slate-200 rounded-xl shadow-xl p-3 z-50 space-y-2">
                  <div className="flex items-center justify-between border-b border-slate-100 pb-2">
                    <span className="text-xs font-bold text-slate-900">
                      Active Alerts ({activeAlerts.length})
                    </span>
                    <button
                      onClick={() => {
                        setBellOpen(false);
                        setActivePage('alerts');
                      }}
                      className="text-xs text-blue-600 font-semibold hover:underline cursor-pointer"
                    >
                      Open Alerts Page
                    </button>
                  </div>
                  {activeAlerts.length === 0 ? (
                    <div className="text-xs text-slate-500 py-2">No active alerts.</div>
                  ) : (
                    <div className="max-h-60 overflow-y-auto space-y-2">
                      {activeAlerts.slice(0, 5).map((a) => (
                        <div
                          key={a.id}
                          onClick={() => {
                            setBellOpen(false);
                            setActivePage('alerts');
                          }}
                          className="p-2 rounded-lg bg-rose-50 hover:bg-rose-100 text-xs cursor-pointer"
                        >
                          <div className="font-bold text-rose-800">
                            {a.block} • {a.category}
                          </div>
                          <div className="text-slate-700">{a.change_summary}</div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>

            <button
              onClick={toggleLanguage}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-300 bg-white hover:bg-slate-50 text-xs font-semibold text-slate-800 cursor-pointer"
            >
              <Languages className="w-4 h-4 text-blue-600" />
              <span className="hidden sm:inline">
                {i18n.language === 'en' ? 'हिंदी में देखें' : 'English'}
              </span>
            </button>

            {/* User Menu */}
            <div className="relative">
              <button
                onClick={() => setUserMenuOpen((o) => !o)}
                className="inline-flex items-center gap-2 px-3 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 text-xs text-slate-800 cursor-pointer"
              >
                <UserCircle2 className="w-4 h-4 text-slate-600" />
                <span className="hidden md:inline font-semibold">{user.full_name}</span>
                <span
                  className={`px-2 py-0.5 rounded-full text-[10px] font-bold uppercase ${
                    user.role === 'admin'
                      ? 'bg-indigo-100 text-indigo-800'
                      : 'bg-emerald-100 text-emerald-800'
                  }`}
                >
                  {user.role}
                </span>
                <ChevronDown className="w-3.5 h-3.5 text-slate-500" />
              </button>

              {userMenuOpen && (
                <div className="absolute right-0 mt-2 w-52 bg-white border border-slate-200 rounded-xl shadow-xl py-1.5 z-50 text-xs">
                  <div className="px-3 py-2 border-b border-slate-100 text-slate-500">
                    Signed in as <strong className="text-slate-800">{user.username}</strong>
                  </div>
                  <button
                    onClick={() => {
                      setUserMenuOpen(false);
                      setPwMsg({ type: '', text: '' });
                      setPwModalOpen(true);
                    }}
                    className="w-full flex items-center gap-2 px-3 py-2 text-left text-slate-700 hover:bg-slate-50 cursor-pointer"
                  >
                    <KeyRound className="w-3.5 h-3.5 text-blue-600" />
                    {t('changePassword')}
                  </button>
                  <button
                    onClick={handleLogout}
                    className="w-full flex items-center gap-2 px-3 py-2 text-left text-rose-700 hover:bg-rose-50 font-semibold cursor-pointer"
                  >
                    <LogOut className="w-3.5 h-3.5" />
                    {t('logout')}
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 max-w-7xl w-full mx-auto">{renderPage()}</main>
      </div>

      {/* Change Password Modal */}
      {pwModalOpen && (
        <div className="fixed inset-0 bg-slate-900/50 z-50 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl shadow-xl max-w-sm w-full p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-bold text-slate-900">{t('changePassword')}</h3>
              <button
                onClick={() => setPwModalOpen(false)}
                className="text-slate-400 hover:text-slate-700 cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            {pwMsg.text && (
              <div
                className={`p-2.5 rounded-lg text-xs ${
                  pwMsg.type === 'ok'
                    ? 'bg-emerald-50 text-emerald-800 border border-emerald-200'
                    : 'bg-rose-50 text-rose-800 border border-rose-200'
                }`}
              >
                {pwMsg.text}
              </div>
            )}
            <form onSubmit={handleChangePassword} className="space-y-3">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  {t('currentPassword')}
                </label>
                <input
                  type="password"
                  value={currPw}
                  onChange={(e) => setCurrPw(e.target.value)}
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
                  required
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  {t('newPassword')}
                </label>
                <input
                  type="password"
                  value={newPw}
                  onChange={(e) => setNewPw(e.target.value)}
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
                  required
                />
              </div>
              <button
                type="submit"
                className="w-full py-2 bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold rounded-lg cursor-pointer"
              >
                Update Password
              </button>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
