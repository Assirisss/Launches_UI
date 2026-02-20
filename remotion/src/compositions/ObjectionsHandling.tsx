import React from "react";
import { AbsoluteFill, Sequence, useVideoConfig } from "remotion";
import { BrandedIntro } from "../components/BrandedIntro";
import { BrandedOutro } from "../components/BrandedOutro";
import { ScreenRecording } from "../components/ScreenRecording";
import { TextAnnotation } from "../components/TextAnnotation";

const INTRO_SECONDS = 3;
const OUTRO_SECONDS = 2;

export const ObjectionsHandling: React.FC = () => {
  const { fps, durationInFrames } = useVideoConfig();

  const introFrames = INTRO_SECONDS * fps;
  const outroFrames = OUTRO_SECONDS * fps;
  const recordingFrames = durationInFrames - introFrames - outroFrames;

  return (
    <AbsoluteFill>
      {/* Intro */}
      <Sequence durationInFrames={introFrames} premountFor={fps}>
        <BrandedIntro title="Отработка возражений" tag="Продажи" />
      </Sequence>

      {/* Screen recording */}
      <Sequence from={introFrames} durationInFrames={recordingFrames} premountFor={fps}>
        <ScreenRecording src="recordings/objections.mp4" />
        <TextAnnotation
          text="Введите возражение"
          x={100}
          y={800}
          startFrame={Math.round(1 * fps)}
          durationFrames={Math.round(3 * fps)}
        />
        <TextAnnotation
          text="AI-ответ готов"
          x={100}
          y={800}
          startFrame={Math.round(recordingFrames - 4 * fps)}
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
