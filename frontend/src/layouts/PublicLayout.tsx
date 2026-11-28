import { Link, Outlet } from 'react-router-dom';

export function PublicLayout() {
  return (
    <div className="public-shell">
      <a className="skip-link" href="#main-content">Skip to main content</a>
      <header className="public-nav">
        <Link className="brand" to="/">
          <span className="brand-mark">TS</span>
          <span>TalentSync AI</span>
        </Link>
        <nav aria-label="Primary navigation">
          <a href="#features">Features</a>
          <a href="#workflow">Workflow</a>
          <a href="#stack">Stack</a>
        </nav>
        <div className="nav-actions">
          <Link to="/auth/login">Log in</Link>
          <Link className="btn btn-primary btn-sm" to="/app/upload">
            Open app
          </Link>
        </div>
      </header>
      <Outlet />
    </div>
  );
}
