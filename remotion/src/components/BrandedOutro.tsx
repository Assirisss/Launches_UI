import React from "react";
import {
  AbsoluteFill,
  useCurrentFrame,
  useVideoConfig,
  interpolate,
  spring,
} from "remotion";
import { loadFont } from "@remotion/google-fonts/Inter";
import { COLORS, GRADIENT } from "../lib/colors";

const { fontFamily } = loadFont("normal", {
  weights: ["400", "600", "700"],
  subsets: ["latin", "cyrillic"],
});

export const BrandedOutro: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Fade in from dark
  const fadeIn = interpolate(frame, [0, 0.4 * fps], [0, 1], {
    extrapolateRight: "clamp",
  });

  // Logo springs in
  const logoScale = spring({
    frame,
    fps,
    delay: 0.2 * fps,
    config: { damping: 12 },
  });

  // CTA text
  const ctaOpacity = interpolate(frame, [0.4 * fps, 0.7 * fps], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const ctaY = interpolate(
    spring({ frame, fps, delay: 0.4 * fps, config: { damping: 200 } }),
    [0, 1],
    [30, 0]
  );

  return (
    <AbsoluteFill
      style={{
        background: COLORS.bg,
        justifyContent: "center",
        alignItems: "center",
        fontFamily,
        opacity: fadeIn,
      }}
    >
      {/* Gradient glow */}
      <div
        style={{
          position: "absolute",
          width: 500,
          height: 500,
          borderRadius: "50%",
          background: `radial-gradient(circle, rgba(0,122,255,0.12), transparent 70%)`,
          filter: "blur(50px)",
        }}
      />

      {/* Logo */}
      <div
        style={{
          display: "flex",
          alignItems: "center",
          gap: 14,
          marginBottom: 28,
          transform: `scale(${logoScale})`,
        }}
      >
        <div
          style={{
            width: 48,
            height: 48,
            borderRadius: 12,
            background: GRADIENT,
          }}
        />
        <span
          style={{
            fontSize: 32,
            fontWeight: 700,
            color: COLORS.text,
          }}
        >
          Launches UI
        </span>
      </div>

      {/* CTA text */}
      <div
        style={{
          opacity: ctaOpacity,
          transform: `translateY(${ctaY}px)`,
          textAlign: "center",
        }}
      >
        <div
          style={{
            fontSize: 28,
            fontWeight: 600,
            color: COLORS.text,
            marginBottom: 12,
          }}
        >
          Попробуйте бесплатно
        </div>
        <div
          style={{
            fontSize: 18,
            color: COLORS.textSecondary,
          }}
        >
          launches-ui.com
        </div>
      </div>
    </AbsoluteFill>
  );
};
