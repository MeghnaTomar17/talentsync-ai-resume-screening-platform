import { EmptyState } from '@/components/ui/Card';
import { ApiError } from '@/api/client';

const HINTS: Record<string, string> = {
  ai_not_configured: 'The server has no Gemini API key, so optional AI features are switched off. Everything else works.',
  ai_rate_limited: 'The AI provider is busy or its quota is used up. Try again later.',
  ai_timeout: 'The AI provider took too long. Try again.',
  ai_unavailable: 'The AI provider could not be reached. Try again later.',
  ai_output_invalid: 'The AI answer was not in the expected format and was discarded. Try again.',
  ai_daily_limit: 'You reached the daily limit for optional AI requests. Try again tomorrow.',
  consent_required: 'Consent is required before anything can be sent.',
};

/** Error state for the optional AI features; makes clear the core analysis is unaffected. */
export function AiError({ error }: { error: unknown }) {
  const code = error instanceof ApiError ? error.code ?? '' : '';
  const message = error instanceof Error ? error.message : 'The AI service returned an error.';
  return (
    <div role="alert">
      <EmptyState title="AI feature unavailable" description={`${HINTS[code] ?? message} Your saved analysis and scores are not affected.`} />
    </div>
  );
}
