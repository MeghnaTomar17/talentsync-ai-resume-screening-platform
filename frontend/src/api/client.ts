import axios from 'axios';
import type { ApiResponse } from '@/types/api';

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 90000,
});

apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem('auth_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Show the backend's error message (e.g. "resume_text must not be empty")
// instead of Axios' generic "Request failed with status code 400".
apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    const message = error?.response?.data?.message;
    const code = error?.response?.data?.error_code;
    const status = error?.response?.status;
    return Promise.reject(message ? new ApiError(message, code, status) : error);
  }
);

/** Error carrying the backend's stable error_code (e.g. "pdf_no_text"). */
export class ApiError extends Error {
  code?: string | null;
  status?: number;
  constructor(message: string, code?: string | null, status?: number) {
    super(message);
    this.name = 'ApiError';
    this.code = code;
    this.status = status;
  }
}

export async function unwrapResponse<T>(
  request: Promise<{ data: ApiResponse<T> }>
): Promise<T> {
  const response = await request;
  if (!response.data.success) {
    throw new ApiError(response.data.message || 'Request failed', response.data.error_code);
  }
  return response.data.data;
}
