const API_BASE = (import.meta.env.VITE_API_URL || '').replace(/\/+$/, '');

const TOKEN_KEY = 'rootfix_token';
const USER_KEY = 'rootfix_user';

let onUnauthorizedHandler = null;

export function setUnauthorizedHandler(fn) {
  onUnauthorizedHandler = fn;
}

export function getStoredToken() {
  return sessionStorage.getItem(TOKEN_KEY);
}

export function getStoredUser() {
  const raw = sessionStorage.getItem(USER_KEY);
  try {
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function setAuthSession(token, user) {
  sessionStorage.setItem(TOKEN_KEY, token);
  sessionStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function clearAuthSession() {
  sessionStorage.removeItem(TOKEN_KEY);
  sessionStorage.removeItem(USER_KEY);
}

async function request(path, options = {}) {
  const token = getStoredToken();
  const headers = {
    'Content-Type': 'application/json',
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(options.headers || {}),
  };

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (res.status === 401 && !path.startsWith('/auth/login')) {
    clearAuthSession();
    if (onUnauthorizedHandler) {
      onUnauthorizedHandler('Session expired or unauthorized. Please sign in again.');
    }
    throw new Error('Session expired. Please log in again.');
  }

  if (!res.ok) {
    let msg = `API error ${res.status}`;
    try {
      const data = await res.json();
      if (data?.detail) msg = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail);
    } catch {
      const txt = await res.text();
      if (txt) msg = txt;
    }
    throw new Error(msg);
  }
  return res.json();
}

export const api = {
  login: (username, password) =>
    request('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    }),
  signup: (username, full_name, password) =>
    request('/auth/signup', {
      method: 'POST',
      body: JSON.stringify({ username, full_name, password }),
    }),
  changePassword: (current_password, new_password) =>
    request('/auth/change-password', {
      method: 'POST',
      body: JSON.stringify({ current_password, new_password }),
    }),
  getMe: () => request('/auth/me'),
  logout: () => request('/auth/logout', { method: 'POST' }),
  getUsers: () => request('/api/users'),
  createUser: (payload) =>
    request('/api/users', { method: 'POST', body: JSON.stringify(payload) }),
  approveUser: (userId) => request(`/api/users/${userId}/approve`, { method: 'POST' }),
  rejectUser: (userId) => request(`/api/users/${userId}/reject`, { method: 'POST' }),
  updateUserRole: (userId, role) =>
    request(`/api/users/${userId}/role`, { method: 'POST', body: JSON.stringify({ role }) }),
  resetUserPassword: (userId) =>
    request(`/api/users/${userId}/reset-password`, { method: 'POST' }),
  getOverview: () => request('/api/overview'),
  getPrivacyDemo: () => request('/api/privacy/demo'),
  redactText: (text) => request('/api/privacy/redact', { method: 'POST', body: JSON.stringify({ text }) }),
  getClusters: (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return request(`/api/clusters${qs ? `?${qs}` : ''}`);
  },
  getClusterComplaints: (id) => request(`/api/clusters/${id}/complaints`),
  getRepeats: () => request('/api/repeats'),
  getHotspots: () => request('/api/hotspots'),
  getRecommendations: () => request('/api/recommendations'),
  submitFeedback: (recId, decision, officerNote = '', rejectionReason = '') =>
    request(`/api/recommendations/${recId}/feedback`, {
      method: 'POST',
      body: JSON.stringify({
        decision,
        officer_note: officerNote,
        rejection_reason: rejectionReason,
      }),
    }),
  getInterventions: () => request('/api/interventions'),
  createIntervention: (payload) =>
    request('/api/interventions', { method: 'POST', body: JSON.stringify(payload) }),
  getAuditLog: () => request('/api/audit-log'),
  getShadowMode: () => request('/api/shadow-mode'),
  getEvaluation: () => request('/api/evaluation'),
  getAlerts: () => request('/api/alerts'),
  updateAlertStatus: (alertId, status) =>
    request(`/api/alerts/${alertId}/status`, {
      method: 'POST',
      body: JSON.stringify({ status }),
    }),
  compareBlocks: (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return request(`/api/blocks/compare${qs ? `?${qs}` : ''}`);
  },
  submitVoiceComplaint: (payload) =>
    request('/api/complaints/voice', { method: 'POST', body: JSON.stringify(payload) }),
  uploadCsv: async (file) => {
    const token = getStoredToken();
    const form = new FormData();
    form.append('file', file);
    const res = await fetch(`${API_BASE}/api/complaints/upload-csv`, {
      method: 'POST',
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      body: form,
    });
    if (res.status === 401) {
      clearAuthSession();
      if (onUnauthorizedHandler) onUnauthorizedHandler('Session expired. Please sign in again.');
      throw new Error('Session expired.');
    }
    const data = await res.json();
    if (!res.ok) throw new Error(data?.detail || `Upload failed (${res.status})`);
    return data;
  },
  downloadFile: async (path, filename) => {
    const token = getStoredToken();
    const res = await fetch(`${API_BASE}${path}`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) throw new Error(`Download failed (${res.status})`);
    const blob = await res.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
  },
};
