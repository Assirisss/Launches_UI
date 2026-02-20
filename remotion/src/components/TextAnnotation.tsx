import React from "react";
import {
  useCurrentFrame,
  useVideoConfig,
  interpolate,
  spring,
} from "remotion";
import { COLORS } from "../lib/colors";

type TextAnnotationProps = {
  text: string;
  x: number;
  y: number;
  startFrame: number;
  durationFrames: number;
  fontSize?: number;
};

export const TextAnnotation: React.FC<TextAnnotationProps> = ({
  text,
  x,
  y,
  startFrame,
  durationFrames,
  fontSize = 20,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Only visible within the frame range
  if (frame < startFrame || frame > startFrame + durationFrames) {
    return null;
  }

  const localFrame = frame - startFrame;

  // Spring entrance
  const entrance = spring({
    frame: localFrame,
    fps,
    config: { damping: 15, stiffness: 150 },
  });

  // Fade out at end
  const fadeOut = interpolate(
    localFrame,
    [durationFrames - 0.3 * fps, durationFrames],
    [1, 0],
    {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    }
  );

  const translateY = interpolate(entrance, [0, 1], [20, 0]);

  return (
    <div
      style={{
        position: "absolute",
        left: x,
        top: y,
        padding: "8px 16px",
        borderRadius: 8,
        background: "rgba(0, 122, 255, 0.9)",
        color: COLORS.text,
        fontSize,
        fontWeight: 600,
        whiteSpace: "nowrap",
        opacity: entrance * fadeOut,
        transform: `translateY(${translateY}px)`,
        boxShadow: "0 4px 20px rgba(0,0,0,0.4)",
      }}
    >
      {text}
    </div>
  );
};
