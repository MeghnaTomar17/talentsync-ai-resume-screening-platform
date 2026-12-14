import { useState } from 'react';
import type { FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import Button from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { PasswordInput } from '@/components/ui/PasswordInput';
import { useAuth } from '@/hooks/useAuth';
import { register } from '@/services/authService';
import type { Role } from '@/types/api';
import { GoogleSignInButton } from '@/components/auth/GoogleSignInButton';

type Errors = Record<string, string>;

export function RegisterPage() {
  const navigate = useNavigate();
  const { setUser } = useAuth();
  const [role, setRole] = useState<Role>('candidate');
  const [errors, setErrors] = useState<Errors>({});
  const [pending, setPending] = useState(false);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const name = String(form.get('name') || '').trim();
    const email = String(form.get('email') || '').trim();
    const password = String(form.get('password') || '');
    const organization = String(form.get('organization') || '').trim();
    const next: Errors = {};
    if (name.length < 2) next.name = 'Enter your name.';
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) next.email = 'Enter a valid email.';
    if (password.length < 10) next.password = 'Use at least 10 characters.';
    setErrors(next);
    if (Object.keys(next).length) return;

    setPending(true);
    try {
      const user = await register({ display_name: name, email, password, role, organization: organization || undefined });
      setUser(user);
      navigate('/app', { replace: true });
    } catch (failure) {
      setErrors({ form: failure instanceof Error ? failure.message : 'Registration failed.' });
    } finally {
      setPending(false);
    }
  }

  return (
    <form className="auth-card" noValidate onSubmit={onSubmit}>
      <div>
        <h1>Create account</h1>
        <p>Choose how you will use TalentSync.</p>
      </div>
      <fieldset className="role-choice">
        <legend>I am a</legend>
        <label className={role === 'candidate' ? 'role-option selected' : 'role-option'}>
          <input checked={role === 'candidate'} name="role" onChange={() => setRole('candidate')} type="radio" value="candidate" />
          <span><strong>Candidate</strong> — analyse my own resume</span>
        </label>
        <label className={role === 'recruiter' ? 'role-option selected' : 'role-option'}>
          <input checked={role === 'recruiter'} name="role" onChange={() => setRole('recruiter')} type="radio" value="recruiter" />
          <span><strong>Recruiter</strong> — screen candidates for a job</span>
        </label>
      </fieldset>
      <label>
        Full name
        <Input autoComplete="name" name="name" placeholder="Your name" />
        {errors.name && <span className="field-error">{errors.name}</span>}
      </label>
      {role === 'recruiter' && (
        <label>
          Organization (optional)
          <Input autoComplete="organization" name="organization" placeholder="Company or team" />
        </label>
      )}
      <label>
        Email
        <Input autoComplete="email" name="email" placeholder="you@example.com" type="email" />
        {errors.email && <span className="field-error">{errors.email}</span>}
      </label>
      <label>
        Password
        <PasswordInput autoComplete="new-password" name="password" placeholder="At least 10 characters" />
        {errors.password && <span className="field-error">{errors.password}</span>}
      </label>
      {errors.form && <p className="field-error" role="alert">{errors.form}</p>}
      <Button disabled={pending} type="submit">{pending ? 'Creating account…' : 'Create account'}</Button>
      <GoogleSignInButton />
      <p className="auth-switch">
        Already have an account? <Link to="/auth/login">Sign in</Link>
      </p>
    </form>
  );
}
