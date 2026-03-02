import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {loadFont} from '@remotion/google-fonts/Inter';
import {postTopicText, postAiResult} from '../../data/workspaceMockData';
import {theme, glass, padding} from '../../styles/theme';

const {fontFamily} = loadFont('normal', {
	weights: ['400', '500', '600', '700'],
	subsets: ['latin', 'cyrillic'],
});

const TOPIC_CHAR_RATE = 0.8;
const POST_CHAR_RATE = 0.3;

export const PostWriterScene: React.FC = () => {
	const frame = useCurrentFrame() * 1.2;
	const {fps} = useVideoConfig();

	// Title
	const titleProgress = spring({frame, fps, config: {damping: 200}});
	const titleY = interpolate(titleProgress, [0, 1], [-30, 0]);

	// Left column: input card
	const inputCardProgress = spring({frame, fps, config: {damping: 200}, delay: 5});
	const inputCardY = interpolate(inputCardProgress, [0, 1], [25, 0]);

	// Topic typewriter (frame 12-50)
	const topicStart = 12;
	const topicElapsed = Math.max(0, frame - topicStart);
	const topicChars = Math.min(postTopicText.length, Math.floor(topicElapsed / TOPIC_CHAR_RATE));
	const topicDisplay = postTopicText.slice(0, topicChars);
	const showTopicCursor = topicChars < postTopicText.length && frame >= topicStart;

	const cursorOpacity = interpolate(frame % 16, [0, 8, 16], [1, 0, 1], {
		extrapolateLeft: 'clamp',
		extrapolateRight: 'clamp',
	});

	// Button (frame 55)
	const buttonProgress = spring({frame, fps, config: {damping: 15, stiffness: 120}, delay: 55});
	const buttonScale = interpolate(buttonProgress, [0, 1], [0.9, 1]);

	// Button pulse
	const pulsePhase = Math.max(0, frame - 60);
	const pulseIntensity = pulsePhase > 0
		? interpolate(Math.sin(pulsePhase * 0.15) * 0.5 + 0.5, [0, 1], [0.3, 0.8])
		: 0;

	// Status (frame 62-68)
	const showAnalyzing = frame >= 62 && frame < 68;
	const showDone = frame >= 68;
	const dotCount = showAnalyzing ? (Math.floor((frame - 62) / 4) % 4) : 0;
	const analysisDotsText = 'Анализ' + '.'.repeat(dotCount);
	const statusDotPhase = frame - 62;
	const dotPulse = showAnalyzing
		? interpolate(Math.sin(statusDotPhase * 0.3) * 0.5 + 0.5, [0, 1], [0.6, 1])
		: 0;

	// Right column: TG preview
	const responseCardProgress = spring({frame, fps, config: {damping: 200}, delay: 70});
	const responseCardY = interpolate(responseCardProgress, [0, 1], [25, 0]);

	// Post AI text typewriter (frame 75+)
	const postStart = 75;
	const postElapsed = Math.max(0, frame - postStart);
	const postChars = Math.min(postAiResult.length, Math.floor(postElapsed / POST_CHAR_RATE));
	const postDisplay = postAiResult.slice(0, postChars);
	const showPostCursor = postChars < postAiResult.length && frame >= postStart;

	return (
		<AbsoluteFill
			style={{
				backgroundColor: theme.bg,
				fontFamily,
				padding: padding.page,
				justifyContent: 'flex-start',
			}}
		>
			{/* Title */}
			<div
				style={{
					display: 'flex',
					alignItems: 'center',
					gap: 14,
					marginBottom: 36,
					opacity: titleProgress,
					transform: `translateY(${titleY}px)`,
				}}
			>
				<span style={{fontSize: 36}}>✍️</span>
				<span
					style={{
						fontSize: 42,
						fontWeight: 700,
						background: 'linear-gradient(135deg, #007aff, #5ac8fa)',
						WebkitBackgroundClip: 'text',
						WebkitTextFillColor: 'transparent',
					}}
				>
					Написание поста
				</span>
			</div>

			{/* Two-column layout */}
			<div style={{display: 'flex', gap: 24, flex: 1}}>
				{/* LEFT — 55% */}
				<div style={{flex: '0 0 55%', display: 'flex', flexDirection: 'column', gap: 20}}>
					<div
						style={{
							...glass,
							padding: 32,
							opacity: inputCardProgress,
							transform: `translateY(${inputCardY}px)`,
						}}
					>
						{/* Label */}
						<div
							style={{
								fontSize: 15,
								fontWeight: 600,
								color: theme.textSecondary,
								marginBottom: 14,
								textTransform: 'uppercase',
								letterSpacing: 0.8,
							}}
						>
							Тема поста
						</div>

						{/* Input */}
						<div
							style={{
								background: 'rgba(255, 255, 255, 0.04)',
								border: `1px solid ${theme.surfaceBorder}`,
								borderRadius: 12,
								padding: '18px 22px',
								marginBottom: 28,
								minHeight: 50,
								fontSize: 17,
								lineHeight: 1.6,
								color: theme.text,
							}}
						>
							<span>{topicDisplay}</span>
							{showTopicCursor && (
								<span style={{opacity: cursorOpacity, color: theme.accent, fontWeight: 300}}>▎</span>
							)}
						</div>

						{/* Button */}
						<div style={{display: 'flex', justifyContent: 'center', marginBottom: 20}}>
							<div
								style={{
									padding: '16px 40px',
									fontSize: 17,
									fontWeight: 700,
									color: '#ffffff',
									background: `linear-gradient(135deg, ${theme.accent}, #0051d5)`,
									borderRadius: 14,
									opacity: buttonProgress,
									transform: `scale(${buttonScale})`,
									boxShadow: `0 0 ${30 * pulseIntensity}px ${15 * pulseIntensity}px ${theme.accentGlow}`,
									letterSpacing: 0.5,
								}}
							>
								🚀 Сгенерировать
							</div>
						</div>

						{/* Status */}
						{(showAnalyzing || showDone) && (
							<div style={{display: 'flex', alignItems: 'center', gap: 10, justifyContent: 'center'}}>
								{showAnalyzing && !showDone && (
									<>
										<div
											style={{
												width: 8,
												height: 8,
												borderRadius: '50%',
												background: theme.accent,
												opacity: dotPulse,
												boxShadow: `0 0 ${6 * dotPulse}px ${theme.accentGlow}`,
											}}
										/>
										<span style={{fontSize: 14, color: theme.textSecondary}}>{analysisDotsText}</span>
									</>
								)}
								{showDone && (
									<>
										<span style={{fontSize: 16, color: theme.success}}>✓</span>
										<span style={{fontSize: 14, color: theme.success, fontWeight: 600}}>Готово</span>
									</>
								)}
							</div>
						)}
					</div>
				</div>

				{/* RIGHT — 45% Telegram preview */}
				<div style={{flex: '0 0 calc(45% - 24px)', display: 'flex', flexDirection: 'column'}}>
					<div
						style={{
							...glass,
							padding: 28,
							opacity: responseCardProgress,
							transform: `translateY(${responseCardY}px)`,
							flex: 1,
							display: 'flex',
							flexDirection: 'column',
						}}
					>
						{/* TG header */}
						<div
							style={{
								display: 'flex',
								alignItems: 'center',
								gap: 12,
								marginBottom: 20,
								paddingBottom: 16,
								borderBottom: '1px solid rgba(255, 255, 255, 0.06)',
							}}
						>
							<div
								style={{
									width: 36,
									height: 36,
									borderRadius: '50%',
									background: 'linear-gradient(135deg, #007aff, #5ac8fa)',
									display: 'flex',
									alignItems: 'center',
									justifyContent: 'center',
									fontSize: 18,
								}}
							>
								A
							</div>
							<div>
								<div style={{fontSize: 15, fontWeight: 600, color: theme.text}}>
									Анна Морозова
								</div>
								<div style={{fontSize: 12, color: theme.textTertiary}}>
									85.2K подписчиков
								</div>
							</div>
						</div>

						{/* Message bubble */}
						<div
							style={{
								background: 'rgba(0, 122, 255, 0.08)',
								borderRadius: '16px 16px 16px 4px',
								padding: '16px 20px',
								flex: 1,
							}}
						>
							<div
								style={{
									fontSize: 14,
									lineHeight: 1.7,
									color: theme.textSecondary,
									whiteSpace: 'pre-wrap',
								}}
							>
								<span>{postDisplay}</span>
								{showPostCursor && (
									<span style={{opacity: cursorOpacity, color: theme.accent, fontWeight: 300}}>▎</span>
								)}
							</div>
						</div>

						{/* Engagement preview */}
						{frame >= 130 && (
							<div
								style={{
									display: 'flex',
									gap: 16,
									marginTop: 12,
									opacity: spring({frame, fps, config: {damping: 200}, delay: 130}),
								}}
							>
								<span style={{fontSize: 13, color: theme.textTertiary}}>👁 12.4K</span>
								<span style={{fontSize: 13, color: theme.textTertiary}}>❤️ 847</span>
								<span style={{fontSize: 13, color: theme.textTertiary}}>💬 56</span>
							</div>
						)}
					</div>
				</div>
			</div>
		</AbsoluteFill>
	);
};
