import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {loadFont} from '@remotion/google-fonts/Inter';
import {subscribers, custdevAiAnalysis} from '../../data/workspaceMockData';
import {theme, glass, padding} from '../../styles/theme';

const {fontFamily} = loadFont('normal', {
	weights: ['400', '500', '600', '700'],
	subsets: ['latin', 'cyrillic'],
});

const AI_CHAR_RATE = 0.4;

export const CustDevScene: React.FC = () => {
	const frame = useCurrentFrame() * 1.2;
	const {fps} = useVideoConfig();

	// Title
	const titleProgress = spring({frame, fps, config: {damping: 200}});
	const titleY = interpolate(titleProgress, [0, 1], [-30, 0]);

	// Button (frame 55)
	const buttonProgress = spring({frame, fps, config: {damping: 15, stiffness: 120}, delay: 55});
	const buttonScale = interpolate(buttonProgress, [0, 1], [0.9, 1]);

	const pulsePhase = Math.max(0, frame - 60);
	const pulseIntensity = pulsePhase > 0
		? interpolate(Math.sin(pulsePhase * 0.15) * 0.5 + 0.5, [0, 1], [0.3, 0.8])
		: 0;

	// AI analysis typewriter (frame 85+)
	const aiStart = 85;
	const aiElapsed = Math.max(0, frame - aiStart);
	const aiChars = Math.min(custdevAiAnalysis.length, Math.floor(aiElapsed / AI_CHAR_RATE));
	const aiDisplay = custdevAiAnalysis.slice(0, aiChars);
	const showAiCursor = aiChars < custdevAiAnalysis.length && frame >= aiStart;

	const cursorOpacity = interpolate(frame % 16, [0, 8, 16], [1, 0, 1], {
		extrapolateLeft: 'clamp',
		extrapolateRight: 'clamp',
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
					display: 'flex',
					alignItems: 'center',
					gap: 14,
					marginBottom: 32,
					opacity: titleProgress,
					transform: `translateY(${titleY}px)`,
				}}
			>
				<span style={{fontSize: 36}}>👥</span>
				<span
					style={{
						fontSize: 42,
						fontWeight: 700,
						background: 'linear-gradient(135deg, #007aff, #5ac8fa)',
						WebkitBackgroundClip: 'text',
						WebkitTextFillColor: 'transparent',
					}}
				>
					CustDev
				</span>
				<span style={{fontSize: 18, color: theme.textSecondary, marginLeft: 8}}>
					156 подписчиков
				</span>
			</div>

			{/* Table */}
			<div style={{...glass, padding: 0, overflow: 'hidden', marginBottom: 20}}>
				{/* Header row */}
				<div
					style={{
						display: 'flex',
						padding: '14px 24px',
						background: 'rgba(255, 255, 255, 0.03)',
						borderBottom: '1px solid rgba(255, 255, 255, 0.06)',
					}}
				>
					{['Имя', 'Источник', 'Статус', 'Дата'].map((col, i) => (
						<div
							key={col}
							style={{
								flex: i === 0 ? 2 : 1,
								fontSize: 12,
								fontWeight: 600,
								color: theme.textTertiary,
								textTransform: 'uppercase',
								letterSpacing: 0.5,
							}}
						>
							{col}
						</div>
					))}
				</div>

				{/* Data rows */}
				{subscribers.map((sub, i) => {
					const rowProgress = spring({frame, fps, config: {damping: 200}, delay: 12 + i * 4});
					return (
						<div
							key={sub.name}
							style={{
								display: 'flex',
								padding: '12px 24px',
								borderBottom: i < subscribers.length - 1 ? '1px solid rgba(255, 255, 255, 0.03)' : 'none',
								opacity: rowProgress,
								transform: `translateX(${interpolate(rowProgress, [0, 1], [30, 0])}px)`,
							}}
						>
							<div style={{flex: 2, fontSize: 14, color: theme.text, fontWeight: 500}}>
								{sub.name}
							</div>
							<div style={{flex: 1, fontSize: 14, color: theme.textSecondary}}>
								{sub.source}
							</div>
							<div style={{flex: 1}}>
								<span
									style={{
										fontSize: 12,
										fontWeight: 600,
										padding: '3px 10px',
										borderRadius: 8,
										background: sub.status === 'Заполнена' ? `${theme.success}15` : 'rgba(255, 255, 255, 0.06)',
										color: sub.status === 'Заполнена' ? theme.success : theme.textTertiary,
										border: `1px solid ${sub.status === 'Заполнена' ? `${theme.success}30` : 'rgba(255, 255, 255, 0.08)'}`,
									}}
								>
									{sub.status}
								</span>
							</div>
							<div style={{flex: 1, fontSize: 14, color: theme.textTertiary}}>
								{sub.date}
							</div>
						</div>
					);
				})}
			</div>

			{/* Analyze button */}
			<div style={{display: 'flex', justifyContent: 'center', marginBottom: 20}}>
				<div
					style={{
						padding: '14px 36px',
						fontSize: 16,
						fontWeight: 700,
						color: '#ffffff',
						background: 'linear-gradient(135deg, #007aff, #0051d5)',
						borderRadius: 14,
						opacity: buttonProgress,
						transform: `scale(${buttonScale})`,
						boxShadow: `0 0 ${25 * pulseIntensity}px ${12 * pulseIntensity}px rgba(0, 122, 255, 0.3)`,
						letterSpacing: 0.5,
					}}
				>
					🔍 Анализировать аудиторию
				</div>
			</div>

			{/* AI Analysis result */}
			{frame >= aiStart && (
				<div
					style={{
						...glass,
						padding: 24,
						borderLeft: '3px solid #007aff',
					}}
				>
					<div style={{display: 'flex', alignItems: 'center', gap: 8, marginBottom: 12}}>
						<span style={{fontSize: 16}}>🤖</span>
						<span style={{fontSize: 14, fontWeight: 600, color: theme.text}}>AI-анализ аудитории</span>
					</div>
					<div style={{fontSize: 14, lineHeight: 1.7, color: theme.textSecondary}}>
						<span>{aiDisplay}</span>
						{showAiCursor && (
							<span style={{opacity: cursorOpacity, color: '#007aff', fontWeight: 300}}>▎</span>
						)}
					</div>
				</div>
			)}
		</AbsoluteFill>
	);
};
