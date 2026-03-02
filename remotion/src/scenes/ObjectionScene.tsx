import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {loadFont} from '@remotion/google-fonts/Inter';
import {objectionText, objectionResponse} from '../data/mockData';
import {theme, glass, padding} from '../styles/theme';

const {fontFamily} = loadFont('normal', {
	weights: ['400', '500', '600', '700'],
	subsets: ['latin', 'cyrillic'],
});

const OBJECTION_CHAR_RATE = 1; // 1 frame per char (slow, dramatic)
const RESPONSE_CHAR_RATE = 0.35; // 0.35 frames per char (fast, AI generation feel)

export const ObjectionScene: React.FC = () => {
	const frame = useCurrentFrame() * 1.2;
	const {fps} = useVideoConfig();

	// === Title animation ===
	const titleProgress = spring({frame, fps, config: {damping: 200}});
	const titleY = interpolate(titleProgress, [0, 1], [-30, 0]);

	// === Left column: Input card ===
	const inputCardProgress = spring({frame, fps, config: {damping: 200}, delay: 5});
	const inputCardY = interpolate(inputCardProgress, [0, 1], [25, 0]);

	// Objection typewriter (starts frame 12, 1f/char)
	const objectionStart = 12;
	const objectionElapsed = Math.max(0, frame - objectionStart);
	const objectionChars = Math.min(objectionText.length, Math.floor(objectionElapsed / OBJECTION_CHAR_RATE));
	const objectionDisplay = objectionText.slice(0, objectionChars);
	const showObjectionCursor = objectionChars < objectionText.length && frame >= objectionStart;

	// Cursor blink
	const cursorOpacity = interpolate(frame % 16, [0, 8, 16], [1, 0, 1], {
		extrapolateLeft: 'clamp',
		extrapolateRight: 'clamp',
	});

	// Button (frame 55)
	const buttonProgress = spring({frame, fps, config: {damping: 15, stiffness: 120}, delay: 55});
	const buttonScale = interpolate(buttonProgress, [0, 1], [0.9, 1]);

	// Button pulse glow
	const pulsePhase = Math.max(0, frame - 70);
	const pulseIntensity = pulsePhase > 0
		? interpolate(
				Math.sin(pulsePhase * 0.15) * 0.5 + 0.5,
				[0, 1],
				[0.3, 0.8],
			)
		: 0;

	// Status indicator (frame 58-65)
	const showAnalyzing = frame >= 58 && frame < 65;
	const showDone = frame >= 65;
	const statusDotPhase = frame - 58;
	const dotPulse = showAnalyzing
		? interpolate(Math.sin(statusDotPhase * 0.3) * 0.5 + 0.5, [0, 1], [0.6, 1])
		: 0;

	// Animated dots for "Анализ..."
	const dotCount = showAnalyzing ? (Math.floor((frame - 58) / 4) % 4) : 0;
	const analysisDotsText = 'Анализ' + '.'.repeat(dotCount);

	// === Right column: Response card ===
	const responseCardProgress = spring({frame, fps, config: {damping: 200}, delay: 68});
	const responseCardY = interpolate(responseCardProgress, [0, 1], [25, 0]);

	// Response header (frame 72)
	const responseHeaderProgress = spring({frame, fps, config: {damping: 200}, delay: 72});

	// Response typewriter (starts frame 78, 0.35f/char)
	const responseStart = 78;
	const responseElapsed = Math.max(0, frame - responseStart);
	const responseChars = Math.min(objectionResponse.length, Math.floor(responseElapsed / RESPONSE_CHAR_RATE));
	const responseDisplay = objectionResponse.slice(0, responseChars);
	const showResponseCursor = responseChars < objectionResponse.length && frame >= responseStart;

	// Char counter (starts frame 100)
	const charCounterProgress = spring({frame, fps, config: {damping: 200}, delay: 100});
	const displayedCharCount = frame >= 100
		? Math.min(responseChars, objectionResponse.length)
		: 0;

	// Copy button (frame 120)
	const copyBtnProgress = spring({frame, fps, config: {damping: 200}, delay: 120});

	return (
		<AbsoluteFill
			style={{
				backgroundColor: theme.bg,
				fontFamily,
				padding: padding.page,
				justifyContent: 'flex-start',
			}}
		>
			{/* Gradient title */}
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
				<span style={{fontSize: 40}}>💬</span>
				<span
					style={{
						fontSize: 48,
						fontWeight: 700,
						background: 'linear-gradient(135deg, #007aff, #5ac8fa)',
						WebkitBackgroundClip: 'text',
						WebkitTextFillColor: 'transparent',
					}}
				>
					Отработка Возражений
				</span>
			</div>

			{/* Two-column layout */}
			<div style={{display: 'flex', gap: 24, flex: 1}}>
				{/* LEFT COLUMN — 55% */}
				<div style={{flex: '0 0 55%', display: 'flex', flexDirection: 'column', gap: 20}}>
					{/* Input card */}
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
							Возражение эксперта
						</div>

						{/* Input area with typewriter */}
						<div
							style={{
								background: 'rgba(255, 255, 255, 0.04)',
								border: `1px solid ${theme.surfaceBorder}`,
								borderRadius: 12,
								padding: '18px 22px',
								marginBottom: 28,
								minHeight: 60,
								fontSize: 17,
								lineHeight: 1.6,
								color: theme.text,
							}}
						>
							<span>{objectionDisplay}</span>
							{showObjectionCursor && (
								<span
									style={{
										opacity: cursorOpacity,
										color: theme.accent,
										fontWeight: 300,
									}}
								>
									▎
								</span>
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
								✨ Отработать возражение
							</div>
						</div>

						{/* Status indicator */}
						{(showAnalyzing || showDone) && (
							<div
								style={{
									display: 'flex',
									alignItems: 'center',
									gap: 10,
									justifyContent: 'center',
								}}
							>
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
										<span style={{fontSize: 14, color: theme.textSecondary}}>
											{analysisDotsText}
										</span>
									</>
								)}
								{showDone && (
									<>
										<span style={{fontSize: 16, color: theme.success}}>✓</span>
										<span style={{fontSize: 14, color: theme.success, fontWeight: 600}}>
											Готово
										</span>
									</>
								)}
							</div>
						)}
					</div>
				</div>

				{/* RIGHT COLUMN — 45% */}
				<div style={{flex: '0 0 calc(45% - 24px)', display: 'flex', flexDirection: 'column', gap: 16}}>
					{/* Response card */}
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
						{/* Response header */}
						<div
							style={{
								fontSize: 18,
								fontWeight: 600,
								color: theme.text,
								marginBottom: 18,
								opacity: responseHeaderProgress,
								transform: `translateX(${interpolate(responseHeaderProgress, [0, 1], [15, 0])}px)`,
							}}
						>
							📝 Рекомендуемый ответ
						</div>

						{/* Response text with typewriter */}
						<div
							style={{
								fontSize: 15,
								lineHeight: 1.7,
								color: theme.textSecondary,
								flex: 1,
							}}
						>
							<span>{responseDisplay}</span>
							{showResponseCursor && (
								<span
									style={{
										opacity: cursorOpacity,
										color: theme.accent,
										fontWeight: 300,
									}}
								>
									▎
								</span>
							)}
						</div>

						{/* Bottom row: char count + copy button */}
						<div
							style={{
								display: 'flex',
								alignItems: 'center',
								justifyContent: 'flex-end',
								gap: 16,
								marginTop: 16,
							}}
						>
							{frame >= 100 && (
								<span
									style={{
										fontSize: 13,
										color: theme.textTertiary,
										opacity: charCounterProgress,
									}}
								>
									{displayedCharCount} символов
								</span>
							)}
							{frame >= 120 && (
								<div
									style={{
										padding: '6px 16px',
										fontSize: 13,
										fontWeight: 500,
										color: theme.accent,
										background: `${theme.accent}15`,
										border: `1px solid ${theme.accent}40`,
										borderRadius: 8,
										opacity: copyBtnProgress,
									}}
								>
									📋 Копировать
								</div>
							)}
						</div>
					</div>

				</div>
			</div>
		</AbsoluteFill>
	);
};
