/**
 * ChurnTelSynth AI - API Client
 * All authenticated requests include HttpOnly cookies via credentials: 'include'
 * and dispatch an unauthorized event on HTTP 401 so the UI redirects to login.
 */

const API_BASE = '/api';

export const UNAUTHORIZED_EVENT = 'churntelsynth:unauthorized';

function notifyUnauthorized() {
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent(UNAUTHORIZED_EVENT));
  }
}

function extractErrorMessage(errorData, fallback) {
  if (!errorData || !errorData.detail) return fallback;
  if (typeof errorData.detail === 'string') return errorData.detail;
  if (Array.isArray(errorData.detail) && errorData.detail.length > 0) {
    return errorData.detail
      .map((item) => {
        const msg = item?.msg || 'Invalid input';
        return msg.replace(/^Value error,\s*/i, '');
      })
      .join(' ');
  }
  return fallback;
}

async function apiFetch(path, options = {}, { emitUnauthorized = true } = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    credentials: 'include',
    cache: 'no-store',
    ...options,
  });
  if (res.status === 401 && emitUnauthorized) {
    notifyUnauthorized();
  }
  return res;
}

export async function registerUser({ full_name, email, password }) {
  const res = await apiFetch(
    '/auth/register',
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ full_name, email, password }),
    },
    { emitUnauthorized: false }
  );
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(extractErrorMessage(data, 'Registration failed'));
  }
  return data;
}

export async function loginUser({ email, password }) {
  const res = await apiFetch(
    '/auth/login',
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password }),
    },
    { emitUnauthorized: false }
  );
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(extractErrorMessage(data, 'Login failed'));
  }
  return data;
}

export async function logoutUser() {
  const res = await apiFetch(
    '/auth/logout',
    { method: 'POST' },
    { emitUnauthorized: false }
  );
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(extractErrorMessage(data, 'Logout failed'));
  }
  return data;
}

export async function fetchCurrentUser() {
  const res = await apiFetch('/auth/me', { method: 'GET' }, { emitUnauthorized: false });
  if (res.status === 401) {
    return null;
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(extractErrorMessage(data, 'Failed to restore session'));
  }
  return data.user || null;
}

export async function fetchHealth() {
  const res = await apiFetch('/health', { method: 'GET' }, { emitUnauthorized: false });
  if (!res.ok) throw new Error('Health check failed');
  return res.json();
}

export async function fetchScenarios() {
  const res = await apiFetch('/scenarios');
  if (!res.ok) throw new Error('Failed to fetch scenarios');
  return res.json();
}

export async function fetchUserDatasets() {
  const res = await apiFetch('/datasets');
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(extractErrorMessage(data, 'Failed to fetch dataset history'));
  }
  return data;
}

export async function generateDataset(params) {
  const res = await apiFetch('/generate', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(params),
  });
  if (!res.ok) {
    const errorData = await res.json().catch(() => ({}));
    throw new Error(extractErrorMessage(errorData, 'Dataset generation failed'));
  }
  return res.json();
}

export async function generateDatasetFromChat(params) {
  const res = await apiFetch('/generate/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(params),
  });
  if (!res.ok) {
    const errorData = await res.json().catch(() => ({}));
    throw new Error(extractErrorMessage(errorData, 'Natural language dataset generation failed'));
  }
  return res.json();
}

export async function fetchDatasetSummary(datasetId = null) {
  const query = datasetId ? `?dataset_id=${encodeURIComponent(datasetId)}` : '';
  const res = await apiFetch(`/dataset/summary${query}`);
  if (!res.ok) {
    const errData = await res.json().catch(() => ({}));
    const err = new Error(extractErrorMessage(errData, 'Failed to fetch dataset summary'));
    err.status = res.status;
    throw err;
  }
  return res.json();
}

export async function fetchDatasetPreview(params = {}) {
  const query = new URLSearchParams();
  if (params.datasetId) query.set('dataset_id', params.datasetId);
  if (params.page) query.set('page', params.page);
  if (params.pageSize) query.set('page_size', params.pageSize);
  if (params.search) query.set('search', params.search);
  if (params.churnFilter) query.set('churn_filter', params.churnFilter);
  if (params.planFilter) query.set('plan_filter', params.planFilter);
  if (params.contractFilter) query.set('contract_filter', params.contractFilter);
  if (params.sortBy) query.set('sort_by', params.sortBy);
  if (params.sortAsc !== undefined) query.set('sort_asc', params.sortAsc);

  const res = await apiFetch(`/dataset/preview?${query.toString()}`);
  if (!res.ok) {
    const errData = await res.json().catch(() => ({}));
    const err = new Error(extractErrorMessage(errData, 'Failed to fetch preview'));
    err.status = res.status;
    throw err;
  }
  return res.json();
}

export function getExportCsvUrl(datasetId = null) {
  return datasetId
    ? `${API_BASE}/dataset/export/csv?dataset_id=${encodeURIComponent(datasetId)}`
    : `${API_BASE}/dataset/export/csv`;
}

export function getExportExcelUrl(datasetId = null) {
  return datasetId
    ? `${API_BASE}/dataset/export/excel?dataset_id=${encodeURIComponent(datasetId)}`
    : `${API_BASE}/dataset/export/excel`;
}

export async function downloadDatasetCsv(recordCount = 1000, datasetId = null) {
  const query = datasetId ? `?dataset_id=${encodeURIComponent(datasetId)}` : '';
  const res = await apiFetch(`/dataset/export/csv${query}`);
  if (!res.ok) throw new Error('Failed to export CSV');
  const blob = await res.blob();
  const url = window.URL.createObjectURL(new Blob([blob], { type: 'text/csv;charset=utf-8;' }));
  const link = document.createElement('a');
  link.href = url;
  link.setAttribute('download', `churn_synthetic_data_${recordCount}_records.csv`);
  document.body.appendChild(link);
  link.click();
  link.parentNode.removeChild(link);
  window.URL.revokeObjectURL(url);
}

export async function downloadDatasetExcel(recordCount = 1000, datasetId = null) {
  const query = datasetId ? `?dataset_id=${encodeURIComponent(datasetId)}` : '';
  const res = await apiFetch(`/dataset/export/excel${query}`);
  if (!res.ok) throw new Error('Failed to export Excel');
  const blob = await res.blob();
  const url = window.URL.createObjectURL(
    new Blob([blob], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' })
  );
  const link = document.createElement('a');
  link.href = url;
  link.setAttribute('download', `churn_synthetic_data_${recordCount}_records.xlsx`);
  document.body.appendChild(link);
  link.click();
  link.parentNode.removeChild(link);
  window.URL.revokeObjectURL(url);
}

export async function fetchModelsList() {
  const res = await apiFetch('/models/list');
  if (!res.ok) throw new Error('Failed to fetch models list');
  return res.json();
}

export async function fetchModelHistory(datasetId = null) {
  const query = datasetId ? `?dataset_id=${encodeURIComponent(datasetId)}` : '';
  const res = await apiFetch(`/models/history${query}`);
  if (!res.ok) {
    const errData = await res.json().catch(() => ({}));
    throw new Error(extractErrorMessage(errData, 'Failed to fetch model evaluation history'));
  }
  return res.json();
}

export async function trainModel(params) {
  const res = await apiFetch('/models/train', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(params),
  });
  if (!res.ok) {
    const errData = await res.json().catch(() => ({}));
    const err = new Error(extractErrorMessage(errData, 'Model training failed'));
    err.status = res.status;
    throw err;
  }
  return res.json();
}
