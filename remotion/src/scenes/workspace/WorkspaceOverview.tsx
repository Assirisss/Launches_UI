import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {loadFont} from '@remotion/google-fonts/Inter';
import {workspaceCards, weeklyCalendar, weeklyCalendarHeader, workspaceTodos} from '../../data/workspaceMockData';
import {theme} from '../../styles/theme';

const {fontFamily} = loadFont('normal', {
	weights: ['400', '500', '600', '700'],
	subsets: ['latin', 'cyrillic'],
});

const CARDS_WIDTH = 240;

// Card highlight sequence: each card gets ~10 frames of glow
const CARD_HIGHLIGHT_START = 35;
const CARD_HIGHLIGHT_DURATION = 10;
const CARD_ORDER = ['content', 'economics', 'custdev', 'telegram', 'post', 'knowledge'];

const glassCard = {
	background: 'linear-gradient(180deg, rgba(255,255,255,0.04) 0%, rgba(255,255,255,0.02) 40%, rgba(255,255,255,0.01) 100%)',
	backdropFilter: 'blur(20px)',
	border: '1px solid rgba(255,255,255,0.06)',
	borderRadius: 14,
	boxShadow: '0 4px 20px rgba(0,0,0,0.25), 0 1px 4px rgba(0,0,0,0.15), inset 0 -4px 12px rgba(0,0,0,0.15)',
} as const;

export const WorkspaceOverview: React.FC = () => {
	const frame = useCurrentFrame() * 1.2;
	const {fps} = useVideoConfig();

	// Main content fade-in (frames 0-10)
	const contentProgress = spring({frame, fps, config: {damping: 200}, delay: 0});

	// Which card is currently highlighted
	const getCardGlow = (cardId: string) => {
		const cardIndex = CARD_ORDER.indexOf(cardId);
		if (cardIndex === -1) return 0;
		const start = CARD_HIGHLIGHT_START + cardIndex * CARD_HIGHLIGHT_DURATION;
		const end = start + CARD_HIGHLIGHT_DURATION;
		if (frame < start || frame >= end) return 0;
		const mid = start + CARD_HIGHLIGHT_DURATION / 2;
		if (frame < mid) {
			return interpolate(frame, [start, mid], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
		}
		return interpolate(frame, [mid, end], [1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
	};

	return (
		<AbsoluteFill
			style={{
				backgroundColor: theme.bg,
				fontFamily,
				padding: 80,
			}}
		>
			{/* === MAIN CONTENT === */}
			<div
				style={{
					width: '100%',
					height: '100%',
					display: 'flex',
					flexDirection: 'row',
					gap: 20,
					opacity: contentProgress,
					transform: `translateY(${interpolate(contentProgress, [0, 1], [15, 0])}px)`,
					overflow: 'hidden',
				}}
			>
				{/* Left column: Calendar + Todo */}
				<div
					style={{
						flex: 1,
						display: 'flex',
						flexDirection: 'column',
						gap: 12,
						minWidth: 0,
					}}
				>
					{/* Weekly Calendar */}
					<div style={{...glassCard, padding: 20}}>
						{/* Calendar header */}
						<div
							style={{
								display: 'flex',
								alignItems: 'center',
								justifyContent: 'space-between',
								marginBottom: 16,
							}}
						>
							<div style={{display: 'flex', alignItems: 'center', gap: 10}}>
								<span style={{color: 'rgba(255,255,255,0.4)', fontSize: 14}}>←</span>
								<span style={{fontSize: 15, fontWeight: 600, color: '#e0e0e0'}}>
									{weeklyCalendarHeader}
								</span>
								<span style={{color: 'rgba(255,255,255,0.4)', fontSize: 14}}>→</span>
							</div>
							<span
								style={{
									fontSize: 13,
									fontWeight: 500,
									color: '#6366f1',
								}}
							>
								Сегодня
							</span>
						</div>

						{/* Day columns */}
						<div style={{display: 'flex', gap: 6}}>
							{weeklyCalendar.map((day) => {
								const isToday = day.date === 27;
								return (
									<div
										key={day.dayOfWeek}
										style={{
											flex: 1,
											display: 'flex',
											flexDirection: 'column',
											alignItems: 'center',
											gap: 8,
										}}
									>
										<span
											style={{
												fontSize: 12,
												fontWeight: 600,
												color: isToday ? '#6366f1' : 'rgba(255,255,255,0.35)',
												textTransform: 'uppercase',
											}}
										>
											{day.dayOfWeek}
										</span>
										<div
											style={{
												width: 32,
												height: 32,
												borderRadius: 10,
												display: 'flex',
												alignItems: 'center',
												justifyContent: 'center',
												fontSize: 14,
												fontWeight: isToday ? 700 : 500,
												color: isToday ? '#fff' : 'rgba(255,255,255,0.6)',
												background: isToday
													? '#6366f1'
													: 'transparent',
											}}
										>
											{day.date}
										</div>
										{day.post && (
											<div
												style={{
													width: '100%',
													padding: '4px 6px',
													background: 'rgba(99, 102, 241, 0.15)',
													borderRadius: 6,
													borderLeft: '2px solid #6366f1',
													fontSize: 10,
													fontWeight: 500,
													color: '#a5b4fc',
													textAlign: 'center',
													whiteSpace: 'nowrap',
													overflow: 'hidden',
													textOverflow: 'ellipsis',
												}}
											>
												{day.post.title}
											</div>
										)}
									</div>
								);
							})}
						</div>
					</div>

					{/* Todo List */}
					<div style={{...glassCard, padding: 20, flex: 1}}>
						<div
							style={{
								display: 'flex',
								alignItems: 'center',
								justifyContent: 'space-between',
								marginBottom: 14,
							}}
						>
							<span style={{fontSize: 15, fontWeight: 600, color: '#e0e0e0'}}>
								Задачи
							</span>
							<span
								style={{
									fontSize: 13,
									fontWeight: 600,
									color: '#888',
									background: 'rgba(255,255,255,0.06)',
									padding: '3px 10px',
									borderRadius: 8,
								}}
							>
								{workspaceTodos.length}
							</span>
						</div>
						{workspaceTodos.map((todo, i) => (
							<div
								key={i}
								style={{
									display: 'flex',
									alignItems: 'center',
									gap: 10,
									padding: '8px 0',
									borderBottom: i < workspaceTodos.length - 1 ? '1px solid rgba(255,255,255,0.04)' : 'none',
								}}
							>
								<div
									style={{
										width: 18,
										height: 18,
										borderRadius: 5,
										border: todo.done
											? '2px solid #6366f1'
											: '2px solid rgba(255,255,255,0.2)',
										background: todo.done ? '#6366f1' : 'transparent',
										display: 'flex',
										alignItems: 'center',
										justifyContent: 'center',
										flexShrink: 0,
									}}
								>
									{todo.done && (
										<span style={{fontSize: 11, color: '#fff', fontWeight: 700}}>✓</span>
									)}
								</div>
								<span
									style={{
										fontSize: 13,
										color: todo.done ? 'rgba(255,255,255,0.35)' : 'rgba(255,255,255,0.7)',
										textDecoration: todo.done ? 'line-through' : 'none',
									}}
								>
									{todo.text}
								</span>
							</div>
						))}
					</div>
				</div>

				{/* Right column: Workspace cards */}
				<div
					style={{
						width: CARDS_WIDTH,
						flexShrink: 0,
						display: 'flex',
						flexDirection: 'column',
						gap: 12,
					}}
				>
					{workspaceCards.map((card) => {
						const glow = getCardGlow(card.id);

						return (
							<div
								key={card.id}
								style={{
									...glassCard,
									padding: '14px 16px',
									display: 'flex',
									flexDirection: 'column',
									gap: 8,
									border: glow > 0
										? `1px solid ${card.color}${Math.round(glow * 36).toString(16).padStart(2, '0')}`
										: '1px solid rgba(255,255,255,0.06)',
									boxShadow: glow > 0
										? `0 0 ${10 * glow}px ${card.color}18, 0 4px 20px rgba(0,0,0,0.25), inset 0 -4px 12px rgba(0,0,0,0.15)`
										: glassCard.boxShadow,
								}}
							>
								{/* Card header */}
								<div
									style={{
										display: 'flex',
										alignItems: 'center',
										gap: 6,
										fontSize: 13,
										fontWeight: 600,
										color: '#e0e0e0',
									}}
								>
									<span>{card.icon}</span>
									<span>{card.title}</span>
								</div>

								{/* Metrics */}
								{card.metrics.length > 0 && (
									<div style={{display: 'flex', gap: 12, flexWrap: 'wrap'}}>
										{card.metrics.map((m, j) => (
											<div key={j}>
												{m.value ? (
													<>
														<span
															style={{
																fontSize: 16,
																fontWeight: 700,
																color: card.color,
															}}
														>
															{m.value}
														</span>
														<span
															style={{
																fontSize: 11,
																color: '#888',
																marginLeft: 4,
															}}
														>
															{m.label}
														</span>
													</>
												) : (
													<span style={{fontSize: 12, color: '#888'}}>
														{m.label}
													</span>
												)}
											</div>
										))}
									</div>
								)}
							</div>
						);
					})}
				</div>
			</div>
		</AbsoluteFill>
	);
};
