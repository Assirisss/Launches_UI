import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {loadFont} from '@remotion/google-fonts/Inter';
import {selectedExpert} from '../data/mockData';
import {theme, glass, padding} from '../styles/theme';

const {fontFamily} = loadFont('normal', {
	weights: ['400', '500', '600', '700'],
	subsets: ['latin', 'cyrillic'],
});

export const OfferSection: React.FC = () => {
	const frame = useCurrentFrame() * 1.2;
	const {fps} = useVideoConfig();

	// Header
	const headerProgress = spring({frame, fps, config: {damping: 200}});

	// Tab activation
	const tabDelay = 8;
	const tabProgress = spring({frame, fps, config: {damping: 200}, delay: tabDelay});

	// Input field
	const inputDelay = 18;
	const inputProgress = spring({frame, fps, config: {damping: 200}, delay: inputDelay});

	// Button
	const buttonDelay = 30;
	const buttonProgress = spring({frame, fps, config: {damping: 15, stiffness: 120}, delay: buttonDelay});
	const buttonScale = interpolate(buttonProgress, [0, 1], [0.9, 1]);

	// Pulse glow on button
	const pulsePhase = Math.max(0, frame - buttonDelay - 15);
	const pulseIntensity = pulsePhase > 0
		? interpolate(
				Math.sin(pulsePhase * 0.12) * 0.5 + 0.5,
				[0, 1],
				[0.3, 0.8],
			)
		: 0;

	return (
		<AbsoluteFill
			style={{
				backgroundColor: theme.bg,
				fontFamily,
				padding: padding.page,
				justifyContent: 'flex-start',
			}}
		>
			{/* Header */}
			<div
				style={{
					display: 'flex',
					alignItems: 'center',
					gap: 16,
					marginBottom: 36,
					opacity: headerProgress,
				}}
			>
				<div style={{fontSize: 28, color: theme.accent, fontWeight: 500}}>
					←
				</div>
				<div style={{fontSize: 36, fontWeight: 700, color: theme.text}}>
					{selectedExpert.name}
				</div>
			</div>

			{/* Tabs */}
			<div
				style={{
					display: 'flex',
					gap: 0,
					marginBottom: 32,
					opacity: headerProgress,
				}}
			>
				{['📋 Анализ', '🤖 AI Режим'].map((tab, i) => {
					const isActive = i === 1;
					const activeOpacity = isActive ? tabProgress : 1 - tabProgress * 0.3;
					const activeBorder = isActive
						? interpolate(tabProgress, [0, 1], [0, 1])
						: interpolate(tabProgress, [0, 1], [1, 0]);

					return (
						<div
							key={tab}
							style={{
								padding: '14px 28px',
								fontSize: 16,
								fontWeight: isActive ? 600 : 400,
								color: isActive
									? `rgba(255, 255, 255, ${interpolate(tabProgress, [0, 1], [0.6, 1], {extrapolateRight: 'clamp'})})`
									: theme.textSecondary,
								borderBottom: `2px solid rgba(0, 122, 255, ${activeBorder})`,
								opacity: activeOpacity,
								cursor: 'default',
							}}
						>
							{tab}
						</div>
					);
				})}
			</div>

			{/* Content area */}
			<div
				style={{
					...glass,
					padding: 40,
					opacity: inputProgress,
					transform: `translateY(${interpolate(inputProgress, [0, 1], [15, 0])}px)`,
				}}
			>
				{/* Input label */}
				<div
					style={{
						fontSize: 15,
						fontWeight: 600,
						color: theme.textSecondary,
						marginBottom: 12,
						textTransform: 'uppercase',
						letterSpacing: 0.8,
					}}
				>
					Предложение о сотрудничестве
				</div>

				{/* Text input */}
				<div
					style={{
						background: 'rgba(255, 255, 255, 0.04)',
						border: `1px solid ${theme.surfaceBorder}`,
						borderRadius: 12,
						padding: '16px 20px',
						marginBottom: 32,
						fontSize: 16,
						color: theme.textTertiary,
						lineHeight: 1.5,
					}}
				>
					Продюсирование запуска наставничества «Система запусков»...
				</div>

				{/* Additional options row */}
				<div
					style={{
						display: 'flex',
						gap: 16,
						marginBottom: 36,
					}}
				>
					{['Модель: Revenue Share', 'Доля: 30/70', 'Срок: 3 месяца'].map(
						(chip) => (
							<div
								key={chip}
								style={{
									padding: '8px 18px',
									fontSize: 14,
									color: theme.textSecondary,
									background: theme.surface,
									border: `1px solid ${theme.surfaceBorder}`,
									borderRadius: 20,
								}}
							>
								{chip}
							</div>
						),
					)}
				</div>

				{/* Generate button */}
				<div
					style={{
						display: 'flex',
						justifyContent: 'center',
					}}
				>
					<div
						style={{
							padding: '18px 48px',
							fontSize: 18,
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
						🚀 Сгенерировать оффер
					</div>
				</div>
			</div>
		</AbsoluteFill>
	);
};
