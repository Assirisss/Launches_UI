import React from "react";
import { AbsoluteFill, staticFile, useVideoConfig } from "remotion";
import { Video } from "@remotion/media";

type ScreenRecordingProps = {
  src: string;
  trimBefore?: number;
  trimAfter?: number;
  playbackRate?: number;
};

export const ScreenRecording: React.FC<ScreenRecordingProps> = ({
  src,
  trimBefore,
  trimAfter,
  playbackRate = 1,
}) => {
  const { fps } = useVideoConfig();

  return (
    <AbsoluteFill style={{ background: "#0a0a0a" }}>
      <Video
        src={staticFile(src)}
        style={{
          width: "100%",
          height: "100%",
          objectFit: "contain",
        }}
        muted
        trimBefore={trimBefore !== undefined ? trimBefore * fps : undefined}
        trimAfter={trimAfter !== undefined ? trimAfter * fps : undefined}
        playbackRate={playbackRate}
      />
    </AbsoluteFill>
  );
};
