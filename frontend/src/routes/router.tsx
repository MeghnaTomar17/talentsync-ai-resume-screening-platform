import type { ReactNode } from 'react';
import { createBrowserRouter, Navigate } from 'react-router-dom';
import { RequireAuth } from '@/components/auth/RequireAuth';
import { AppLayout } from '@/layouts/AppLayout';
import { AuthLayout } from '@/layouts/AuthLayout';
import { PublicLayout } from '@/layouts/PublicLayout';
import { LandingPage } from '@/pages/LandingPage';
import { LoginPage } from '@/pages/auth/LoginPage';
import { RegisterPage } from '@/pages/auth/RegisterPage';
import { ForgotPasswordPage } from '@/pages/auth/ForgotPasswordPage';
import { AccountPage } from '@/pages/app/AccountPage';
import { AnalysisHistoryPage } from '@/pages/app/AnalysisHistoryPage';
import { DashboardPage } from '@/pages/app/DashboardPage';
import { MyResumesPage } from '@/pages/app/MyResumesPage';
import { ResumeUploadPage } from '@/pages/app/ResumeUploadPage';
import { ResumeAnalysisPage } from '@/pages/app/ResumeAnalysisPage';
import { ResumeCoachPage } from '@/pages/app/ResumeCoachPage';
import { CareerRoadmapPage } from '@/pages/app/CareerRoadmapPage';
import { CandidateRankingPage } from '@/pages/app/CandidateRankingPage';
import { JobMatchesPage } from '@/pages/app/JobMatchesPage';
import { SkillGapsPage } from '@/pages/app/SkillGapsPage';
import { AnalysisComparePage } from '@/pages/app/AnalysisComparePage';

const candidate = (element: ReactNode) => <RequireAuth role="candidate">{element}</RequireAuth>;
const recruiter = (element: ReactNode) => <RequireAuth role="recruiter">{element}</RequireAuth>;

export const router = createBrowserRouter([
  {
    element: <PublicLayout />,
    children: [{ path: '/', element: <LandingPage /> }],
  },
  {
    path: '/auth',
    element: <AuthLayout />,
    children: [
      { index: true, element: <Navigate to="/auth/login" replace /> },
      { path: 'login', element: <LoginPage /> },
      { path: 'register', element: <RegisterPage /> },
      { path: 'forgot-password', element: <ForgotPasswordPage /> },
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
      { path: 'ranking', element: recruiter(<CandidateRankingPage />) },
      { path: 'account', element: <AccountPage /> },
    ],
  },
]);
