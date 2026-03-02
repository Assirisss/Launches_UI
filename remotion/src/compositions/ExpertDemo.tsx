import {AbsoluteFill} from 'remotion';
import {TransitionSeries, linearTiming} from '@remotion/transitions';
import {slide} from '@remotion/transitions/slide';
import {fade} from '@remotion/transitions/fade';
import {ExpertTable} from '../scenes/ExpertTable';
import {ExpertAnalysis} from '../scenes/ExpertAnalysis';
import {OfferSection} from '../scenes/OfferSection';
import {AutoSearch} from '../scenes/AutoSearch';
import {ObjectionScene} from '../scenes/ObjectionScene';

// Scene durations (frames at 30fps) — ×0.833 for 20% speedup
// Total with transitions: 100 + 138 + 100 + 125 + 125 - 12*4 = 540 + 22 padding = 562
const SCENE_1_DURATION = 100; // ~3.3s - Expert table
const SCENE_2_DURATION = 138; // ~4.6s - Analysis cards
const SCENE_3_DURATION = 100; // ~3.3s - Offer section
const SCENE_4_DURATION = 125; // ~4.2s - Auto search
const SCENE_5_DURATION = 125; // ~4.2s - Objection handling
const TRANSITION_1_DURATION = 12; // slide transition
const TRANSITION_2_DURATION = 12; // fade transition
const TRANSITION_3_DURATION = 12; // slide transition
const TRANSITION_4_DURATION = 12; // fade transition

export const ExpertDemo: React.FC = () => {
	return (
		<AbsoluteFill style={{backgroundColor: '#0a0a0a'}}>
			<TransitionSeries>
				{/* Scene 1: Expert Table */}
				<TransitionSeries.Sequence durationInFrames={SCENE_1_DURATION}>
					<ExpertTable />
				</TransitionSeries.Sequence>

				{/* Transition 1: Slide from right */}
				<TransitionSeries.Transition
					presentation={slide({direction: 'from-right'})}
					timing={linearTiming({durationInFrames: TRANSITION_1_DURATION})}
				/>

				{/* Scene 2: Expert Analysis */}
				<TransitionSeries.Sequence durationInFrames={SCENE_2_DURATION}>
					<ExpertAnalysis />
				</TransitionSeries.Sequence>

				{/* Transition 2: Fade */}
				<TransitionSeries.Transition
					presentation={fade()}
					timing={linearTiming({durationInFrames: TRANSITION_2_DURATION})}
				/>

				{/* Scene 3: Offer Section */}
				<TransitionSeries.Sequence durationInFrames={SCENE_3_DURATION}>
					<OfferSection />
				</TransitionSeries.Sequence>

				{/* Transition 3: Slide from right */}
				<TransitionSeries.Transition
					presentation={slide({direction: 'from-right'})}
					timing={linearTiming({durationInFrames: TRANSITION_3_DURATION})}
				/>

				{/* Scene 4: Auto Search */}
				<TransitionSeries.Sequence durationInFrames={SCENE_4_DURATION}>
					<AutoSearch />
				</TransitionSeries.Sequence>

				{/* Transition 4: Fade */}
				<TransitionSeries.Transition
					presentation={fade()}
					timing={linearTiming({durationInFrames: TRANSITION_4_DURATION})}
				/>

				{/* Scene 5: Objection Handling */}
				<TransitionSeries.Sequence durationInFrames={SCENE_5_DURATION}>
					<ObjectionScene />
				</TransitionSeries.Sequence>
			</TransitionSeries>
		</AbsoluteFill>
	);
};
