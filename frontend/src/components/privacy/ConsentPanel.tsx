import { useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { ShieldCheck } from 'lucide-react';
import Button from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { useToast } from '@/hooks/useToast';
import { updateConsent } from '@/services/resumeService';
import type { ConsentState } from '@/types/api';
import { PURPOSE_LABEL } from '@/lib/consent';

/**
 * Explicit, purpose-specific opt-in for sending data to Google Gemini.
 * The checkbox starts unchecked; nothing is sent until the user agrees,
 * and the server refuses AI requests without a recorded consent for the
 * current version of this notice.
 */
export function ConsentPanel({ state }: { state: ConsentState }) {
  const [checked, setChecked] = useState(false);
  const queryClient = useQueryClient();
  const { showToast } = useToast();
  const label = PURPOSE_LABEL[state.purpose];
  const mutation = useMutation({
    mutationFn: (granted: boolean) => updateConsent(state.purpose, granted, state.current_policy_version),
    onSuccess: (_, granted) => {
      setChecked(false);
      queryClient.invalidateQueries({ queryKey: ['consents'] });
      queryClient.invalidateQueries({ queryKey: ['consent-history'] });
      showToast(granted ? `${label}: consent saved.` : `${label}: consent withdrawn. Future requests are blocked.`);
    },
    onError: (failure) => showToast(failure instanceof Error ? failure.message : 'Could not save consent', 'error'),
  });

  if (state.granted) {
    return (
      <div className="consent-granted">
        <ShieldCheck size={18} />
        <span>
          You agreed to send data to Google Gemini for the {label}
          {state.decided_at ? ` on ${new Date(state.decided_at).toLocaleDateString()}` : ''} (notice {state.policy_version}).
          Withdrawing stops future requests.
        </span>
        <Button disabled={mutation.isPending} onClick={() => mutation.mutate(false)} size="sm" variant="outline">
          Withdraw consent
        </Button>
      </div>
    );
  }

  const checkboxId = `consent-${state.purpose}`;
  return (
    <Card className="consent-card">
      <CardHeader>
        <CardTitle>{label} uses Google Gemini — your consent is needed</CardTitle>
        <CardDescription>
          Optional. Your resume analysis, scores and job matches work without it. Nothing is sent unless you agree below.
        </CardDescription>
      </CardHeader>
      <CardContent className="form-stack">
        {state.needs_review && (
          <p className="notice" role="status">
            This notice changed since you last agreed (you agreed to version {state.policy_version}). Please review it again.
          </p>
        )}
        <p>{state.description}</p>
        <div className="consent-columns">
          <div>
            <strong className="label-small">What is sent</strong>
            <ul className="notice-list">{(state.data_sent ?? []).map((item) => <li key={item}>{item}</li>)}</ul>
          </div>
          <div>
            <strong className="label-small">What is not sent</strong>
            <ul className="plain-list">{(state.data_not_sent ?? []).map((item) => <li key={item}>{item}</li>)}</ul>
          </div>
        </div>
        <ul className="notice-list">
          <li>Data is sent only when you press the generate button, never just by opening this page.</li>
          <li>Google processes it under its own terms. TalentSync cannot delete data already sent to Google.</li>
          <li>AI suggestions can be wrong. They never change your ATS score or ranking.</li>
          <li>You can withdraw at any time here or in Account & Privacy; that blocks future requests.</li>
        </ul>
        <label className="consent-check" htmlFor={checkboxId}>
          <input checked={checked} id={checkboxId} onChange={(event) => setChecked(event.target.checked)} type="checkbox" />
          <span>
            I agree to send the data listed above to Google Gemini for the {label} (notice version {state.current_policy_version}).
          </span>
        </label>
        <div className="form-actions">
          <Button disabled={!checked || mutation.isPending} onClick={() => mutation.mutate(true)}>
            Save consent
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}
