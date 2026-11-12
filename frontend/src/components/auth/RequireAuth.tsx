import type { ReactNode } from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { EmptyState } from '@/components/ui/Card';
import { Skeleton } from '@/components/ui/Skeleton';
import { useAuth } from '@/hooks/useAuth';
import type { Role } from '@/types/api';

/**
 * Shows children only to a signed-in user (optionally of one role).
 * This is a convenience for navigation; the API enforces every permission.
 */
export function RequireAuth({ children, role }: { children: ReactNode; role?: Role }) {
  const { user, isLoading, isError } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return (
      <div className="page-stack" aria-busy="true">
        <Skeleton className="skeleton-heading" />
        <Skeleton className="skeleton-card" />
      </div>
    );
  }
  if (isError) {
    return <EmptyState title="Cannot reach TalentSync" description="The API is not responding. Check that the backend is running, then reload." />;
  }
  if (!user) {
    return <Navigate replace to={`/auth/login?next=${encodeURIComponent(location.pathname + location.search)}`} />;
  }
  if (role && user.role !== role) {
    return (
      <EmptyState
        title="Not available for your account"
        description={role === 'recruiter' ? 'This page is for recruiter accounts.' : 'This page is for candidate accounts.'}
      />
    );
  }
  return <>{children}</>;
}
