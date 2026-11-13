export interface ApiResponse<T> {
  success: boolean;
  message: string;
  data: T;
  /** Stable code on failures, e.g. "not_a_pdf", "pdf_no_text". */
  error_code?: string | null;
  timestamp: string;
  processing_time: number;
}

export interface HealthCheckData {
  status: string;
  version: string;
}

export interface ExtractionMetadata {
  parser_used?: string;
  confidence?: number;
  ocr_used?: boolean;
  fallback_count?: number;
  success?: boolean;
  extraction_time?: number;
  /** Heuristic 0-100 indicator, not a probability. */
  quality_indicator?: number;
  extraction_status?: 'ok' | 'partial';
  page_count?: number;
  pages_without_text?: number[];
  character_count?: number;
  word_count?: number;
  warnings?: string[];
  recommendations?: string[];
  parser_version?: string;
}

export interface ResumeUploadData {
  resume_id?: string | null;
  resume_text?: string;
  cleaned_text?: string;
  extraction_metadata?: ExtractionMetadata;
}

export interface AnalyzeResumeRequest {
  resume_text: string;
  enable_llm?: boolean;
  job_description?: string;
  job_title?: string;
}

export interface PartialMatch {
  skill: string;
  related_skills: string[];
}

export interface ScoreComponent {
  score: number;
  weight: number;
  contribution: number;
  max_contribution: number;
}

export interface ScoreBreakdown {
  ats_score: number;
  formula: string;
  components: {
    semantic_similarity: ScoreComponent;
    skill_overlap: ScoreComponent;
    resume_quality: ScoreComponent;
  };
}

export interface JobMatch {
  job_title: string;
  job_description: string;
  semantic_score: number;
  skill_overlap_score?: number;
  ats_score?: number;
  source?: 'sample_dataset' | 'provided';
  /** Recommendation signals (absent in analyses saved before Phase 4). */
  matched_skills?: string[] | null;
  missing_skills?: string[] | null;
  match_explanation?: string | null;
}

export interface QualityReport {
  quality_score?: number;
  quality_level?: string;
  ats_score?: number;
  resume_type?: string;
  warnings?: string[];
  recommendations?: string[];
  text_length?: number;
  skill_count?: number;
  sections_detected?: number;
}

export interface AnalyzeResumeData {
  extracted_skills: string[];
  categorized_skills: Record<string, string[]>;
  skill_confidence: number;
  skill_count: number;
  extraction_method: string;
  top_jobs: JobMatch[];
  best_match?: JobMatch | null;
  matched_skills: string[];
  missing_skills: string[];
  semantic_score?: number | null;
  skill_overlap_score?: number | null;
  ats_score?: number | null;
  quality_report?: QualityReport | null;
  partial_matches?: PartialMatch[];
  score_breakdown?: ScoreBreakdown | null;
  explanation?: string[];
  job_source?: 'provided' | 'dataset' | 'none';
  retrieval_method?: 'faiss' | 'tfidf' | null;
  semantic_method?: 'embedding' | 'tfidf' | 'none' | null;
  scoring_version?: string | null;
  job_data_note?: string | null;
  skill_details?: SkillDetail[];
  extractor_version?: string | null;
  vocabulary_version?: string | null;
}

/** Where a skill was found. Says nothing about how well it is known. */
export interface SkillDetail {
  skill: string;
  category: string;
  method: 'alias' | 'list_only' | 'case_sensitive' | 'context' | 'llm';
  section?: string | null;
  evidence?: string | null;
  evidence_type: 'skills_list' | 'prose' | 'llm_suggestion';
  mentions: number;
  aliases: string[];
}

export interface ResumeFeedbackRequest {
  resume_text: string;
  resume_skills: string[];
  job_title?: string;
  job_description?: string;
  missing_skills?: string[];
}

export interface ResumeFeedbackData {
  feedback: string;
  suggestions: string[];
}

export interface CareerRoadmapRequest {
  resume_skills: string[];
  missing_skills: string[];
  target_role?: string;
}

export interface CareerRoadmapData {
  target_role: string;
  roadmap: string;
  recommendations: string[];
}

export interface ResumeWorkspaceState {
  uploaded?: ResumeUploadData;
  analysis?: AnalyzeResumeData;
}

export interface CandidateInput {
  candidate_id: string;
  resume_text: string;
}

export interface RankCandidatesRequest {
  job_description: string;
  job_title?: string;
  candidates: CandidateInput[];
  enable_llm?: boolean;
}

export interface CandidateRanking {
  rank: number;
  candidate_id: string;
  ats_score: number;
  semantic_score: number;
  skill_overlap_score: number;
  quality_score: number;
  extracted_skills: string[];
  matched_skills: string[];
  missing_skills: string[];
  partial_matches: PartialMatch[];
  explanation: string[];
}

export interface SkillCount {
  skill: string;
  count: number;
}

export interface RankingSummary {
  total_candidates: number;
  average_ats_score?: number;
  highest_ats_score?: number;
  lowest_ats_score?: number;
  top_candidate?: string;
  most_common_missing_skills?: SkillCount[];
  most_common_matched_skills?: SkillCount[];
}

export interface RankCandidatesData {
  job_title: string;
  job_skills: string[];
  candidates: CandidateRanking[];
  summary: RankingSummary;
}

// ---------------------------------------------------------------
// Accounts, resumes, analyses and consent (persisted, Phase 3)
// ---------------------------------------------------------------

export type Role = 'candidate' | 'recruiter';

export interface User {
  id: string;
  email: string;
  display_name: string;
  role: Role;
  organization?: string | null;
  target_role?: string | null;
  created_at: string;
}

export interface ProfileUpdate {
  display_name?: string;
  organization?: string;
  target_role?: string;
}

export interface RegisterRequest {
  email: string;
  password: string;
  display_name: string;
  role: Role;
  organization?: string;
}

export interface ResumeVersion {
  version_number: number;
  original_filename: string;
  file_size: number;
  content_hash: string;
  parse_status: 'ok' | 'partial';
  parser_version: string;
  extraction_metadata: ExtractionMetadata;
  created_at: string;
}

export interface ResumeVersionDetail extends ResumeVersion {
  extracted_text: string;
}

export interface Resume {
  id: string;
  display_name: string;
  created_at: string;
  updated_at: string;
  latest_version: ResumeVersion;
  version_count: number;
  versions: ResumeVersion[];
}

export interface AnalysisSummary {
  id: string;
  created_at: string;
  resume_id: string;
  resume_name: string;
  version_number: number;
  job_title?: string | null;
  job_source: 'provided' | 'dataset' | 'none';
  ats_score?: number | null;
  scoring_version: string;
  extractor_version: string;
  vocabulary_version: string;
}

export interface Analysis extends AnalysisSummary {
  job_description?: string | null;
  result: AnalyzeResumeData;
}

export type ConsentPurpose = 'gemini_resume_feedback' | 'gemini_career_roadmap';

export interface ConsentState {
  purpose: ConsentPurpose;
  provider: string;
  granted: boolean;
  policy_version?: string | null;
  current_policy_version: string;
  decided_at?: string | null;
  description: string;
}

export interface ScoreDelta {
  first?: number | null;
  second?: number | null;
  change?: number | null;
}

export interface AnalysisComparison {
  first: AnalysisSummary;
  second: AnalysisSummary;
  scores: Record<'ats_score' | 'semantic_score' | 'skill_overlap_score' | 'quality_score', ScoreDelta>;
  skills_added: string[];
  skills_removed: string[];
  skills_in_both: string[];
  missing_skills_first: string[];
  missing_skills_second: string[];
  same_job: boolean;
  comparable: boolean;
  warnings: string[];
}
