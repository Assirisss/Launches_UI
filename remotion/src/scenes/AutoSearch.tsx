import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {loadFont} from '@remotion/google-fonts/Inter';
import {channels, folders} from '../data/mockData';
import {theme, glass, padding} from '../styles/theme';

const {fontFamily} = loadFont('normal', {
	weights: ['400', '500', '600', '700'],
	subsets: ['latin', 'cyrillic'],
});

const formatNumber = (n: number): string => {
	const str = n.toString();
	if (str.length <= 3) return str;
	return str.replace(/\B(?=(\d{3})+(?!\d))/g, '\u2009');
};

const TABLE_COLUMNS = ['Статус', '#', 'Канал', 'Название', 'Подписчики', 'Просмотры', 'Вовлеч.', 'Действия'];
const COL_WIDTHS = [70, 50, 380, 520, 190, 190, 162, 150];

const BUTTONS = [
	{label: '+ Добавить', color: theme.accent, bg: `${theme.accent}18`, border: `${theme.accent}40`},
	{label: '⚙ Настройки', color: theme.textSecondary, bg: theme.surface, border: theme.surfaceBorder},
	{label: '🔍 Начать поиск', color: '#fff', bg: `linear-gradient(135deg, ${theme.accent}, #0051d5)`, border: 'transparent'},
];

export const AutoSearch: React.FC = () => {
	const frame = useCurrentFrame() * 1.2;
	const {fps} = useVideoConfig();

	// Title animation
	const titleProgress = spring({frame, fps, config: {damping: 200}});
	const titleY = interpolate(titleProgress, [0, 1], [-40, 0]);

	// Folder tabs
	const tabsProgress = spring({frame, fps, config: {damping: 200}, delay: 15});
	const tabsY = interpolate(tabsProgress, [0, 1], [20, 0]);

	// Table header
	const headerProgress = spring({frame, fps, config: {damping: 200}, delay: 25});

	// Scan progress bar (after frame 75)
	const scanActive = frame >= 75;
	const scanProgress = spring({frame, fps, config: {damping: 200}, delay: 75});

	// Found count: 0 → 12 → 24
	const foundCount = scanActive
		? Math.round(interpolate(frame, [85, 110, 140], [0, 12, 24], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}))
		: 0;

	// Button pulse glow (starts at frame 60)
	const pulsePhase = Math.max(0, frame - 60);
	const pulseIntensity = pulsePhase > 0
		? interpolate(
				Math.sin(pulsePhase * 0.15) * 0.5 + 0.5,
				[0, 1],
				[0.2, 0.7],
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
			{/* Header row: Title + Buttons */}
			<div
				style={{
					display: 'flex',
					alignItems: 'center',
					justifyContent: 'space-between',
					marginBottom: 28,
				}}
			>
				<div
					style={{
						fontSize: 48,
						fontWeight: 700,
						background: 'linear-gradient(135deg, #007aff, #5ac8fa)',
						WebkitBackgroundClip: 'text',
						WebkitTextFillColor: 'transparent',
						opacity: titleProgress,
						transform: `translateY(${titleY}px)`,
					}}
				>
					Авто-Поиск
				</div>

				<div style={{display: 'flex', gap: 12}}>
					{BUTTONS.map((btn, i) => {
						const btnProgress = spring({frame, fps, config: {damping: 200}, delay: 5 + i * 4});
						const isSearch = i === 2;
						return (
							<div
								key={btn.label}
								style={{
									padding: '12px 22px',
									fontSize: 15,
									fontWeight: 600,
									color: btn.color,
									background: btn.bg,
									border: `1px solid ${btn.border}`,
									borderRadius: 12,
									opacity: btnProgress,
									transform: `scale(${interpolate(btnProgress, [0, 1], [0.9, 1])})`,
									boxShadow: isSearch && frame >= 60
										? `0 0 ${24 * pulseIntensity}px ${12 * pulseIntensity}px ${theme.accentGlow}`
										: 'none',
									whiteSpace: 'nowrap',
								}}
							>
								{btn.label}
							</div>
						);
					})}
				</div>
			</div>

			{/* Folder tabs */}
			<div
				style={{
					display: 'flex',
					gap: 10,
					marginBottom: 20,
					opacity: tabsProgress,
					transform: `translateY(${tabsY}px)`,
				}}
			>
				{folders.map((folder) => (
					<div
						key={folder.name}
						style={{
							display: 'flex',
							alignItems: 'center',
							gap: 8,
							padding: '10px 20px',
							fontSize: 14,
							fontWeight: folder.active ? 600 : 400,
							color: folder.active ? theme.text : theme.textSecondary,
							background: folder.active ? `${folder.color}15` : 'transparent',
							border: folder.active ? `1px solid ${folder.color}50` : `1px solid ${theme.surfaceBorder}`,
							borderRadius: 24,
							whiteSpace: 'nowrap',
						}}
					>
						<div
							style={{
								width: 9,
								height: 9,
								borderRadius: '50%',
								background: folder.color,
							}}
						/>
						{folder.name}
						<span style={{
							fontSize: 12,
							color: theme.textTertiary,
							background: theme.surface,
							padding: '2px 8px',
							borderRadius: 10,
						}}>
							{folder.count}
						</span>
					</div>
				))}
			</div>

			{/* Scan progress bar */}
			{scanActive && (
				<div
					style={{
						display: 'flex',
						alignItems: 'center',
						gap: 16,
						padding: '14px 20px',
						background: 'rgba(0, 122, 255, 0.06)',
						border: `1px solid ${theme.accent}30`,
						borderRadius: 12,
						marginBottom: 20,
						opacity: scanProgress,
					}}
				>
					{/* Progress bar track */}
					<div
						style={{
							flex: 1,
							height: 6,
							background: 'rgba(255, 255, 255, 0.08)',
							borderRadius: 3,
							overflow: 'hidden',
							position: 'relative',
						}}
					>
						{/* Progress fill */}
						<div
							style={{
								width: `${interpolate(frame, [75, 140], [0, 70], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'})}%`,
								height: '100%',
								background: `linear-gradient(90deg, ${theme.accent}, #5ac8fa)`,
								borderRadius: 3,
							}}
						/>
						{/* Shimmer */}
						<div
							style={{
								position: 'absolute',
								top: 0,
								left: 0,
								width: 80,
								height: '100%',
								background: 'linear-gradient(90deg, transparent, rgba(255,255,255,0.3), transparent)',
								transform: `translateX(${((frame - 75) * 8) % 400 - 80}px)`,
							}}
						/>
					</div>

					{/* Found count */}
					<div style={{fontSize: 14, fontWeight: 600, color: theme.accent, whiteSpace: 'nowrap'}}>
						Найдено: {foundCount}
					</div>

					{/* Cancel button */}
					<div
						style={{
							padding: '6px 16px',
							fontSize: 13,
							fontWeight: 500,
							color: theme.textSecondary,
							background: theme.surface,
							border: `1px solid ${theme.surfaceBorder}`,
							borderRadius: 8,
							whiteSpace: 'nowrap',
						}}
					>
						Отменить
					</div>
				</div>
			)}

			{/* Table container */}
			<div
				style={{
					...glass,
					overflow: 'hidden',
					opacity: headerProgress,
					flex: 1,
				}}
			>
				{/* Table header */}
				<div
					style={{
						display: 'flex',
						padding: '14px 24px',
						borderBottom: `1px solid ${theme.surfaceBorder}`,
						gap: 0,
					}}
				>
					{TABLE_COLUMNS.map((col, i) => (
						<div
							key={col}
							style={{
								fontSize: 12,
								fontWeight: 600,
								color: theme.textTertiary,
								textTransform: 'uppercase',
								letterSpacing: 0.8,
								width: COL_WIDTHS[i],
								flexShrink: 0,
							}}
						>
							{col}
						</div>
					))}
				</div>

				{/* Table rows */}
				{channels.map((channel, i) => {
					const rowProgress = spring({
						frame,
						fps,
						config: {damping: 200},
						delay: 30 + i * 4,
					});
					const rowX = interpolate(rowProgress, [0, 1], [30, 0]);

					// Status dot animation (scanning starts at frame 80)
					const isScanning = i < 3 && frame >= 80 + i * 8;
					const scanDotPhase = isScanning ? frame - (80 + i * 8) : 0;
					const dotScale = isScanning
						? interpolate(
								Math.sin(scanDotPhase * 0.15) * 0.5 + 0.5,
								[0, 1],
								[1, 1.15],
							)
						: 1;

					return (
						<div
							key={channel.id}
							style={{
								display: 'flex',
								padding: '16px 24px',
								gap: 0,
								borderBottom:
									i < channels.length - 1
										? `1px solid ${theme.surfaceBorder}`
										: 'none',
								opacity: rowProgress,
								transform: `translateX(${rowX}px)`,
								alignItems: 'center',
							}}
						>
							{/* Status dot */}
							<div style={{width: COL_WIDTHS[0], flexShrink: 0, display: 'flex', alignItems: 'center'}}>
								<div
									style={{
										width: 10,
										height: 10,
										borderRadius: '50%',
										border: isScanning ? 'none' : `2px solid ${theme.textTertiary}`,
										background: isScanning ? theme.accent : 'transparent',
										transform: `scale(${dotScale})`,
										boxShadow: isScanning
											? `0 0 ${8 * interpolate(Math.sin(scanDotPhase * 0.15) * 0.5 + 0.5, [0, 1], [0.3, 1])}px ${theme.accentGlow}`
											: 'none',
									}}
								/>
							</div>

							{/* Row number */}
							<div style={{width: COL_WIDTHS[1], flexShrink: 0, fontSize: 14, color: theme.textTertiary}}>
								{i + 1}
							</div>

							{/* Username */}
							<div style={{width: COL_WIDTHS[2], flexShrink: 0, fontSize: 14, color: theme.accent, fontWeight: 500}}>
								{channel.username}
							</div>

							{/* Title */}
							<div style={{width: COL_WIDTHS[3], flexShrink: 0, fontSize: 15, color: theme.text, fontWeight: 500}}>
								{channel.title}
							</div>

							{/* Subscribers */}
							<div style={{width: COL_WIDTHS[4], flexShrink: 0, fontSize: 14, color: theme.textSecondary}}>
								{formatNumber(channel.subscribers)}
							</div>

							{/* Views */}
							<div style={{width: COL_WIDTHS[5], flexShrink: 0, fontSize: 14, color: theme.textSecondary}}>
								{formatNumber(channel.lastPostViews)}
							</div>

							{/* Engagement */}
							<div style={{width: COL_WIDTHS[6], flexShrink: 0}}>
								<span
									style={{
										fontSize: 13,
										fontWeight: 600,
										color: theme.success,
										background: `${theme.success}18`,
										padding: '4px 12px',
										borderRadius: 16,
										border: `1px solid ${theme.success}30`,
									}}
								>
									{channel.engagement}%
								</span>
							</div>

							{/* Actions */}
							<div style={{width: COL_WIDTHS[7], flexShrink: 0, display: 'flex', gap: 12}}>
								<span style={{fontSize: 18, color: theme.success, cursor: 'default'}}>→</span>
								<span style={{fontSize: 18, color: theme.textTertiary, cursor: 'default'}}>×</span>
							</div>
						</div>
					);
				})}
			</div>
		</AbsoluteFill>
	);
};
