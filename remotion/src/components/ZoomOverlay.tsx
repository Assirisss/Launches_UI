import React from "react";
import {
  AbsoluteFill,
  useCurrentFrame,
  useVideoConfig,
  interpolate,
  Easing,
} from "remotion";

type ZoomOverlayProps = {
  /** Frame to start zooming in */
  startFrame: number;
  /** How many frames to hold the zoom */
  holdFrames: number;
  /** Zoom scale factor (e.g. 2 = 2x zoom) */
  scale?: number;
  /** X position to zoom into (0-1, where 0.5 = center) */
  focusX?: number;
  /** Y position to zoom into (0-1, where 0.5 = center) */
  focusY?: number;
  children: React.ReactNode;
};

export const ZoomOverlay: React.FC<ZoomOverlayProps> = ({
  startFrame,
  holdFrames,
  scale = 2,
  focusX = 0.5,
  focusY = 0.5,
  children,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const zoomInDuration = Math.round(0.5 * fps);
  const zoomOutDuration = Math.round(0.5 * fps);
  const endFrame = startFrame + zoomInDuration + holdFrames + zoomOutDuration;

  // Zoom in
  const zoomIn = interpolate(
    frame,
    [startFrame, startFrame + zoomInDuration],
    [1, scale],
    {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
      easing: Easing.inOut(Easing.quad),
    }
  );

  // Zoom out
  const zoomOut = interpolate(
    frame,
    [endFrame - zoomOutDuration, endFrame],
    [scale, 1],
    {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
      easing: Easing.inOut(Easing.quad),
    }
  );

  // Combine: use zoomIn during the zoom-in phase, scale during hold, zoomOut during zoom-out
  let currentScale: number;
  if (frame < startFrame) {
    currentScale = 1;
  } else if (frame < startFrame + zoomInDuration) {
    currentScale = zoomIn;
  } else if (frame < endFrame - zoomOutDuration) {
    currentScale = scale;
  } else if (frame < endFrame) {
    currentScale = zoomOut;
  } else {
    currentScale = 1;
  }

  // Calculate translation to zoom towards focus point
  const translateX = interpolate(currentScale, [1, scale], [0, (0.5 - focusX) * 100]);
  const translateY = interpolate(currentScale, [1, scale], [0, (0.5 - focusY) * 100]);

  return (
    <AbsoluteFill
      style={{
        transform: `scale(${currentScale}) translate(${translateX}%, ${translateY}%)`,
        transformOrigin: "center center",
      }}
    >
      {children}
    </AbsoluteFill>
  );
};
