import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {loadFont} from '@remotion/google-fonts/Inter';
import {experts, priorityColors} from '../data/mockData';
import {theme, glass, padding} from '../styles/theme';

const {fontFamily} = loadFont('normal', {
	weights: ['400', '500', '600', '700'],
	subsets: ['latin', 'cyrillic'],
});

const SELECTED_ROW = 0; // Анна Морозова

export const ExpertTable: React.FC = () => {
	const frame = useCurrentFrame() * 1.2;
	const {fps} = useVideoConfig();

	// Title animation
	const titleProgress = spring({frame, fps, config: {damping: 200}});
	const titleY = interpolate(titleProgress, [0, 1], [-40, 0]);
	const titleOpacity = titleProgress;

	// Table header animation
	const headerProgress = spring({frame, fps, config: {damping: 200}, delay: 8});
	const headerOpacity = headerProgress;

	// Row highlight timing — starts at ~3s
	const highlightDelay = Math.round(2.8 * fps);
	const highlightProgress = spring({
		frame,
		fps,
		config: {damping: 200},
		delay: highlightDelay,
	});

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
					fontSize: 48,
					fontWeight: 700,
					color: theme.text,
					marginBottom: 40,
					opacity: titleOpacity,
					transform: `translateY(${titleY}px)`,
				}}
			>
				Подбор Эксперта
			</div>

			{/* Table container */}
			<div
				style={{
					...glass,
					overflow: 'hidden',
					opacity: headerOpacity,
				}}
			>
				{/* Header */}
				<div
					style={{
						display: 'flex',
						padding: '18px 28px',
						borderBottom: `1px solid ${theme.surfaceBorder}`,
						gap: 20,
					}}
				>
					{['Имя', 'Ниша', 'Приоритет', 'Описание'].map((col, i) => (
						<div
							key={col}
							style={{
								fontSize: 14,
								fontWeight: 600,
								color: theme.textTertiary,
								textTransform: 'uppercase',
								letterSpacing: 1,
								flex: i === 3 ? 2 : 1,
								minWidth: i === 0 ? 220 : i === 3 ? 380 : 160,
							}}
						>
							{col}
						</div>
					))}
				</div>

				{/* Rows */}
				{experts.map((expert, i) => {
					const rowProgress = spring({
						frame,
						fps,
						config: {damping: 200},
						delay: 12 + i * 5,
					});
					const rowOpacity = rowProgress;
					const rowX = interpolate(rowProgress, [0, 1], [30, 0]);

					const isSelected = i === SELECTED_ROW;
					const rowBg = isSelected
						? interpolate(highlightProgress, [0, 1], [0, 1])
						: 0;

					return (
						<div
							key={expert.id}
							style={{
								display: 'flex',
								padding: '20px 28px',
								gap: 20,
								borderBottom:
									i < experts.length - 1
										? `1px solid ${theme.surfaceBorder}`
										: 'none',
								opacity: rowOpacity,
								transform: `translateX(${rowX}px)`,
								background: `rgba(0, 122, 255, ${rowBg * 0.18})`,
								position: 'relative',
							}}
						>
							{/* Selection indicator */}
							{isSelected && (
								<div
									style={{
										position: 'absolute',
										left: 0,
										top: 0,
										bottom: 0,
										width: 3,
										background: theme.accent,
										opacity: highlightProgress,
										borderRadius: '0 2px 2px 0',
									}}
								/>
							)}

							{/* Name */}
							<div
								style={{
									fontSize: 17,
									fontWeight: 600,
									color: theme.text,
									flex: 1,
									minWidth: 220,
								}}
							>
								{expert.name}
							</div>

							{/* Niche */}
							<div
								style={{
									fontSize: 16,
									color: theme.textSecondary,
									flex: 1,
									minWidth: 160,
								}}
							>
								{expert.niche}
							</div>

							{/* Priority badge */}
							<div style={{flex: 1, minWidth: 160}}>
								<span
									style={{
										fontSize: 13,
										fontWeight: 600,
										color: priorityColors[expert.priority],
										background: `${priorityColors[expert.priority]}18`,
										padding: '5px 14px',
										borderRadius: 20,
										border: `1px solid ${priorityColors[expert.priority]}30`,
									}}
								>
									{expert.priority}
								</span>
							</div>

							{/* Description */}
							<div
								style={{
									fontSize: 15,
									color: theme.textSecondary,
									flex: 2,
									minWidth: 380,
									lineHeight: 1.4,
								}}
							>
								{expert.description}
							</div>
						</div>
					);
				})}
			</div>

			{/* Cursor indicator for selected row */}
			{highlightProgress > 0.1 && (
				<div
					style={{
						position: 'absolute',
						right: padding.page + 30,
						top: 228,
						opacity: interpolate(highlightProgress, [0, 1], [0, 0.8]),
						fontSize: 22,
						color: theme.accent,
						fontWeight: 600,
					}}
				>
					→
				</div>
			)}
		</AbsoluteFill>
	);
};
