import { useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { ShieldCheck } from 'lucide-react';
import Button from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { useToast } from '@/hooks/useToast';
import { updateConsent } from '@/services/resumeService';
import type { ConsentState } from '@/types/api';

/**
 * Explicit, purpose-specific opt-in for sending data to Google Gemini.
 * The checkbox starts unchecked; nothing is sent until the user agrees,
 * and the server refuses AI requests without a recorded consent.
 */
export function ConsentPanel({ state }: { state: ConsentState }) {
  const [checked, setChecked] = useState(false);
  const queryClient = useQueryClient();
  const { showToast } = useToast();
  const mutation = useMutation({
    mutationFn: (granted: boolean) => updateConsent(state.purpose, granted, state.current_policy_version),
    onSuccess: (_, granted) => {
      queryClient.invalidateQueries({ queryKey: ['consents'] });
      showToast(granted ? 'Consent saved.' : 'Consent withdrawn. Future requests are blocked.');
    },
    onError: (failure) => showToast(failure instanceof Error ? failure.message : 'Could not save consent', 'error'),
  });

  if (state.granted) {
    return (
      <div className="consent-granted">
        <ShieldCheck size={18} />
        <span>You agreed to this use of Google Gemini. You can withdraw at any time.</span>
        <Button disabled={mutation.isPending} onClick={() => mutation.mutate(false)} size="sm" variant="outline">
          Withdraw consent
        </Button>
      </div>
    );
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Optional AI feature — your consent is needed</CardTitle>
        <CardDescription>Your resume analysis works without this.</CardDescription>
      </CardHeader>
      <CardContent className="form-stack">
        <p>{state.description}</p>
        <ul className="notice-list">
          <li>Google processes the data under its own terms. TalentSync cannot delete data already sent to Google.</li>
          <li>AI suggestions can be wrong. They never change your ATS score.</li>
          <li>You can withdraw consent later in Account & Privacy; that stops future requests.</li>
        </ul>
        <label className="consent-check">
          <input checked={checked} onChange={(event) => setChecked(event.target.checked)} type="checkbox" />
          <span>I agree to send this data to Google Gemini for this purpose (notice version {state.current_policy_version}).</span>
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
