import { describe, expect, it } from 'vitest';
import type { AxiosAdapter } from 'axios';
import { ApiError, apiClient, unwrapResponse } from '@/api/client';

function adapterReturning(status: number, data: unknown): AxiosAdapter {
  return async (config) => {
    const response = { data, status, statusText: '', headers: {}, config };
    if (status >= 400) {
      const error = Object.assign(new Error(`Request failed with status code ${status}`), { response, config, isAxiosError: true });
      throw error;
    }
    return response;
  };
}

describe('API client', () => {
  it('sends the CSRF header and cookies with every request', () => {
    expect(apiClient.defaults.withCredentials).toBe(true);
    expect(apiClient.defaults.headers['X-Requested-With']).toBe('XMLHttpRequest');
  });

  it('turns an error envelope into an ApiError with code and status', async () => {
    const request = apiClient.get('/x', {
      adapter: adapterReturning(403, { success: false, message: 'Consent needed', error_code: 'consent_required', data: null }),
    });
    await expect(request).rejects.toMatchObject({ name: 'ApiError', message: 'Consent needed', code: 'consent_required', status: 403 });
  });

  it('unwraps a success envelope and rejects success=false', async () => {
    const ok = await unwrapResponse(Promise.resolve({ data: { success: true, message: '', data: { id: 1 }, timestamp: '', processing_time: 0 } }));
    expect(ok).toEqual({ id: 1 });
    await expect(
      unwrapResponse(Promise.resolve({ data: { success: false, message: 'nope', data: null, timestamp: '', processing_time: 0 } }))
    ).rejects.toBeInstanceOf(ApiError);
  });
});
