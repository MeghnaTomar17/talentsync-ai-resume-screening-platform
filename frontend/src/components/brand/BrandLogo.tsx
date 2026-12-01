import { Link } from 'react-router-dom';

type BrandLogoProps = {
  variant?: 'wordmark' | 'mark';
  className?: string;
  to?: string;
};

export function BrandLogo({ variant = 'wordmark', className = '', to = '/' }: BrandLogoProps) {
  const image = variant === 'wordmark' ? (
    <img className="brand-image brand-image-wordmark" src="/brand/talentsync-neon-wordmark.png" alt="TalentSync AI" />
  ) : (
    <img className="brand-image brand-image-mark" src="/brand/talentsync-orbital-mark.png" alt="" aria-hidden="true" />
  );

  return (
    <Link className={`brand-logo ${className}`.trim()} to={to} aria-label="TalentSync AI home">
      {image}
    </Link>
  );
}
