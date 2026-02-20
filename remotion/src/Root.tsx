import React from "react";
import { Composition } from "remotion";
import { HeroOverview } from "./compositions/HeroOverview";
import { ExpertAnalysis } from "./compositions/ExpertAnalysis";
import { OfferGeneration } from "./compositions/OfferGeneration";
import { PostGeneration } from "./compositions/PostGeneration";
import { ObjectionsHandling } from "./compositions/ObjectionsHandling";
import { ExpertSearch } from "./compositions/ExpertSearch";

const FPS = 30;
const WIDTH = 1920;
const HEIGHT = 1080;

export const RemotionRoot: React.FC = () => {
  return (
    <>
      {/* Hero: ~60s (intro 3s + 5 clips * 4s with transitions + outro 2s) */}
      <Composition
        id="HeroOverview"
        component={HeroOverview}
        durationInFrames={60 * FPS}
        fps={FPS}
        width={WIDTH}
        height={HEIGHT}
      />

      {/* Feature demos: ~30s each (intro 3s + recording ~25s + outro 2s) */}
      <Composition
        id="ExpertAnalysis"
        component={ExpertAnalysis}
        durationInFrames={30 * FPS}
        fps={FPS}
        width={WIDTH}
        height={HEIGHT}
      />

      <Composition
        id="OfferGeneration"
        component={OfferGeneration}
        durationInFrames={30 * FPS}
        fps={FPS}
        width={WIDTH}
        height={HEIGHT}
      />

      <Composition
        id="PostGeneration"
        component={PostGeneration}
        durationInFrames={30 * FPS}
        fps={FPS}
        width={WIDTH}
        height={HEIGHT}
      />

      <Composition
        id="ObjectionsHandling"
        component={ObjectionsHandling}
        durationInFrames={25 * FPS}
        fps={FPS}
        width={WIDTH}
        height={HEIGHT}
      />

      <Composition
        id="ExpertSearch"
        component={ExpertSearch}
        durationInFrames={30 * FPS}
        fps={FPS}
        width={WIDTH}
        height={HEIGHT}
      />
    </>
  );
};
