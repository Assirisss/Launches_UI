import React from "react";
import { AbsoluteFill, Sequence, useVideoConfig } from "remotion";
import { BrandedIntro } from "../components/BrandedIntro";
import { BrandedOutro } from "../components/BrandedOutro";
import { ScreenRecording } from "../components/ScreenRecording";
import { TextAnnotation } from "../components/TextAnnotation";

const INTRO_SECONDS = 3;
const OUTRO_SECONDS = 2;

export const ExpertAnalysis: React.FC = () => {
  const { fps, durationInFrames } = useVideoConfig();

  const introFrames = INTRO_SECONDS * fps;
  const outroFrames = OUTRO_SECONDS * fps;
  const recordingFrames = durationInFrames - introFrames - outroFrames;

  return (
    <AbsoluteFill>
      {/* Intro */}
      <Sequence durationInFrames={introFrames} premountFor={fps}>
        <BrandedIntro title="AI-анализ экспертов" tag="Эксперты" />
      </Sequence>

      {/* Screen recording */}
      <Sequence from={introFrames} durationInFrames={recordingFrames} premountFor={fps}>
        <ScreenRecording src="recordings/expert-analysis.mp4" />
        <TextAnnotation
          text="Вставьте ссылку на канал"
          x={100}
          y={800}
          startFrame={Math.round(1 * fps)}
          durationFrames={Math.round(3 * fps)}
        />
        <TextAnnotation
          text="AI-профиль готов"
          x={100}
          y={800}
          startFrame={Math.round(recordingFrames - 5 * fps)}
          durationFrames={Math.round(3 * fps)}
        />
      </Sequence>

      {/* Outro */}
      <Sequence from={durationInFrames - outroFrames} durationInFrames={outroFrames} premountFor={fps}>
        <BrandedOutro />
      </Sequence>
    </AbsoluteFill>
  );
};
