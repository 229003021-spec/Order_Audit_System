import axios from 'axios';

export function normalizeApiUrl(raw: string): string {
  const clean = raw.trim().replace(/\/+$/, '');
  if (!clean) return '';
  return clean.endsWith('/api/v1') ? clean : `${clean}/api/v1`;
}

export function getApiBaseUrl(): string {
  const override = localStorage.getItem('ff_api_url');
  if (override && override.trim()) return normalizeApiUrl(override);
  return import.meta.env.VITE_API_URL || 'http://localhost:8000/api/v1';
}

export const api = axios.create({
  baseURL: getApiBaseUrl(),
  timeout: 12000,
  headers: { 'Content-Type': 'application/json' },
});

api.interceptors.request.use((config) => {
  config.baseURL = getApiBaseUrl();
  const token = localStorage.getItem('ff_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (res) => res,
  (error) => {
    const isHashRouter = import.meta.env.VITE_HASH_ROUTER === 'true';
    const onLogin = window.location.pathname.includes('/login') || window.location.hash.includes('/login');
    if (error.response?.status === 401 && !onLogin) {
      localStorage.removeItem('ff_token');
      localStorage.removeItem('ff_user');
      if (isHashRouter) {
        window.location.hash = '#/login';
      } else {
        window.location.href = '/login';
      }
    }
    return Promise.reject(error);
  }
);

export function getApiErrorMessage(err: unknown): string {
  if (axios.isAxiosError(err)) {
    if (err.code === 'ECONNABORTED' || !err.response) {
      return `Cannot reach backend server at ${getApiBaseUrl()}. Make sure the FastAPI backend is running.`;
    }
    return err.response?.data?.detail || err.message || 'Request failed';
  }
  if (err instanceof Error) return err.message;
  return 'Unexpected error';
}
