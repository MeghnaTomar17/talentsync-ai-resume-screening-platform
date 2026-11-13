import type { ScreeningCandidate } from '@/types/api';

export type CandidateSort = 'rank' | 'ats' | 'skills' | 'semantic' | 'quality' | 'name';
export interface CandidateFilter {
  text: string;
  status: 'all' | 'parsed' | 'failed' | 'warnings';
  skill: string;
  minScore: number;
}

const byNumber = (pick: (c: ScreeningCandidate) => number | null | undefined) => (a: ScreeningCandidate, b: ScreeningCandidate) =>
  (pick(b) ?? -1) - (pick(a) ?? -1);

/**
 * Client-side filtering and sorting of a job's candidates. Ranks come from
 * the server and never change here: filters only hide rows, so there is no
 * hidden filter that changes the ranking itself.
 */
export function filterAndSort(candidates: ScreeningCandidate[], filter: CandidateFilter, sort: CandidateSort) {
  const text = filter.text.trim().toLowerCase();
  const skill = filter.skill.trim().toLowerCase();
  const rows = candidates.filter((c) => {
    if (text && !c.label.toLowerCase().includes(text)) return false;
    if (filter.status === 'parsed' && c.parse_status !== 'parsed') return false;
    if (filter.status === 'failed' && c.parse_status !== 'failed') return false;
    if (filter.status === 'warnings' && c.warnings.length === 0) return false;
    if (skill && ![...c.matched_skills, ...c.preferred_matched].some((s) => s.toLowerCase().includes(skill))) return false;
    if (filter.minScore > 0 && (c.ats_score ?? -1) < filter.minScore) return false;
    return true;
  });
  const sorters: Record<CandidateSort, (a: ScreeningCandidate, b: ScreeningCandidate) => number> = {
    rank: (a, b) => (a.rank ?? Infinity) - (b.rank ?? Infinity) || a.label.localeCompare(b.label),
    ats: byNumber((c) => c.ats_score),
    skills: byNumber((c) => c.skill_overlap_score),
    semantic: byNumber((c) => c.semantic_score),
    quality: byNumber((c) => c.quality_score),
    name: (a, b) => a.label.localeCompare(b.label),
  };
  return [...rows].sort(sorters[sort]);
}

export function formatScore(value?: number | null) {
  return value == null ? '—' : Math.round(value).toString();
}
