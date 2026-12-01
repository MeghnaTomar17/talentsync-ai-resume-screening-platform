import { Outlet } from 'react-router-dom';

export function PublicLayout() {
  return (
    <div className="public-shell">
      <a className="skip-link" href="#main-content">Skip to main content</a>
      <Outlet />
    </div>
  );
}
