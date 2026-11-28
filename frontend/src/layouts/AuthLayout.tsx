import { Link, Outlet } from 'react-router-dom';

export function AuthLayout() {
  return (
    <div className="auth-shell">
      <a className="skip-link" href="#main-content">Skip to main content</a>
      <section className="auth-panel">
        <Link className="brand" to="/">
          <span className="brand-mark">TS</span>
          <span>TalentSync AI</span>
        </Link>
        <div className="auth-copy">
          <p>AI-powered screening</p>
          <p className="auth-headline">Hire and grow with evidence, not guesswork.</p>
          <span>Semantic matching, ATS intelligence, and career guidance in one workspace.</span>
        </div>
      </section>
      <main className="auth-form-wrap" id="main-content" tabIndex={-1}>
        <Outlet />
      </main>
    </div>
  );
}
