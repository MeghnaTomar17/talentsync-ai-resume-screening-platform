/**
 * Workspace pages, loaded on demand: the first download stays small and the
 * chart library is only fetched by the pages that draw charts.
 * AppLayout renders them inside <Suspense>.
 */
import { lazy } from 'react';

export const AccountPage = lazy(() => import('@/pages/app/AccountPage').then((m) => ({ default: m.AccountPage })));
export const AnalysisHistoryPage = lazy(() => import('@/pages/app/AnalysisHistoryPage').then((m) => ({ default: m.AnalysisHistoryPage })));
export const DashboardPage = lazy(() => import('@/pages/app/DashboardPage').then((m) => ({ default: m.DashboardPage })));
export const MyResumesPage = lazy(() => import('@/pages/app/MyResumesPage').then((m) => ({ default: m.MyResumesPage })));
export const ResumeUploadPage = lazy(() => import('@/pages/app/ResumeUploadPage').then((m) => ({ default: m.ResumeUploadPage })));
export const ResumeAnalysisPage = lazy(() => import('@/pages/app/ResumeAnalysisPage').then((m) => ({ default: m.ResumeAnalysisPage })));
export const ResumeCoachPage = lazy(() => import('@/pages/app/ResumeCoachPage').then((m) => ({ default: m.ResumeCoachPage })));
export const CareerRoadmapPage = lazy(() => import('@/pages/app/CareerRoadmapPage').then((m) => ({ default: m.CareerRoadmapPage })));
export const JobsPage = lazy(() => import('@/pages/app/recruiter/JobsPage').then((m) => ({ default: m.JobsPage })));
export const JobFormPage = lazy(() => import('@/pages/app/recruiter/JobFormPage').then((m) => ({ default: m.JobFormPage })));
export const JobDetailPage = lazy(() => import('@/pages/app/recruiter/JobDetailPage').then((m) => ({ default: m.JobDetailPage })));
export const CandidateDetailPage = lazy(() => import('@/pages/app/recruiter/CandidateDetailPage').then((m) => ({ default: m.CandidateDetailPage })));
export const CandidateComparePage = lazy(() => import('@/pages/app/recruiter/CandidateComparePage').then((m) => ({ default: m.CandidateComparePage })));
export const ScreeningHistoryPage = lazy(() => import('@/pages/app/recruiter/ScreeningHistoryPage').then((m) => ({ default: m.ScreeningHistoryPage })));
export const JobMatchesPage = lazy(() => import('@/pages/app/JobMatchesPage').then((m) => ({ default: m.JobMatchesPage })));
export const SkillGapsPage = lazy(() => import('@/pages/app/SkillGapsPage').then((m) => ({ default: m.SkillGapsPage })));
export const AnalysisComparePage = lazy(() => import('@/pages/app/AnalysisComparePage').then((m) => ({ default: m.AnalysisComparePage })));
