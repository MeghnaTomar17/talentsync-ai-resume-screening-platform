import type { WorkMode } from '@/types/api';

export interface JobFormState {
  title: string;
  organization: string;
  description: string;
  required: string[];
  preferred: string[];
  responsibilities: string[];
  minYears: string;
  maxYears: string;
  level: string;
  location: string;
  workMode: '' | WorkMode;
}

/** Client-side checks mirroring the API's validation (the API remains the authority). */
export function validateJobForm(form: JobFormState): Record<string, string> {
  const errors: Record<string, string> = {};
  if (form.title.trim().length < 2) errors.title = 'Enter a job title.';
  if (!form.description.trim() && form.required.length === 0 && form.preferred.length === 0) {
    errors.description = 'Add a description or at least one required or preferred skill.';
  }
  const min = form.minYears === '' ? null : Number(form.minYears);
  const max = form.maxYears === '' ? null : Number(form.maxYears);
  if ((min != null && (Number.isNaN(min) || min < 0)) || (max != null && (Number.isNaN(max) || max < 0))) {
    errors.experience = 'Experience must be a positive number of years.';
  } else if (min != null && max != null && min > max) {
    errors.experience = 'Minimum experience cannot be greater than maximum.';
  }
  return errors;
}

