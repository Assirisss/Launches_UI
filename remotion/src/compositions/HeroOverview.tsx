import React from "react";
import {
  AbsoluteFill,
  Sequence,
  useVideoConfig,
  interpolate,
  useCurrentFrame,
} from "remotion";
import { TransitionSeries, linearTiming } from "@remotion/transitions";
import { fade } from "@remotion/transitions/fade";
import { BrandedIntro } from "../components/BrandedIntro";
import { BrandedOutro } from "../components/BrandedOutro";
import { ScreenRecording } from "../components/ScreenRecording";
import { COLORS } from "../lib/colors";
import { loadFont } from "@remotion/google-fonts/Inter";

const { fontFamily } = loadFont("normal", {
  weights: ["600"],
  subsets: ["latin", "cyrillic"],
});

/** Each clip: 4 seconds of recording with a label overlay */
const clips = [
  { src: "recordings/expert-analysis.mp4", label: "Анализ экспертов", trim: 5 },
  { src: "recordings/offer-generation.mp4", label: "Генерация офферов", trim: 3 },
  { src: "recordings/post-generation.mp4", label: "AI-генератор постов", trim: 3 },
  { src: "recordings/objections.mp4", label: "Отработка возражений", trim: 3 },
  { src: "recordings/expert-search.mp4", label: "Поиск экспертов", trim: 5 },
];

const ClipLabel: React.FC<{ label: string }> = ({ label }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const opacity = interpolate(frame, [0, 0.3 * fps], [0, 1], {
    extrapolateRight: "clamp",
  });

  return (
    <div
      style={{
        position: "absolute",
        bottom: 60,
        left: 60,
        padding: "12px 24px",
        borderRadius: 12,
        background: "rgba(0, 0, 0, 0.7)",
        backdropFilter: "blur(10px)",
        color: COLORS.text,
        fontSize: 28,
        fontWeight: 600,
        fontFamily,
        opacity,
      }}
    >
      {label}
    </div>
  );
};

export const HeroOverview: React.FC = () => {
  const { fps, durationInFrames } = useVideoConfig();

  const introFrames = 3 * fps; // 3 seconds
  const outroFrames = 2 * fps; // 2 seconds
  const clipDuration = 4 * fps; // 4 seconds per clip
  const transitionDuration = Math.round(0.5 * fps); // 0.5s fade between clips

  return (
    <AbsoluteFill>
      {/* Intro */}
      <Sequence durationInFrames={introFrames} premountFor={fps}>
        <BrandedIntro title="Платформа для продюсеров запусков" tag="Обзор" />
      </Sequence>

      {/* Montage of clips with fade transitions */}
      <Sequence from={introFrames} durationInFrames={durationInFrames - introFrames - outroFrames} premountFor={fps}>
        <TransitionSeries>
          {clips.map((clip, i) => (
            <React.Fragment key={clip.src}>
              {i > 0 && (
                <TransitionSeries.Transition
                  presentation={fade()}
                  timing={linearTiming({ durationInFrames: transitionDuration })}
                />
              )}
              <TransitionSeries.Sequence durationInFrames={clipDuration}>
                <AbsoluteFill>
                  <ScreenRecording
                    src={clip.src}
                    trimBefore={clip.trim}
                    trimAfter={clip.trim + 4}
                  />
                  <ClipLabel label={clip.label} />
                </AbsoluteFill>
              </TransitionSeries.Sequence>
            </React.Fragment>
          ))}
        </TransitionSeries>
      </Sequence>

      {/* Outro */}
      <Sequence from={durationInFrames - outroFrames} durationInFrames={outroFrames} premountFor={fps}>
        <BrandedOutro />
      </Sequence>
    </AbsoluteFill>
  );
};
