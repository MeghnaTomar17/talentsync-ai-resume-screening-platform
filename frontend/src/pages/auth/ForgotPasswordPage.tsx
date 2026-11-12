import { Link } from 'react-router-dom';

export function ForgotPasswordPage() {
  return (
    <div className="auth-card">
      <div>
        <h1>Reset password</h1>
        <p>
          Password reset by email is not available yet, because TalentSync does not send email.
          If you cannot sign in, contact the person who runs this TalentSync installation.
        </p>
      </div>
      <p className="auth-switch">
        Remembered it? <Link to="/auth/login">Back to sign in</Link>
      </p>
    </div>
  );
}
