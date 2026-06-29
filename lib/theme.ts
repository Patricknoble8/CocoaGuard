/**
 * Application theme configuration.
 * Light mode only for now — extend with dark tokens when needed.
 */
export const themeConfig = {
  mode: "light" as const,
  defaultRadius: "0.625rem",
  fontFamily: {
    sans: "var(--font-geist-sans)",
    mono: "var(--font-geist-mono)",
  },
} as const;

export type ThemeMode = (typeof themeConfig)["mode"];
