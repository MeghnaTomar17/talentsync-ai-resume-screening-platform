import { API_BASE_URL, ApiError, apiClient, unwrapResponse } from '@/api/client';
import type { ProfileUpdate, RegisterRequest, Role, User } from '@/types/api';
import { saveBlob } from '@/utils/download';

/** The signed-in user, or null when there is no valid session. */
export async function getCurrentUser(): Promise<User | null> {
  try {
    return await unwrapResponse<User>(apiClient.get('/auth/me'));
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) return null;
    throw error;
  }
}

export function login(email: string, password: string): Promise<User> {
  return unwrapResponse<User>(apiClient.post('/auth/login', { email, password }));
}

export function register(payload: RegisterRequest): Promise<User> {
  return unwrapResponse<User>(apiClient.post('/auth/register', payload));
}

export function logout(): Promise<null> {
  return unwrapResponse<null>(apiClient.post('/auth/logout'));
}

export function logoutEverywhere(): Promise<null> {
  return unwrapResponse<null>(apiClient.post('/auth/logout_all'));
}

export function deleteAccount(password: string): Promise<null> {
  return unwrapResponse<null>(apiClient.delete('/auth/me', { data: { password } }));
}

export function updateProfile(payload: ProfileUpdate): Promise<User> {
  return unwrapResponse<User>(apiClient.patch('/auth/me', payload));
}

export function changePassword(currentPassword: string, newPassword: string): Promise<null> {
  return unwrapResponse<null>(
    apiClient.post('/auth/password', { current_password: currentPassword, new_password: newPassword })
  );
}

export async function googleAuthEnabled(): Promise<boolean> {
  const result = await unwrapResponse<{ enabled: boolean }>(apiClient.get('/auth/google/status'));
  return result.enabled;
}

export function beginGoogleSignIn(): void {
  window.location.assign(`${API_BASE_URL.replace(/\/$/, '')}/auth/google/start`);
}

export function completeGoogleOnboarding(payload: {
  role: Role; display_name?: string; organization?: string;
}): Promise<User> {
  return unwrapResponse<User>(apiClient.post('/auth/google/complete', payload));
}

export async function beginGoogleLink(currentPassword: string): Promise<void> {
  const result = await unwrapResponse<{ authorization_url: string }>(
    apiClient.post('/auth/google/link/start', { current_password: currentPassword })
  );
  window.location.assign(result.authorization_url);
}

/** Download a JSON copy of the account's data. */
export async function exportMyData(): Promise<void> {
  const response = await apiClient.get('/auth/me/export', { responseType: 'blob' });
  saveBlob(response.data as Blob, 'talentsync-my-data.json');
}
