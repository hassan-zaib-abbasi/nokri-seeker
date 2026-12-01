import { cssVar } from '@/shared/theme/tokens';
import { env } from '@/shared/config/env';

type LogoVariant = 'target' | 'lens';

interface LogoProps {
  variant?: LogoVariant;
  height?: number;
  title?: string;
}

const WORDMARK_FONT = "Poppins, 'Segoe UI', system-ui, sans-serif";

/** Option A: target-ring mark + wordmark. */
const TargetLogo = ({ height, title }: Required<Omit<LogoProps, 'variant'>>) => (
  <svg height={height} viewBox="0 0 284 48" role="img" aria-label={title}>
    <title>{title}</title>
    <circle cx="24" cy="24" r="19" fill="none" stroke={cssVar('logoPrimary')} strokeWidth="5" />
    <circle cx="24" cy="24" r="9" fill="none" stroke={cssVar('logoAccent')} strokeWidth="5" />
    <circle cx="24" cy="24" r="3" fill={cssVar('logoPrimary')} />
    <text
      x="54"
      y="33"
      fontFamily={WORDMARK_FONT}
      fontSize="28"
      fontWeight="700"
      letterSpacing="-0.5"
      fill={cssVar('logoPrimary')}
    >
      Nokri
      <tspan fill={cssVar('logoAccent')} fontWeight="600">
        {' '}
        Seeker
      </tspan>
    </text>
  </svg>
);

/** Option B: magnifier monogram + title-case wordmark. */
const LensLogo = ({ height, title }: Required<Omit<LogoProps, 'variant'>>) => (
  <svg height={height} viewBox="0 0 280 48" role="img" aria-label={title}>
    <title>{title}</title>
    <rect x="2" y="2" width="44" height="44" rx="12" fill={cssVar('logoPrimary')} />
    <circle cx="21" cy="21" r="10" fill="none" stroke={cssVar('surface')} strokeWidth="4.5" />
    <line
      x1="28.5"
      y1="28.5"
      x2="37"
      y2="37"
      stroke={cssVar('logoAccent')}
      strokeWidth="5"
      strokeLinecap="round"
    />
    <text
      x="58"
      y="33"
      fontFamily={WORDMARK_FONT}
      fontSize="27"
      fontWeight="700"
      fill={cssVar('logoPrimary')}
    >
      Nokri
      <tspan fontWeight="400" fill={cssVar('logoAccent')}>
        {' '}
        Seeker
      </tspan>
    </text>
  </svg>
);

export const Logo = ({ variant = env.logoVariant, height = 32, title = env.appName }: LogoProps) =>
  variant === 'lens' ? (
    <LensLogo height={height} title={title} />
  ) : (
    <TargetLogo height={height} title={title} />
  );
