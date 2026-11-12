import { useQuery, useQueryClient } from '@tanstack/react-query';
import { getCurrentUser, logout as logoutRequest } from '@/services/authService';
import type { User } from '@/types/api';

export const ME_KEY = ['auth', 'me'];

/** Current user from the server session (null when signed out). */
export function useAuth() {
  const queryClient = useQueryClient();
  const query = useQuery({ queryKey: ME_KEY, queryFn: getCurrentUser, retry: false, staleTime: 60_000 });

  async function signOut() {
    try {
      await logoutRequest();
    } finally {
      // Remove every cached resume, analysis and consent from memory
      queryClient.clear();
      queryClient.setQueryData(ME_KEY, null);
    }
  }

  function setUser(user: User | null) {
    queryClient.clear();
    queryClient.setQueryData(ME_KEY, user);
  }

  return { user: query.data ?? null, isLoading: query.isLoading, isError: query.isError, signOut, setUser };
}
