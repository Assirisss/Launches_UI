import {Composition} from 'remotion';
import {ExpertDemo} from './compositions/ExpertDemo';
import {WorkspaceDemo} from './compositions/WorkspaceDemo';

export const RemotionRoot = () => {
	return (
		<>
			<Composition
				id="ExpertDemo"
				component={ExpertDemo}
				durationInFrames={562}
				fps={30}
				width={1920}
				height={1080}
			/>
			<Composition
				id="WorkspaceDemo"
				component={WorkspaceDemo}
				durationInFrames={690}
				fps={30}
				width={1920}
				height={1080}
			/>
		</>
	);
};
