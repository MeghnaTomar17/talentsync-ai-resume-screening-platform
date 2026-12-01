import { Suspense, useEffect, useRef, useState } from 'react';
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import {
  Briefcase,
  BrainCircuit,
  ChevronDown,
  ChevronsLeft,
  ChevronsRight,
  FileSearch,
  FileText,
  History,
  LayoutDashboard,
  LogOut,
  Map,
  Menu,
  Moon,
  PlusCircle,
  Settings,
  Target,
  UploadCloud,
  Users,
  X,
} from 'lucide-react';
import { Skeleton } from '@/components/ui/Skeleton';
import { BrandLogo } from '@/components/brand/BrandLogo';
import Button from '@/components/ui/Button';
import { useAuth } from '@/hooks/useAuth';
import { useTheme } from '@/hooks/useTheme';
import type { Role } from '@/types/api';

const navItems: Record<Role, { to: string; label: string; icon: typeof LayoutDashboard }[]> = {
  candidate: [
    { to: '/app', label: 'Overview', icon: LayoutDashboard },
    { to: '/app/resumes', label: 'My Resumes', icon: FileText },
    { to: '/app/upload', label: 'Analyze Resume', icon: UploadCloud },
    { to: '/app/analysis', label: 'Latest Analysis', icon: FileSearch },
    { to: '/app/job-matches', label: 'Job Matches', icon: Briefcase },
    { to: '/app/skill-gaps', label: 'Skill Gaps', icon: Target },
    { to: '/app/coach', label: 'Career Coach', icon: BrainCircuit },
    { to: '/app/roadmap', label: 'Career Roadmap', icon: Map },
    { to: '/app/history', label: 'Analysis History', icon: History },
    { to: '/app/account', label: 'Account & Privacy', icon: Settings },
  ],
  recruiter: [
    { to: '/app', label: 'Overview', icon: LayoutDashboard },
    { to: '/app/jobs', label: 'Jobs & Screening', icon: Users },
    { to: '/app/jobs/new', label: 'Create Job', icon: PlusCircle },
    { to: '/app/screenings', label: 'Screening History', icon: History },
    { to: '/app/account', label: 'Account & Privacy', icon: Settings },
  ],
};

const segmentLabels: Record<string, string> = {
  overview: 'Overview',
  upload: 'Analyze resume',
  resumes: 'My resumes',
  analysis: 'Analysis',
  'job-matches': 'Job matches',
  'skill-gaps': 'Skill gaps',
  compare: 'Compare analyses',
  history: 'Analysis history',
  coach: 'Career coach',
  roadmap: 'Career roadmap',
  account: 'Account & privacy',
  jobs: 'Jobs',
  screenings: 'Screening history',
};

function Breadcrumbs() {
  const location = useLocation();
  const segment = location.pathname.split('/').filter(Boolean)[1] || 'overview';
  const label = segmentLabels[segment] ?? segment.replaceAll('-', ' ');
  // Each workspace page gets its own browser tab title (also read by screen readers)
  useEffect(() => {
    document.title = `${label} · TalentSync AI`;
  }, [label]);
  return (
    <nav aria-label="Breadcrumb" className="breadcrumbs">
      <Link to="/app">Workspace</Link>
      <span aria-hidden="true">/</span>
      <span aria-current="page">{label}</span>
    </nav>
  );
}

function initials(name: string) {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase())
    .join('');
}

export function AppLayout() {
  const { theme, toggleTheme } = useTheme();
  const { user, signOut } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [navOpen, setNavOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);

  // Close the mobile navigation and the profile menu after navigating
  useEffect(() => {
    setNavOpen(false);
    setMenuOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    if (!menuOpen) return;
    function onKey(event: KeyboardEvent) {
      if (event.key === 'Escape') setMenuOpen(false);
    }
    function onClick(event: MouseEvent) {
      if (menuRef.current && !menuRef.current.contains(event.target as Node)) setMenuOpen(false);
    }
    document.addEventListener('keydown', onKey);
    document.addEventListener('mousedown', onClick);
    return () => {
      document.removeEventListener('keydown', onKey);
      document.removeEventListener('mousedown', onClick);
    };
  }, [menuOpen]);

  if (!user) return null;

  async function handleSignOut() {
    await signOut();
    navigate('/auth/login', { replace: true });
  }

  return (
    <div className={`app-shell${navOpen ? ' nav-open' : ''}${sidebarCollapsed ? ' sidebar-collapsed' : ''}`}>
      <a className="skip-link" href="#main-content">Skip to main content</a>
      <aside className="sidebar" id="app-navigation">
        <div className="sidebar-brand-row">
          <BrandLogo className="sidebar-brand" />
          <Button aria-label={sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'} className="sidebar-collapse" onClick={() => setSidebarCollapsed((value) => !value)} size="icon" title={sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'} variant="ghost">
            {sidebarCollapsed ? <ChevronsRight size={18} /> : <ChevronsLeft size={18} />}
          </Button>
        </div>
        <p className="sidebar-role">{user.role === 'recruiter' ? 'Recruiter workspace' : 'Candidate workspace'}</p>
        <nav className="sidebar-nav" aria-label="Application navigation">
          {navItems[user.role].map((item) => (
            <NavLink
              className={({ isActive }) =>
                isActive && !(item.to === '/app/jobs' && location.pathname === '/app/jobs/new') ? 'sidebar-link active' : 'sidebar-link'
              }
              end={item.to === '/app' || item.to === '/app/analysis' || item.to === '/app/jobs/new'}
              key={item.to}
              to={item.to}
              aria-label={sidebarCollapsed ? item.label : undefined}
              title={sidebarCollapsed ? item.label : undefined}
            >
              {({ isActive }) => {
                const active = isActive && !(item.to === '/app/jobs' && location.pathname === '/app/jobs/new');
                return <>
                  {active && <span className="sidebar-active-indicator" />}
                  <item.icon size={18} aria-hidden="true" />
                  <span>{item.label}</span>
                </>;
              }}
            </NavLink>
          ))}
        </nav>
      </aside>
      {navOpen && <div className="nav-backdrop" onClick={() => setNavOpen(false)} />}
      <div className="workspace">
        <header className="topbar">
          <div className="mobile-menu">
            <Button
              aria-controls="app-navigation"
              aria-expanded={navOpen}
              aria-label={navOpen ? 'Close navigation' : 'Open navigation'}
              onClick={() => setNavOpen((open) => !open)}
              size="icon"
              variant="ghost"
            >
              {navOpen ? <X size={20} /> : <Menu size={20} />}
            </Button>
          </div>
          <Breadcrumbs />
          <div className="topbar-actions">
            <Button aria-label={theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'} onClick={toggleTheme} size="icon" variant="ghost">
              <Moon size={18} />
            </Button>
            <div className="profile-wrap" ref={menuRef}>
              <button
                aria-expanded={menuOpen}
                aria-haspopup="menu"
                className="profile-menu"
                onClick={() => setMenuOpen((open) => !open)}
                type="button"
              >
                <span className="avatar" aria-hidden="true">{initials(user.display_name)}</span>
                <span className="profile-name">{user.display_name}</span>
                <span className="sr-only">{', account menu'}</span>
                <ChevronDown aria-hidden="true" size={16} />
              </button>
              {menuOpen && (
                <div className="profile-dropdown" role="menu">
                  <p className="profile-email">{user.email}</p>
                  <Link role="menuitem" to="/app/account">
                    <Settings size={16} /> Account & Privacy
                  </Link>
                  <button onClick={handleSignOut} role="menuitem" type="button">
                    <LogOut size={16} /> Sign out
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>
        <main
            className="workspace-content"
            id="main-content"
            key={location.pathname}
            tabIndex={-1}
          >
            <Suspense fallback={<Skeleton className="skeleton-card" />}>
              <Outlet />
            </Suspense>
          </main>
        <footer className="app-footer">
          TalentSync scores are decision-support signals, not hiring decisions.
        </footer>
      </div>
    </div>
  );
}
