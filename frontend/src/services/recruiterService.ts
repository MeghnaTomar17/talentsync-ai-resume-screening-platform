import { apiClient, unwrapResponse } from '@/api/client';
import { saveBlob } from '@/utils/download';
import type {
  BatchFileResult,
  BatchUploadResult,
  CandidateComparison,
  CandidateRankingList,
  Job,
  JobAnalytics,
  JobInput,
  JobParseResult,
  JobStatus,
  ScreeningBatch,
  ScreeningCandidateDetail,
} from '@/types/api';

export function parseJobDescription(description: string, title?: string): Promise<JobParseResult> {
  return unwrapResponse<JobParseResult>(apiClient.post('/jobs/parse', { description, title: title || undefined }));
}

export function createJob(payload: JobInput): Promise<Job> {
  return unwrapResponse<Job>(apiClient.post('/jobs', payload));
}

export function listJobs(status?: JobStatus): Promise<Job[]> {
  return unwrapResponse<Job[]>(apiClient.get('/jobs', { params: status ? { status } : undefined }));
}

export function getJob(jobId: string): Promise<Job> {
  return unwrapResponse<Job>(apiClient.get(`/jobs/${jobId}`));
}

export function updateJob(jobId: string, payload: JobInput): Promise<Job> {
  return unwrapResponse<Job>(apiClient.patch(`/jobs/${jobId}`, payload));
}

export function setJobStatus(jobId: string, status: JobStatus): Promise<Job> {
  return unwrapResponse<Job>(apiClient.post(`/jobs/${jobId}/status`, { status }));
}

export function deleteJob(jobId: string): Promise<null> {
  return unwrapResponse<null>(apiClient.delete(`/jobs/${jobId}`));
}

export function uploadCandidates(jobId: string, files: File[], onProgress?: (percent: number) => void): Promise<BatchUploadResult> {
  const form = new FormData();
  files.forEach((file) => form.append('files', file));
  return unwrapResponse<BatchUploadResult>(
    apiClient.post(`/jobs/${jobId}/candidates`, form, {
      params: { enable_ocr: true },
      headers: { 'Content-Type': 'multipart/form-data' },
      // Parsing and scoring many resumes can take a while
      timeout: 600000,
      onUploadProgress: (event) => {
        if (onProgress && event.total) onProgress(Math.round((event.loaded / event.total) * 100));
      },
    })
  );
}

export function retryCandidate(jobId: string, candidateId: string, file: File): Promise<BatchFileResult> {
  const form = new FormData();
  form.append('file', file);
  return unwrapResponse<BatchFileResult>(
    apiClient.post(`/jobs/${jobId}/candidates/${candidateId}/retry`, form, {
      params: { enable_ocr: true },
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  );
}

export function listCandidates(jobId: string): Promise<CandidateRankingList> {
  return unwrapResponse<CandidateRankingList>(apiClient.get(`/jobs/${jobId}/candidates`));
}

export function rescoreJob(jobId: string): Promise<CandidateRankingList> {
  return unwrapResponse<CandidateRankingList>(apiClient.post(`/jobs/${jobId}/rescore`, null, { timeout: 600000 }));
}

export function getCandidate(jobId: string, candidateId: string): Promise<ScreeningCandidateDetail> {
  return unwrapResponse<ScreeningCandidateDetail>(apiClient.get(`/jobs/${jobId}/candidates/${candidateId}`));
}

export function removeCandidate(jobId: string, candidateId: string): Promise<null> {
  return unwrapResponse<null>(apiClient.delete(`/jobs/${jobId}/candidates/${candidateId}`));
}

export function compareCandidates(jobId: string, ids: string[]): Promise<CandidateComparison> {
  return unwrapResponse<CandidateComparison>(apiClient.get(`/jobs/${jobId}/compare`, { params: { ids: ids.join(',') } }));
}

export function getJobAnalytics(jobId: string): Promise<JobAnalytics> {
  return unwrapResponse<JobAnalytics>(apiClient.get(`/jobs/${jobId}/analytics`));
}

export async function exportJobCsv(jobId: string): Promise<void> {
  const response = await apiClient.get(`/jobs/${jobId}/export.csv`, { responseType: 'blob' });
  saveBlob(response.data as Blob, `screening-${jobId.slice(0, 8)}.csv`);
}

export function listScreeningBatches(): Promise<ScreeningBatch[]> {
  return unwrapResponse<ScreeningBatch[]>(apiClient.get('/screenings'));
}
