import { apiClient, unwrapResponse } from '@/api/client';
import { saveBlob } from '@/utils/download';
import type {
  Analysis,
  AnalysisComparison,
  AnalysisSummary,
  CareerRoadmapData,
  ConsentPurpose,
  ConsentRecord,
  ExperienceLevel,
  ConsentState,
  Resume,
  ResumeFeedbackData,
  ResumeVersionDetail,
} from '@/types/api';

function pdfForm(file: File) {
  const formData = new FormData();
  formData.append('file', file);
  return formData;
}

// ---------------- Resume library ----------------

export function createResume(file: File, onProgress?: (percent: number) => void): Promise<Resume> {
  return unwrapResponse<Resume>(
    apiClient.post('/resumes', pdfForm(file), {
      params: { enable_ocr: true },
      headers: { 'Content-Type': 'multipart/form-data' },
      onUploadProgress: (event) => {
        if (onProgress && event.total) onProgress(Math.round((event.loaded / event.total) * 100));
      },
    })
  );
}

export function uploadResumeVersion(resumeId: string, file: File): Promise<Resume> {
  return unwrapResponse<Resume>(
    apiClient.post(`/resumes/${resumeId}/versions`, pdfForm(file), {
      params: { enable_ocr: true },
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  );
}

export function listResumes(): Promise<Resume[]> {
  return unwrapResponse<Resume[]>(apiClient.get('/resumes'));
}

export function getResumeVersion(resumeId: string, version: number): Promise<ResumeVersionDetail> {
  return unwrapResponse<ResumeVersionDetail>(apiClient.get(`/resumes/${resumeId}/versions/${version}`));
}

export function renameResume(resumeId: string, displayName: string): Promise<Resume> {
  return unwrapResponse<Resume>(apiClient.patch(`/resumes/${resumeId}`, { display_name: displayName }));
}

export function getResume(resumeId: string): Promise<Resume> {
  return unwrapResponse<Resume>(apiClient.get(`/resumes/${resumeId}`));
}

/** Download the original PDF of one version (owner only). */
export async function downloadResumeVersion(resumeId: string, version: number): Promise<void> {
  const response = await apiClient.get(`/resumes/${resumeId}/versions/${version}/file`, { responseType: 'blob' });
  saveBlob(response.data as Blob, `resume-v${version}.pdf`);
}

export function deleteResume(resumeId: string): Promise<null> {
  return unwrapResponse<null>(apiClient.delete(`/resumes/${resumeId}`));
}

// ---------------- Analyses ----------------

export interface AnalysisTarget {
  title?: string;
  description?: string;
}

export function createAnalysis(resumeId: string, target?: AnalysisTarget, versionNumber?: number): Promise<Analysis> {
  const description = target?.description?.trim();
  return unwrapResponse<Analysis>(
    apiClient.post('/analyses', {
      resume_id: resumeId,
      version_number: versionNumber,
      // Without a job description the backend uses the best sample-job match
      job_description: description || undefined,
      job_title: description ? target?.title?.trim() || undefined : undefined,
    })
  );
}

export function listAnalyses(): Promise<AnalysisSummary[]> {
  return unwrapResponse<AnalysisSummary[]>(apiClient.get('/analyses'));
}

export function getAnalysis(analysisId: string): Promise<Analysis> {
  return unwrapResponse<Analysis>(apiClient.get(`/analyses/${analysisId}`));
}

export function compareAnalyses(first: string, second: string): Promise<AnalysisComparison> {
  return unwrapResponse<AnalysisComparison>(apiClient.get('/analyses/compare', { params: { first, second } }));
}

export function deleteAnalysis(analysisId: string): Promise<null> {
  return unwrapResponse<null>(apiClient.delete(`/analyses/${analysisId}`));
}

// ---------------- Consent and optional AI features ----------------

export function listConsents(): Promise<ConsentState[]> {
  return unwrapResponse<ConsentState[]>(apiClient.get('/consents'));
}

export function updateConsent(purpose: ConsentPurpose, granted: boolean, policyVersion: string): Promise<ConsentState> {
  return unwrapResponse<ConsentState>(
    apiClient.put(`/consents/${purpose}`, { granted, policy_version: policyVersion })
  );
}

export function requestResumeFeedback(analysisId: string): Promise<ResumeFeedbackData> {
  return unwrapResponse<ResumeFeedbackData>(apiClient.post('/ai/resume_feedback', { analysis_id: analysisId }));
}

export function listSavedFeedback(analysisId: string): Promise<ResumeFeedbackData[]> {
  return unwrapResponse<ResumeFeedbackData[]>(apiClient.get('/ai/resume_feedback/history', { params: { analysis_id: analysisId } }));
}

export function updateFeedbackRecommendation(artifactId: string, itemId: string, completed: boolean): Promise<ResumeFeedbackData> {
  return unwrapResponse(apiClient.patch(
    `/ai/resume_feedback/saved/${artifactId}/recommendations/${itemId}`, { completed },
  ));
}

export interface RoadmapOptions {
  targetRole?: string;
  experienceLevel?: ExperienceLevel | '';
  learningGoals?: string;
}

export function requestCareerRoadmap(analysisId: string, options: RoadmapOptions = {}): Promise<CareerRoadmapData> {
  return unwrapResponse<CareerRoadmapData>(
    apiClient.post('/ai/career_roadmap', {
      analysis_id: analysisId,
      target_role: options.targetRole?.trim() || undefined,
      experience_level: options.experienceLevel || undefined,
      learning_goals: options.learningGoals?.trim() || undefined,
    })
  );
}

export function listSavedRoadmaps(): Promise<CareerRoadmapData[]> {
  return unwrapResponse<CareerRoadmapData[]>(apiClient.get('/ai/career_roadmaps'));
}

export function getSavedRoadmap(roadmapId: string): Promise<CareerRoadmapData> {
  return unwrapResponse<CareerRoadmapData>(apiClient.get(`/ai/career_roadmaps/${roadmapId}`));
}

export function updateRoadmapChecklist(roadmapId: string, itemId: string, completed: boolean): Promise<CareerRoadmapData> {
  return unwrapResponse<CareerRoadmapData>(apiClient.patch(
    `/ai/career_roadmaps/${roadmapId}/checklist/${itemId}`, { completed },
  ));
}

export function updateRoadmapMilestone(roadmapId: string, milestoneId: string, completed: boolean): Promise<CareerRoadmapData> {
  return unwrapResponse<CareerRoadmapData>(apiClient.patch(
    `/ai/career_roadmaps/${roadmapId}/milestones/${milestoneId}`, { completed },
  ));
}

export function deleteSavedRoadmap(roadmapId: string): Promise<null> {
  return unwrapResponse(apiClient.delete(`/ai/career_roadmaps/${roadmapId}`));
}

export function listConsentHistory(): Promise<ConsentRecord[]> {
  return unwrapResponse<ConsentRecord[]>(apiClient.get('/consents/history'));
}
