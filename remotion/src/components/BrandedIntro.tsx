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

type BrandedIntroProps = {
  title: string;
  tag: string;
};

export const BrandedIntro: React.FC<BrandedIntroProps> = ({ title, tag }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Logo scale: spring entrance
  const logoScale = spring({ frame, fps, config: { damping: 12 } });

  // Logo opacity
  const logoOpacity = interpolate(frame, [0, 0.3 * fps], [0, 1], {
    extrapolateRight: "clamp",
  });

  // Title slides up
  const titleY = interpolate(
    spring({ frame, fps, delay: 0.3 * fps, config: { damping: 200 } }),
    [0, 1],
    [40, 0]
  );
  const titleOpacity = interpolate(frame, [0.3 * fps, 0.6 * fps], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  // Tag pill fades in
  const tagOpacity = interpolate(frame, [0.5 * fps, 0.8 * fps], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const tagScale = spring({
    frame,
    fps,
    delay: 0.5 * fps,
    config: { damping: 15 },
  });

  // Fade out at the end (last 0.5s of 3s intro = frames 75-90 at 30fps)
  const fadeOut = interpolate(frame, [2.5 * fps, 3 * fps], [1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <AbsoluteFill
      style={{
        background: COLORS.bg,
        justifyContent: "center",
        alignItems: "center",
        fontFamily,
        opacity: fadeOut,
      }}
    >
      {/* Gradient glow */}
      <div
        style={{
          position: "absolute",
          width: 600,
          height: 600,
          borderRadius: "50%",
          background: `radial-gradient(circle, rgba(0,122,255,0.15), transparent 70%)`,
          filter: "blur(60px)",
        }}
      />

      {/* Logo */}
      <div
        style={{
          display: "flex",
          alignItems: "center",
          gap: 16,
          marginBottom: 32,
          opacity: logoOpacity,
          transform: `scale(${logoScale})`,
        }}
      >
        <div
          style={{
            width: 56,
            height: 56,
            borderRadius: 14,
            background: GRADIENT,
          }}
        />
        <span
          style={{
            fontSize: 36,
            fontWeight: 700,
            color: COLORS.text,
          }}
        >
          Launches UI
        </span>
      </div>

      {/* Title */}
      <div
        style={{
          fontSize: 52,
          fontWeight: 700,
          color: COLORS.text,
          textAlign: "center",
          opacity: titleOpacity,
          transform: `translateY(${titleY}px)`,
          maxWidth: 900,
          lineHeight: 1.2,
        }}
      >
        {title}
      </div>

      {/* Tag pill */}
      <div
        style={{
          marginTop: 24,
          padding: "8px 24px",
          borderRadius: 980,
          background: "rgba(0,122,255,0.15)",
          color: COLORS.accent,
          fontSize: 18,
          fontWeight: 600,
          textTransform: "uppercase",
          letterSpacing: "0.06em",
          opacity: tagOpacity,
          transform: `scale(${tagScale})`,
        }}
      >
        {tag}
      </div>
    </AbsoluteFill>
  );
};
