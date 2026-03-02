import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {loadFont} from '@remotion/google-fonts/Inter';
import {analysisCards, selectedExpert} from '../data/mockData';
import {theme, glass, padding} from '../styles/theme';

const {fontFamily} = loadFont('normal', {
	weights: ['400', '500', '600', '700'],
	subsets: ['latin', 'cyrillic'],
});

const CHAR_FRAMES = 1.5; // frames per character for typewriter
const TYPEWRITER_CARDS = 3; // first N cards get typewriter effect

export const ExpertAnalysis: React.FC = () => {
	const frame = useCurrentFrame() * 1.2;
	const {fps} = useVideoConfig();

	// Header animation
	const headerProgress = spring({frame, fps, config: {damping: 200}});
	const headerY = interpolate(headerProgress, [0, 1], [-30, 0]);

	// AI badge
	const badgeProgress = spring({frame, fps, config: {damping: 200}, delay: 3});

	// Status line "Анализирую..."
	const statusIn = spring({frame, fps, config: {damping: 200}, delay: 5});
	const statusOut = spring({frame, fps, config: {damping: 200}, delay: 25});
	const statusOpacity = statusIn * (1 - statusOut);

	// Pulsing dot
	const pulseOpacity = interpolate(
		Math.sin(frame * 0.25) * 0.5 + 0.5,
		[0, 1], [0.3, 1],
	);

	return (
		<AbsoluteFill
			style={{
				backgroundColor: theme.bg,
				fontFamily,
				padding: padding.page,
				justifyContent: 'flex-start',
			}}
		>
			{/* Header: back arrow + name */}
			<div
				style={{
					display: 'flex',
					alignItems: 'center',
					gap: 16,
					marginBottom: 36,
					opacity: headerProgress,
					transform: `translateY(${headerY}px)`,
				}}
			>
				<div
					style={{
						fontSize: 28,
						color: theme.accent,
						fontWeight: 500,
					}}
				>
					←
				</div>
				<div
					style={{
						fontSize: 36,
						fontWeight: 700,
						color: theme.text,
					}}
				>
					{selectedExpert.name}
				</div>
				<div
					style={{
						fontSize: 16,
						color: theme.textSecondary,
						marginLeft: 8,
						padding: '4px 14px',
						background: theme.surface,
						borderRadius: 20,
						border: `1px solid ${theme.surfaceBorder}`,
					}}
				>
					{selectedExpert.niche}
				</div>
				<div
					style={{
						fontSize: 14,
						fontWeight: 600,
						color: theme.accent,
						padding: '4px 14px',
						background: `${theme.accent}18`,
						borderRadius: 20,
						border: `1px solid ${theme.accent}30`,
						opacity: badgeProgress,
						marginLeft: 4,
					}}
				>
					🤖 AI-анализ
				</div>
			</div>

			{/* AI status indicator */}
			<div
				style={{
					display: 'flex',
					alignItems: 'center',
					gap: 10,
					marginBottom: 20,
					opacity: statusOpacity,
					transform: `translateY(${interpolate(statusIn, [0, 1], [8, 0])}px)`,
				}}
			>
				<div
					style={{
						width: 8,
						height: 8,
						borderRadius: '50%',
						background: theme.accent,
						opacity: pulseOpacity,
						boxShadow: `0 0 8px ${theme.accentGlow}`,
					}}
				/>
				<span
					style={{
						fontSize: 15,
						color: theme.textSecondary,
						fontWeight: 500,
					}}
				>
					Анализирую профиль эксперта...
				</span>
			</div>

			{/* Analysis cards grid */}
			<div
				style={{
					display: 'flex',
					flexWrap: 'wrap',
					gap: 20,
				}}
			>
				{analysisCards.map((card, i) => {
					const cardDelay = 10 + i * 8;
					const cardProgress = spring({
						frame,
						fps,
						config: {damping: 200},
						delay: cardDelay,
					});
					const cardScale = interpolate(cardProgress, [0, 1], [0.95, 1]);
					const cardOpacity = cardProgress;
					const cardY = interpolate(cardProgress, [0, 1], [20, 0]);

					// Typewriter for first N cards
					const typewriterStartFrame = cardDelay + 8;
					const framesElapsed = Math.max(0, frame - typewriterStartFrame);
					const charsToShow =
						i < TYPEWRITER_CARDS
							? Math.min(card.text.length, Math.floor(framesElapsed / CHAR_FRAMES))
							: card.text.length;
					const displayText = card.text.slice(0, charsToShow);
					const showCursor =
						i < TYPEWRITER_CARDS && charsToShow < card.text.length;

					// Cursor blink
					const cursorOpacity = showCursor
						? interpolate(frame % 16, [0, 8, 16], [1, 0, 1], {
								extrapolateLeft: 'clamp',
								extrapolateRight: 'clamp',
							})
						: 0;

					// Layout: first row = 3 cards, second row = 2 cards
					const isWide = i >= 3;
					const cardWidth = isWide ? 'calc(50% - 10px)' : 'calc(33.333% - 14px)';

					return (
						<div
							key={card.title}
							style={{
								...glass,
								padding: padding.card,
								flex: `0 0 ${cardWidth}`,
								maxWidth: cardWidth,
								opacity: cardOpacity,
								transform: `translateY(${cardY}px) scale(${cardScale})`,
							}}
						>
							{/* Card header */}
							<div
								style={{
									display: 'flex',
									alignItems: 'center',
									gap: 10,
									marginBottom: 14,
								}}
							>
								<span style={{fontSize: 24}}>{card.icon}</span>
								<span
									style={{
										fontSize: 17,
										fontWeight: 600,
										color: theme.text,
									}}
								>
									{card.title}
								</span>
							</div>

							{/* Card text with typewriter */}
							<div
								style={{
									fontSize: 14,
									lineHeight: 1.6,
									color: theme.textSecondary,
									minHeight: 80,
								}}
							>
								<span>{displayText}</span>
								{showCursor && (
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
						</div>
					);
				})}
			</div>
		</AbsoluteFill>
	);
};
