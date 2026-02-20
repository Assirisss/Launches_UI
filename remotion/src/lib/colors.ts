export const COLORS = {
  bg: "#0a0a0a",
  surface: "rgba(28, 28, 30, 0.7)",
  accent: "#007aff",
  accentPurple: "#5856d6",
  text: "#ffffff",
  textSecondary: "#86868b",
  border: "rgba(255, 255, 255, 0.1)",
} as const;

export const GRADIENT = `linear-gradient(135deg, ${COLORS.accent}, ${COLORS.accentPurple})`;
