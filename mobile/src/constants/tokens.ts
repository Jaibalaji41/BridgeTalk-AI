/**
 * BridgeTalk AI Design System Tokens
 *
 * Aesthetic: Deep Midnight Ocean / Sapphire Slate with luminous Cyan-Teal
 * and warm Indigo accents — crafted for uncluttered real-time voice/video calls
 * and high-legibility translated captions across Indic & Latin scripts.
 */

export const Colors = {
  // Brand & Primary Accents
  brandPrimary: '#2563EB',       // Sapphire Blue
  brandSecondary: '#0EA5E9',     // Bridge Cyan
  brandTeal: '#14B8A6',          // Live Translation Teal
  brandIndigo: '#4F46E5',        // Deep Gradient Indigo

  // Gradients
  gradientHero: ['#0B1220', '#13213D', '#17345E'] as const,
  gradientPrimary: ['#2563EB', '#0EA5E9'] as const,
  gradientCallVoice: ['#09101D', '#10243E', '#0D2F42'] as const,
  gradientCallVideo: ['#070B14', '#111B2E'] as const,
  gradientAccentSoft: ['rgba(37, 99, 235, 0.16)', 'rgba(20, 184, 166, 0.14)'] as const,

  // Surfaces (Dark-first premium communication palette)
  background: '#090E1A',
  surface: '#111827',
  surfaceElevated: '#182235',
  surfaceSubtle: '#1E293B',
  surfaceGlass: 'rgba(17, 24, 39, 0.78)',

  // Text
  textPrimary: '#F8FAFC',
  textSecondary: '#94A3B8',
  textMuted: '#64748B',
  textOnBrand: '#FFFFFF',

  // Borders & Dividers
  border: 'rgba(148, 163, 184, 0.16)',
  borderStrong: 'rgba(148, 163, 184, 0.28)',

  // Semantic Status
  success: '#10B981',
  successSoft: 'rgba(16, 185, 129, 0.16)',
  warning: '#F59E0B',
  warningSoft: 'rgba(245, 158, 11, 0.16)',
  danger: '#EF4444',
  dangerSoft: 'rgba(239, 68, 68, 0.18)',
  info: '#38BDF8',
  infoSoft: 'rgba(56, 189, 248, 0.16)',
} as const;

export const Spacing = {
  xxs: 4,
  xs: 8,
  sm: 12,
  md: 16,
  lg: 20,
  xl: 24,
  xxl: 32,
  xxxl: 44,
} as const;

export const Radii = {
  xs: 8,
  sm: 12,
  md: 16,
  lg: 20,
  xl: 28,
  full: 9999,
} as const;

export const Typography = {
  display: {
    fontSize: 30,
    lineHeight: 38,
    fontWeight: '700' as const,
    letterSpacing: -0.6,
  },
  title: {
    fontSize: 22,
    lineHeight: 28,
    fontWeight: '700' as const,
    letterSpacing: -0.3,
  },
  heading: {
    fontSize: 18,
    lineHeight: 24,
    fontWeight: '600' as const,
    letterSpacing: -0.2,
  },
  body: {
    fontSize: 15,
    lineHeight: 22,
    fontWeight: '400' as const,
  },
  bodyMedium: {
    fontSize: 15,
    lineHeight: 22,
    fontWeight: '500' as const,
  },
  label: {
    fontSize: 13,
    lineHeight: 18,
    fontWeight: '600' as const,
    letterSpacing: 0.2,
  },
  caption: {
    fontSize: 12,
    lineHeight: 16,
    fontWeight: '400' as const,
  },
} as const;

export const Shadows = {
  card: {
    shadowColor: '#000000',
    shadowOffset: { width: 0, height: 8 },
    shadowOpacity: 0.24,
    shadowRadius: 16,
    elevation: 6,
  },
  floating: {
    shadowColor: '#0EA5E9',
    shadowOffset: { width: 0, height: 6 },
    shadowOpacity: 0.28,
    shadowRadius: 14,
    elevation: 8,
  },
} as const;
