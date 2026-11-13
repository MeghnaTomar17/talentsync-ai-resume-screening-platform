import type { ReactElement } from 'react';
import { render } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { ToastProvider } from '@/components/feedback/Toast';
import { ME_KEY } from '@/hooks/useAuth';
import type { User } from '@/types/api';

export const candidateUser: User = {
  id: 'u-candidate', email: 'asha@example.com', display_name: 'Asha Rao', role: 'candidate', created_at: '2026-11-12T10:00:00Z',
};
export const recruiterUser: User = {
  id: 'u-recruiter', email: 'ravi@example.com', display_name: 'Ravi Hiring', role: 'recruiter',
  organization: 'Acme', created_at: '2026-11-12T10:00:00Z',
};

/**
 * Render inside the same providers as the app. `user` pre-seeds the
 * session query (undefined = let the mocked service answer; null = signed out).
 */
export function renderWithProviders(
  ui: ReactElement,
  { route = '/', path = '*', user }: { route?: string; path?: string; user?: User | null } = {}
) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: 0 } } });
  if (user !== undefined) client.setQueryData(ME_KEY, user);
  const result = render(
    <QueryClientProvider client={client}>
      <ToastProvider>
        <MemoryRouter initialEntries={[route]}>
          <Routes>
            <Route element={ui} path={path} />
            <Route element={<p>Login page</p>} path="/auth/login" />
          </Routes>
        </MemoryRouter>
      </ToastProvider>
    </QueryClientProvider>
  );
  return { ...result, client };
}
