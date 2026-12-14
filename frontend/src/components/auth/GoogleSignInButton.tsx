import { useQuery } from '@tanstack/react-query';
import Button from '@/components/ui/Button';
import { beginGoogleSignIn, googleAuthEnabled } from '@/services/authService';

/** The provider button is shown only when the backend confirms OAuth is configured. */
export function GoogleSignInButton() {
  const status = useQuery({ queryKey: ['auth', 'google-enabled'], queryFn: googleAuthEnabled, retry: false });
  if (status.data !== true) return null;

  return (
    <>
      <div className="auth-divider" aria-hidden="true"><span>or continue with</span></div>
      <Button className="google-auth-button" onClick={beginGoogleSignIn} type="button" variant="outline">
        <span className="google-g" aria-hidden="true">G</span>
        Continue with Google
      </Button>
    </>
  );
}
