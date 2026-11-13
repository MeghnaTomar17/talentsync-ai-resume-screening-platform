import type { AnalyzeResumeData } from '@/types/api';

/** How many of the recommended sample jobs list each missing skill. */
export function missingAcrossJobs(result: AnalyzeResumeData) {
  const counts = new Map<string, number>();
  for (const job of result.top_jobs) {
    for (const skill of job.missing_skills ?? []) counts.set(skill, (counts.get(skill) ?? 0) + 1);
  }
  return [...counts.entries()]
    .map(([skill, count]) => ({ skill, count }))
    .sort((a, b) => b.count - a.count || a.skill.localeCompare(b.skill));
}
