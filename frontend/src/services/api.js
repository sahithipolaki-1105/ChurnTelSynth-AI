/**
 * ChurnTelSynth AI - API Client
 */

const API_BASE = '/api';

export async function fetchHealth() {
  const res = await fetch(`${API_BASE}/health`);
  if (!res.ok) throw new Error('Health check failed');
  return res.json();
}

export async function fetchScenarios() {
  const res = await fetch(`${API_BASE}/scenarios`);
  if (!res.ok) throw new Error('Failed to fetch scenarios');
  return res.json();
}

export async function generateDataset(params) {
  const res = await fetch(`${API_BASE}/generate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(params),
  });
  if (!res.ok) {
    const errorData = await res.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Dataset generation failed');
  }
  return res.json();
}

export async function generateDatasetFromChat(params) {
  const res = await fetch(`${API_BASE}/generate/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(params),
  });
  if (!res.ok) {
    const errorData = await res.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Natural language dataset generation failed');
  }
  return res.json();
}

export async function fetchDatasetSummary() {
  const res = await fetch(`${API_BASE}/dataset/summary`);
  if (!res.ok) throw new Error('Failed to fetch dataset summary');
  return res.json();
}

export async function fetchDatasetPreview(params = {}) {
  const query = new URLSearchParams();
  if (params.page) query.set('page', params.page);
  if (params.pageSize) query.set('page_size', params.pageSize);
  if (params.search) query.set('search', params.search);
  if (params.churnFilter) query.set('churn_filter', params.churnFilter);
  if (params.planFilter) query.set('plan_filter', params.planFilter);
  if (params.contractFilter) query.set('contract_filter', params.contractFilter);
  if (params.sortBy) query.set('sort_by', params.sortBy);
  if (params.sortAsc !== undefined) query.set('sort_asc', params.sortAsc);

  const res = await fetch(`${API_BASE}/dataset/preview?${query.toString()}`);
  if (!res.ok) throw new Error('Failed to fetch preview');
  return res.json();
}

export function getExportCsvUrl() {
  return `${API_BASE}/dataset/export/csv`;
}

export function getExportExcelUrl() {
  return `${API_BASE}/dataset/export/excel`;
}

export async function downloadDatasetCsv(recordCount = 1000) {
  const res = await fetch(`${API_BASE}/dataset/export/csv`);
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

export async function downloadDatasetExcel(recordCount = 1000) {
  const res = await fetch(`${API_BASE}/dataset/export/excel`);
  if (!res.ok) throw new Error('Failed to export Excel');
  const blob = await res.blob();
  const url = window.URL.createObjectURL(new Blob([blob], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' }));
  const link = document.createElement('a');
  link.href = url;
  link.setAttribute('download', `churn_synthetic_data_${recordCount}_records.xlsx`);
  document.body.appendChild(link);
  link.click();
  link.parentNode.removeChild(link);
  window.URL.revokeObjectURL(url);
}

export async function fetchModelsList() {
  const res = await fetch(`${API_BASE}/models/list`);
  if (!res.ok) throw new Error('Failed to fetch models list');
  return res.json();
}

export async function trainModel(params) {
  const res = await fetch(`${API_BASE}/models/train`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(params),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Model training failed');
  }
  return res.json();
}
