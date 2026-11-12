import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useMutation, useQuery } from '@tanstack/react-query';
import Button from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { Input } from '@/components/ui/Input';
import { ConsentPanel } from '@/components/privacy/ConsentPanel';
import { useAuth } from '@/hooks/useAuth';
import { useToast } from '@/hooks/useToast';
import { deleteAccount, logoutEverywhere } from '@/services/authService';
import { listConsents } from '@/services/resumeService';

export function AccountPage() {
  const { user, setUser } = useAuth();
  const navigate = useNavigate();
  const { showToast } = useToast();
  const [password, setPassword] = useState('');
  const [confirmDelete, setConfirmDelete] = useState(false);
  const consents = useQuery({ queryKey: ['consents'], queryFn: listConsents, enabled: user?.role === 'candidate' });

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

      {user.role === 'candidate' && (
        <Card>
          <CardHeader>
            <CardTitle>Google Gemini consent</CardTitle>
            <CardDescription>Each optional AI feature has its own consent. Withdrawing stops future requests.</CardDescription>
          </CardHeader>
          <CardContent className="page-stack">
            {consents.data?.map((state) => (
              <div className="consent-row" key={state.purpose}>
                <strong>{state.purpose === 'gemini_resume_feedback' ? 'Resume Coach' : 'Career Roadmap'}</strong>
                <ConsentPanel state={state} />
              </div>
            ))}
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
            Permanently deletes your account, resumes, stored files, analyses and consent records. This cannot be undone.
          </CardDescription>
        </CardHeader>
        <CardContent className="form-stack">
          {!confirmDelete ? (
            <Button onClick={() => setConfirmDelete(true)} variant="danger">Delete my account…</Button>
          ) : (
            <>
              <label className="field-label">
                Confirm with your password
                <Input autoComplete="current-password" onChange={(e) => setPassword(e.target.value)} type="password" value={password} />
              </label>
              <div className="form-actions">
                <Button disabled={!password || remove.isPending} onClick={() => remove.mutate()} variant="danger">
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
