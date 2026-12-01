import { lazy, Suspense } from 'react';

const LandingPage = lazy(() => import('@/pages/LandingPage').then(({ LandingPage: page }) => ({ default: page })));

export function LandingRoute() {
  return (
    <Suspense fallback={<div className="brand-loader"><img src="/brand/talentsync-orbital-mark.png" alt="Loading TalentSync AI" /></div>}>
      <LandingPage />
    </Suspense>
  );
}
