import { useState } from 'react';
import type { FormEvent } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import Button from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { PasswordInput } from '@/components/ui/PasswordInput';
import { useAuth } from '@/hooks/useAuth';
import { login } from '@/services/authService';
import { safeNext } from '@/utils/redirect';
import { GoogleSignInButton } from '@/components/auth/GoogleSignInButton';

export function LoginPage() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const { setUser } = useAuth();
  const [error, setError] = useState('');
  const [pending, setPending] = useState(false);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const email = String(form.get('email') || '').trim();
    const password = String(form.get('password') || '');
    if (!email || !password) {
      setError('Enter your email and password.');
      return;
    }
    setError('');
    setPending(true);
    try {
      const user = await login(email, password);
      setUser(user);
      navigate(safeNext(params.get('next')), { replace: true });
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'Sign-in failed.');
    } finally {
      setPending(false);
    }
  }

  return (
    <form className="auth-card" noValidate onSubmit={onSubmit}>
      <div>
        <h1>Welcome back</h1>
        <p>Sign in to continue to your TalentSync workspace.</p>
      </div>
      <label>
        Email
        <Input autoComplete="email" name="email" placeholder="you@example.com" required type="email" />
      </label>
      <label>
        Password
        <PasswordInput autoComplete="current-password" name="password" placeholder="Your password" required />
      </label>
      {error && <p className="field-error" role="alert">{error}</p>}
      <Button disabled={pending} type="submit">{pending ? 'Signing in…' : 'Sign in'}</Button>
      <GoogleSignInButton />
      <div className="auth-links">
        <Link to="/auth/forgot-password">Forgot password?</Link>
        <Link to="/auth/register">Create account</Link>
      </div>
    </form>
  );
}
