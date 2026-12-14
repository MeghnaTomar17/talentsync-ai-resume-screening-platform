import type { ReactNode } from 'react';
import { createBrowserRouter, Navigate } from 'react-router-dom';
import { RequireAuth } from '@/components/auth/RequireAuth';
import { AppLayout } from '@/layouts/AppLayout';
import { AuthLayout } from '@/layouts/AuthLayout';
import { PublicLayout } from '@/layouts/PublicLayout';
import { LandingRoute } from '@/routes/LandingRoute';
import { PrivacyNoticePage } from '@/pages/PrivacyNoticePage';
import { LoginPage } from '@/pages/auth/LoginPage';
import { RegisterPage } from '@/pages/auth/RegisterPage';
import { ForgotPasswordPage } from '@/pages/auth/ForgotPasswordPage';
import { GoogleOAuthCallbackPage } from '@/pages/auth/GoogleOAuthCallbackPage';
import { GoogleOnboardingPage } from '@/pages/auth/GoogleOnboardingPage';
import {
  AccountPage,
  AnalysisHistoryPage,
  DashboardPage,
  MyResumesPage,
  ResumeUploadPage,
  ResumeAnalysisPage,
  ResumeCoachPage,
  CareerRoadmapPage,
  JobsPage,
  JobFormPage,
  JobDetailPage,
  CandidateDetailPage,
  CandidateComparePage,
  ScreeningHistoryPage,
  JobMatchesPage,
  SkillGapsPage,
  AnalysisComparePage,
} from '@/routes/lazyPages';

const candidate = (element: ReactNode) => <RequireAuth role="candidate">{element}</RequireAuth>;
const recruiter = (element: ReactNode) => <RequireAuth role="recruiter">{element}</RequireAuth>;

export const router = createBrowserRouter([
  {
    element: <PublicLayout />,
    children: [
      { path: '/', element: <LandingRoute /> },
      { path: '/privacy', element: <PrivacyNoticePage /> },
    ],
  },
  {
    path: '/auth',
    element: <AuthLayout />,
    children: [
      { index: true, element: <Navigate to="/auth/login" replace /> },
      { path: 'login', element: <LoginPage /> },
      { path: 'register', element: <RegisterPage /> },
      { path: 'forgot-password', element: <ForgotPasswordPage /> },
      { path: 'google/callback', element: <GoogleOAuthCallbackPage /> },
      { path: 'google/onboarding', element: <GoogleOnboardingPage /> },
    ],
  },
  {
    path: '/app',
    element: (
      <RequireAuth>
        <AppLayout />
      </RequireAuth>
    ),
    children: [
      { index: true, element: <DashboardPage /> },
      { path: 'upload', element: candidate(<ResumeUploadPage />) },
      { path: 'resumes', element: candidate(<MyResumesPage />) },
      { path: 'history', element: candidate(<AnalysisHistoryPage />) },
      { path: 'analysis', element: candidate(<ResumeAnalysisPage />) },
      { path: 'analysis/:analysisId', element: candidate(<ResumeAnalysisPage />) },
      { path: 'job-matches', element: candidate(<JobMatchesPage />) },
      { path: 'skill-gaps', element: candidate(<SkillGapsPage />) },
      { path: 'compare', element: candidate(<AnalysisComparePage />) },
      { path: 'coach', element: candidate(<ResumeCoachPage />) },
      { path: 'roadmap', element: candidate(<CareerRoadmapPage />) },
      // The unsaved one-off ranking page was replaced by job-based screening
      { path: 'ranking', element: <Navigate replace to="/app/jobs" /> },
      { path: 'jobs', element: recruiter(<JobsPage />) },
      { path: 'jobs/new', element: recruiter(<JobFormPage />) },
      { path: 'jobs/:jobId', element: recruiter(<JobDetailPage />) },
      { path: 'jobs/:jobId/edit', element: recruiter(<JobFormPage />) },
      { path: 'jobs/:jobId/candidates/:candidateId', element: recruiter(<CandidateDetailPage />) },
      { path: 'jobs/:jobId/compare', element: recruiter(<CandidateComparePage />) },
      { path: 'screenings', element: recruiter(<ScreeningHistoryPage />) },
      { path: 'account', element: <AccountPage /> },
    ],
  },
]);
