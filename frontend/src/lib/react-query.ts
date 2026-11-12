/**
 * React Query Configuration
 * Configured for data fetching and caching
 */

import { QueryClient } from '@tanstack/react-query';

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 5 * 60 * 1000, // 5 minutes
      gcTime: 10 * 60 * 1000, // 10 minutes (formerly cacheTime)
      // Retry once, but never for client errors such as 401/403/404
      retry: (failureCount, error) => {
        const status = (error as unknown as { status?: number })?.status;
        return failureCount < 1 && !(status !== undefined && status < 500);
      },
      refetchOnWindowFocus: false,
    },
    mutations: {
      // Never repeat a POST/PUT/DELETE automatically (duplicate uploads, double deletes)
      retry: 0,
    },
  },
});
