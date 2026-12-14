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

export interface CoachEvidence {
  quote: string;
  /** False when the quote could not be found in the resume text. */
  verified: boolean;
}

export interface CoachSection {
  area: string;
  title: string;
  assessment: string;
  evidence: CoachEvidence[];
  suggestions: string[];
  confidence: 'high' | 'medium' | 'low';
}

export interface CoachStructured {
  overall_summary: string;
  sections: CoachSection[];
  missing_evidence: string[];
  top_suggestions: string[];
  uncertainties: string[];
  unverified_evidence_count: number;
}

export interface AiProgress {
  percent: number;
  completed_items?: number;
  total_items?: number;
  completed_milestones?: number;
  total_milestones?: number;
  revision: number;
}

export interface FeedbackRecommendation {
  id: string;
  text: string;
  source?: string | null;
  completed?: boolean;
}

export interface ResumeFeedbackData {
  feedback: string;
  suggestions: string[];
  structured?: CoachStructured | null;
  model?: string | null;
  prompt_version?: string | null;
  generated_at?: string | null;
  target?: string | null;
  id?: string | null;
  analysis_id?: string | null;
  created_at?: string | null;
  updated_at?: string | null;
  progress?: AiProgress | null;
  recommendation_items?: FeedbackRecommendation[] | null;
}

export interface CareerRoadmapRequest {
  resume_skills: string[];
  missing_skills: string[];
  target_role?: string;
}

export interface RoadmapStep {
  milestone_id?: string;
  completed?: boolean;
  checklist_items?: { id: string; label: string; completed?: boolean }[];
  order: number;
  skill: string;
  why_it_matters: string;
  learning_sequence: string[];
  practice_activity: string;
  estimated_effort?: string | null;
  completion_criteria: string[];
  already_in_resume: boolean;
}

export interface CareerRoadmapData {
  target_role: string;
  roadmap: string;
  recommendations: string[];
  structured?: { goal: string; summary: string; steps: RoadmapStep[]; notes: string[] } | null;
  model?: string | null;
  prompt_version?: string | null;
  generated_at?: string | null;
  id?: string | null;
  analysis_id?: string | null;
  created_at?: string | null;
  updated_at?: string | null;
  progress?: AiProgress | null;
}

export type ExperienceLevel = 'beginner' | 'intermediate' | 'advanced';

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
  has_password?: boolean;
  google_linked?: boolean;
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
  /** Agreed to an older version of the notice: must review and agree again. */
  needs_review?: boolean;
  data_sent?: string[];
  data_not_sent?: string[];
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

// ---------------------------------------------------------------
// Recruiter jobs and screening (Phase 5)
// ---------------------------------------------------------------

export type JobStatus = 'draft' | 'open' | 'paused' | 'closed';
export type WorkMode = 'onsite' | 'hybrid' | 'remote';

export interface JobParseResult {
  title?: string | null;
  required_skills: string[];
  preferred_skills: string[];
  responsibilities: string[];
  min_experience_years?: number | null;
  max_experience_years?: number | null;
  experience_evidence?: string | null;
  education: string[];
  work_mode?: WorkMode | null;
  location?: string | null;
  role_level?: string | null;
  method: string;
  parser_version: string;
  notes: string[];
}

export interface JobInput {
  title?: string;
  organization?: string;
  description?: string;
  required_skills?: string[];
  preferred_skills?: string[];
  responsibilities?: string[];
  min_experience_years?: number | null;
  max_experience_years?: number | null;
  role_level?: string;
  location?: string;
  work_mode?: WorkMode | null;
  status?: 'draft' | 'open';
  extraction?: Record<string, unknown>;
}

export interface Job {
  id: string;
  title: string;
  organization?: string | null;
  description: string;
  required_skills: string[];
  preferred_skills: string[];
  responsibilities: string[];
  min_experience_years?: number | null;
  max_experience_years?: number | null;
  role_level?: string | null;
  location?: string | null;
  work_mode?: WorkMode | null;
  status: JobStatus;
  requirements_version: number;
  extraction: Record<string, unknown>;
  created_at: string;
  updated_at: string;
  closed_at?: string | null;
  candidate_count: number;
  parsed_count: number;
  failed_count: number;
  stale_count: number;
}

export interface ScreeningCandidate {
  id: string;
  rank?: number | null;
  label: string;
  batch_id: string;
  parse_status: 'parsed' | 'failed';
  error_code?: string | null;
  error_message?: string | null;
  ats_score?: number | null;
  semantic_score?: number | null;
  skill_overlap_score?: number | null;
  quality_score?: number | null;
  matched_skills: string[];
  missing_skills: string[];
  partial_matches: PartialMatch[];
  preferred_matched: string[];
  preferred_missing: string[];
  warnings: string[];
  extraction_status?: 'ok' | 'partial' | null;
  quality_indicator?: number | null;
  ocr_used: boolean;
  scoring_version?: string | null;
  stale: boolean;
  created_at: string;
  scored_at?: string | null;
}

export interface ScreeningCandidateDetail extends ScreeningCandidate {
  extracted_text?: string | null;
  extraction_metadata: ExtractionMetadata;
  result?: {
    explanation?: string[];
    score_breakdown?: ScoreBreakdown;
    skill_details?: SkillDetail[];
    job_skills?: string[];
    job_skills_source?: 'required' | 'detected';
    extracted_skills?: string[];
  } | null;
  file_size: number;
}

export interface CandidateRankingList {
  job_id: string;
  requirements_version: number;
  scoring_version: string;
  tie_break: string;
  candidates: ScreeningCandidate[];
  note: string;
}

export interface BatchFileResult {
  label: string;
  status: 'parsed' | 'failed' | 'duplicate';
  candidate_id?: string | null;
  error_code?: string | null;
  message?: string | null;
  warnings: string[];
}

export interface ScreeningBatch {
  id: string;
  job_id: string;
  job_title?: string | null;
  status: 'completed' | 'completed_with_errors' | 'failed' | 'processing';
  file_count: number;
  parsed_count: number;
  failed_count: number;
  duplicate_count: number;
  created_at: string;
}

export interface BatchUploadResult {
  batch: ScreeningBatch;
  files: BatchFileResult[];
}

export type Coverage = 'matched' | 'partial' | 'missing';

export interface CandidateComparison {
  job_id: string;
  candidates: ScreeningCandidate[];
  required_skills: string[];
  preferred_skills: string[];
  required_coverage: Record<string, Record<string, Coverage>>;
  preferred_coverage: Record<string, Record<string, Coverage>>;
  warnings: string[];
}

export interface SkillStat {
  skill: string;
  count: number;
  share: number;
}

export interface JobAnalytics {
  job_id: string;
  candidates_total: number;
  parsed: number;
  failed: number;
  stale: number;
  sample_size_note: string;
  score_distribution: { range: string; count: number }[];
  average_ats_score?: number | null;
  median_ats_score?: number | null;
  required_skill_coverage: SkillStat[];
  common_matched_skills: SkillStat[];
  common_missing_skills: SkillStat[];
  failure_reasons: Record<string, number>;
}

export interface ConsentRecord {
  purpose: ConsentPurpose;
  provider: string;
  decision: 'granted' | 'withdrawn';
  policy_version: string;
  created_at: string;
}
