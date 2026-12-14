import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import Button from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { Input } from '@/components/ui/Input';
import { ConsentPanel } from '@/components/privacy/ConsentPanel';
import { useAuth } from '@/hooks/useAuth';
import { useToast } from '@/hooks/useToast';
import { beginGoogleLink, changePassword, deleteAccount, exportMyData, logoutEverywhere, updateProfile } from '@/services/authService';
import { ME_KEY } from '@/hooks/useAuth';
import type { User } from '@/types/api';
import { listConsentHistory, listConsents } from '@/services/resumeService';
import { PURPOSE_LABEL } from '@/lib/consent';

function ProfileCard({ user }: { user: User }) {
  const queryClient = useQueryClient();
  const { showToast } = useToast();
  const [name, setName] = useState(user.display_name);
  const [extra, setExtra] = useState((user.role === 'recruiter' ? user.organization : user.target_role) ?? '');
  const save = useMutation({
    mutationFn: () =>
      updateProfile(
        user.role === 'recruiter'
          ? { display_name: name.trim(), organization: extra }
          : { display_name: name.trim(), target_role: extra }
      ),
    onSuccess: (updated) => {
      queryClient.setQueryData(ME_KEY, updated);
      showToast('Profile saved.');
    },
    onError: (e) => showToast(e instanceof Error ? e.message : 'Could not save the profile', 'error'),
  });
  const nameError = name.trim().length < 2 ? 'Enter your name (at least 2 characters).' : '';
  return (
    <Card>
      <CardHeader>
        <CardTitle>Profile</CardTitle>
        <CardDescription>Your email and account type cannot be changed.</CardDescription>
      </CardHeader>
      <CardContent>
        <form
          className="form-stack"
          onSubmit={(event) => {
            event.preventDefault();
            if (!nameError) save.mutate();
          }}
        >
          <label className="field-label">
            Name
            <Input aria-invalid={Boolean(nameError)} maxLength={120} onChange={(e) => setName(e.target.value)} value={name} />
            {nameError && <span className="field-error">{nameError}</span>}
          </label>
          <label className="field-label">
            {user.role === 'recruiter' ? 'Organization (optional)' : 'Target role (optional)'}
            <Input
              maxLength={user.role === 'recruiter' ? 200 : 255}
              onChange={(e) => setExtra(e.target.value)}
              placeholder={user.role === 'recruiter' ? 'e.g. Acme Talent Team' : 'e.g. Backend Engineer'}
              value={extra}
            />
            {user.role === 'candidate' && (
              <span className="muted-cell">Used as the default target role for the optional Career Roadmap.</span>
            )}
          </label>
          <div className="form-actions">
            <Button disabled={Boolean(nameError) || save.isPending} type="submit">
              {save.isPending ? 'Saving…' : 'Save profile'}
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  );
}

function PasswordCard() {
  const { showToast } = useToast();
  const [current, setCurrent] = useState('');
  const [next, setNext] = useState('');
  const [repeat, setRepeat] = useState('');
  const mutation = useMutation({
    mutationFn: () => changePassword(current, next),
    onSuccess: () => {
      setCurrent('');
      setNext('');
      setRepeat('');
      showToast('Password changed. Other devices were signed out.');
    },
    onError: (e) => showToast(e instanceof Error ? e.message : 'Could not change the password', 'error'),
  });
  const error =
    next && next.length < 10 ? 'Use at least 10 characters.' : repeat && next !== repeat ? 'The new passwords do not match.' : '';
  return (
    <Card>
      <CardHeader>
        <CardTitle>Change password</CardTitle>
        <CardDescription>Changing the password signs out every other device.</CardDescription>
      </CardHeader>
      <CardContent>
        <form
          className="form-stack"
          onSubmit={(event) => {
            event.preventDefault();
            if (!error) mutation.mutate();
          }}
        >
          <label className="field-label">
            Current password
            <Input autoComplete="current-password" onChange={(e) => setCurrent(e.target.value)} type="password" value={current} />
          </label>
          <label className="field-label">
            New password
            <Input autoComplete="new-password" onChange={(e) => setNext(e.target.value)} type="password" value={next} />
          </label>
          <label className="field-label">
            Repeat new password
            <Input autoComplete="new-password" onChange={(e) => setRepeat(e.target.value)} type="password" value={repeat} />
          </label>
          {error && <p className="field-error" role="alert">{error}</p>}
          <div className="form-actions">
            <Button disabled={!current || !next || next !== repeat || Boolean(error) || mutation.isPending} type="submit">
              {mutation.isPending ? 'Changing…' : 'Change password'}
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  );
}

function GoogleIdentityCard({ user }: { user: User }) {
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const mutation = useMutation({
    mutationFn: () => beginGoogleLink(password),
    onError: (failure) => setError(failure instanceof Error ? failure.message : 'Could not start Google linking.'),
  });
  return (
    <Card>
      <CardHeader>
        <CardTitle>Google sign-in</CardTitle>
        <CardDescription>
          {user.google_linked
            ? 'A Google identity is linked to this account.'
            : user.has_password === false
              ? 'This account uses Google sign-in.'
              : 'Linking Google requires your current password and an authenticated TalentSync session.'}
        </CardDescription>
      </CardHeader>
      {!user.google_linked && user.has_password !== false && (
        <CardContent className="form-stack">
          <label className="field-label">
            Confirm current password to link Google
            <Input autoComplete="current-password" onChange={(event) => setPassword(event.target.value)} type="password" value={password} />
          </label>
          {error && <p className="field-error" role="alert">{error}</p>}
          <Button disabled={!password || mutation.isPending} onClick={() => mutation.mutate()} type="button" variant="outline">
            {mutation.isPending ? 'Continuing…' : 'Link Google account'}
          </Button>
        </CardContent>
      )}
    </Card>
  );
}

export function AccountPage() {
  const { user, setUser } = useAuth();
  const navigate = useNavigate();
  const { showToast } = useToast();
  const [password, setPassword] = useState('');
  const [confirmDelete, setConfirmDelete] = useState(false);
  const consents = useQuery({ queryKey: ['consents'], queryFn: listConsents, enabled: user?.role === 'candidate' });
  const history = useQuery({ queryKey: ['consent-history'], queryFn: listConsentHistory, enabled: user?.role === 'candidate' });

  const signOutAll = useMutation({
    mutationFn: logoutEverywhere,
    onSuccess: () => {
      setUser(null);
      navigate('/auth/login', { replace: true });
    },
    onError: (e) => showToast(e instanceof Error ? e.message : 'Failed', 'error'),
  });
  const remove = useMutation({
    mutationFn: () => deleteAccount(password),
    onSuccess: () => {
      setUser(null);
      navigate('/', { replace: true });
    },
    onError: (e) => showToast(e instanceof Error ? e.message : 'Account could not be deleted', 'error'),
  });

  if (!user) return null;

  return (
    <div className="page-stack">
      <section className="page-heading">
        <div>
          <span className="section-kicker">Account & Privacy</span>
          <h1>{user.display_name}</h1>
          <p>
            {user.email} · {user.role === 'candidate' ? 'Candidate' : 'Recruiter'} account
            {user.organization ? ` · ${user.organization}` : ''}
          </p>
        </div>
      </section>

      <ProfileCard key={user.id} user={user} />
      <GoogleIdentityCard user={user} />
      {user.has_password !== false && <PasswordCard />}

      <Card>
        <CardHeader>
          <CardTitle>Your data</CardTitle>
          <CardDescription>
            Download a JSON copy of your account data (profile{user.role === 'candidate' ? ', resumes with extracted text, analyses and consent log' : ', jobs and screening results'}).
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Button
            onClick={() => exportMyData().catch((e) => showToast(e instanceof Error ? e.message : 'Export failed', 'error'))}
            variant="outline"
          >
            Download my data
          </Button>
        </CardContent>
      </Card>

      {user.role === 'candidate' && (
        <Card>
          <CardHeader>
            <CardTitle>Google Gemini consent</CardTitle>
            <CardDescription>Each optional AI feature has its own consent. Withdrawing stops future requests.</CardDescription>
          </CardHeader>
          <CardContent className="page-stack">
            {consents.data?.map((state) => (
              <div className="consent-row" key={state.purpose}>
                <strong>{PURPOSE_LABEL[state.purpose]}</strong>
                <ConsentPanel state={state} />
              </div>
            ))}
            <details>
              <summary className="details-summary">Consent history ({history.data?.length ?? 0} decisions)</summary>
              {(history.data?.length ?? 0) === 0 ? (
                <p className="muted-cell">No decisions recorded yet.</p>
              ) : (
                <table className="data-table compact" aria-label="Consent history">
                  <thead><tr><th scope="col">Date</th><th scope="col">Feature</th><th scope="col">Decision</th><th scope="col">Notice version</th></tr></thead>
                  <tbody>
                    {history.data?.map((r, i) => (
                      <tr key={`${r.created_at}-${i}`}>
                        <td>{new Date(r.created_at).toLocaleString()}</td>
                        <td>{PURPOSE_LABEL[r.purpose]}</td>
                        <td>{r.decision === 'granted' ? 'Agreed' : 'Withdrawn'}</td>
                        <td>{r.policy_version}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </details>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Sessions</CardTitle>
          <CardDescription>Sign out on every device where this account is signed in.</CardDescription>
        </CardHeader>
        <CardContent>
          <Button disabled={signOutAll.isPending} onClick={() => signOutAll.mutate()} variant="outline">
            Sign out everywhere
          </Button>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Delete account</CardTitle>
          <CardDescription>
            {user.role === 'candidate'
              ? 'Permanently deletes your account, resumes, stored files, analyses and consent records. This cannot be undone.'
              : 'Permanently deletes your account, jobs, uploaded candidate resumes and screening results. This cannot be undone.'}
          </CardDescription>
        </CardHeader>
        <CardContent className="form-stack">
          {!confirmDelete ? (
            <Button onClick={() => setConfirmDelete(true)} variant="danger">Delete my account…</Button>
          ) : (
            <>
              <label className="field-label">
                {user.has_password === false
                  ? 'For Google accounts, sign in again and complete deletion within five minutes.'
                  : 'Confirm with your password'}
                {user.has_password !== false && (
                  <Input autoComplete="current-password" onChange={(e) => setPassword(e.target.value)} type="password" value={password} />
                )}
              </label>
              <div className="form-actions">
                <Button disabled={(user.has_password !== false && !password) || remove.isPending} onClick={() => remove.mutate()} variant="danger">
                  {remove.isPending ? 'Deleting…' : 'Delete permanently'}
                </Button>
                <Button onClick={() => { setConfirmDelete(false); setPassword(''); }} variant="ghost">Cancel</Button>
              </div>
            </>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
