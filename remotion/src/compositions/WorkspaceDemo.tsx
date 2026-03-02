import {AbsoluteFill} from 'remotion';
import {TransitionSeries, linearTiming} from '@remotion/transitions';
import {slide} from '@remotion/transitions/slide';
import {fade} from '@remotion/transitions/fade';
import {WorkspaceOverview} from '../scenes/workspace/WorkspaceOverview';
import {ContentPlanScene} from '../scenes/workspace/ContentPlanScene';
import {PostWriterScene} from '../scenes/workspace/PostWriterScene';
import {TelegramBotScene} from '../scenes/workspace/TelegramBotScene';
import {CustDevScene} from '../scenes/workspace/CustDevScene';
import {EconomicsScene} from '../scenes/workspace/EconomicsScene';
import {KnowledgeBaseScene} from '../scenes/workspace/KnowledgeBaseScene';

// Scene durations (frames at 30fps) — ×0.833 for 20% speedup
// Total raw: 100+88+125+112+112+100+125 = 762
// Transitions: 6 × 12 = 72
// Effective: 762 - 72 = 690 frames (~23.0s)
const SCENE_0_DURATION = 100; // 3.3s - Workspace Overview
const SCENE_1_DURATION = 88;  // 2.9s - Content Plan (-30%)
const SCENE_2_DURATION = 125; // 4.2s - Post Writer
const SCENE_3_DURATION = 112; // 3.7s - Telegram Bot
const SCENE_4_DURATION = 112; // 3.7s - CustDev
const SCENE_5_DURATION = 100; // 3.3s - Economics
const SCENE_6_DURATION = 125; // 4.2s - Knowledge Base
const TRANSITION_DURATION = 12;

export const WorkspaceDemo: React.FC = () => {
	return (
		<AbsoluteFill style={{backgroundColor: '#0a0a0a'}}>
			<TransitionSeries>
				{/* Scene 0: Workspace Overview */}
				<TransitionSeries.Sequence durationInFrames={SCENE_0_DURATION}>
					<WorkspaceOverview />
				</TransitionSeries.Sequence>

				{/* Transition: slide */}
				<TransitionSeries.Transition
					presentation={slide({direction: 'from-right'})}
					timing={linearTiming({durationInFrames: TRANSITION_DURATION})}
				/>

				{/* Scene 1: Content Plan */}
				<TransitionSeries.Sequence durationInFrames={SCENE_1_DURATION}>
					<ContentPlanScene />
				</TransitionSeries.Sequence>

				{/* Transition: fade */}
				<TransitionSeries.Transition
					presentation={fade()}
					timing={linearTiming({durationInFrames: TRANSITION_DURATION})}
				/>

				{/* Scene 2: Post Writer */}
				<TransitionSeries.Sequence durationInFrames={SCENE_2_DURATION}>
					<PostWriterScene />
				</TransitionSeries.Sequence>

				{/* Transition: slide */}
				<TransitionSeries.Transition
					presentation={slide({direction: 'from-right'})}
					timing={linearTiming({durationInFrames: TRANSITION_DURATION})}
				/>

				{/* Scene 3: Telegram Bot */}
				<TransitionSeries.Sequence durationInFrames={SCENE_3_DURATION}>
					<TelegramBotScene />
				</TransitionSeries.Sequence>

				{/* Transition: fade */}
				<TransitionSeries.Transition
					presentation={fade()}
					timing={linearTiming({durationInFrames: TRANSITION_DURATION})}
				/>

				{/* Scene 4: CustDev */}
				<TransitionSeries.Sequence durationInFrames={SCENE_4_DURATION}>
					<CustDevScene />
				</TransitionSeries.Sequence>

				{/* Transition: slide */}
				<TransitionSeries.Transition
					presentation={slide({direction: 'from-right'})}
					timing={linearTiming({durationInFrames: TRANSITION_DURATION})}
				/>

				{/* Scene 5: Economics */}
				<TransitionSeries.Sequence durationInFrames={SCENE_5_DURATION}>
					<EconomicsScene />
				</TransitionSeries.Sequence>

				{/* Transition: fade */}
				<TransitionSeries.Transition
					presentation={fade()}
					timing={linearTiming({durationInFrames: TRANSITION_DURATION})}
				/>

				{/* Scene 6: Knowledge Base */}
				<TransitionSeries.Sequence durationInFrames={SCENE_6_DURATION}>
					<KnowledgeBaseScene />
				</TransitionSeries.Sequence>
			</TransitionSeries>
		</AbsoluteFill>
	);
};
