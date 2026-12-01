import { ArrowUpRight, Sparkles } from 'lucide-react';
import { Outlet } from 'react-router-dom';
import { BrandLogo } from '@/components/brand/BrandLogo';

export function AuthLayout() {
  return (
    <div className="auth-shell">
      <a className="skip-link" href="#main-content">Skip to main content</a>
      <section className="auth-panel">
        <BrandLogo />
        <div className="auth-visual">
          <div className="auth-orbit auth-orbit-one" />
          <div className="auth-orbit auth-orbit-two" />
          <img src="/brand/talentsync-orbital-mark.png" alt="" aria-hidden="true" />
          <span className="auth-float auth-float-top"><Sparkles size={15} /> Skills, connected</span>
          <span className="auth-float auth-float-bottom">Human potential <ArrowUpRight size={15} /></span>
        </div>
        <div className="auth-copy">
          <p className="auth-eyebrow">AI-powered screening</p>
          <p className="auth-headline">Make every next step count.</p>
          <span>Semantic matching, ATS intelligence, and career guidance in one focused workspace.</span>
        </div>
        <p className="auth-legal">Thoughtful hiring starts with clearer signals.</p>
      </section>
      <main className="auth-form-wrap" id="main-content" tabIndex={-1}>
        <Outlet />
      </main>
    </div>
  );
}
