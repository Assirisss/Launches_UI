import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {loadFont} from '@remotion/google-fonts/Inter';
import {graphNodes, graphEdges, brandVoiceItems} from '../../data/workspaceMockData';
import {theme} from '../../styles/theme';

const {fontFamily} = loadFont('normal', {
	weights: ['400', '500', '600', '700'],
	subsets: ['latin', 'cyrillic'],
});

const NODE_TYPE_COLORS: Record<string, string> = {
	event:    '#00bfa0',
	concept:  '#e3493b',
	method:   '#b71c1c',
	person:   '#4169E1',
	artifact: '#4421af',
};

const glassPanel = {
	background: 'linear-gradient(180deg, rgba(255,255,255,0.04) 0%, rgba(255,255,255,0.02) 40%, rgba(255,255,255,0.01) 100%)',
	backdropFilter: 'blur(20px)',
	border: '1px solid rgba(255,255,255,0.06)',
	borderRadius: 14,
	boxShadow: '0 4px 20px rgba(0,0,0,0.25), 0 1px 4px rgba(0,0,0,0.15), inset 0 -4px 12px rgba(0,0,0,0.15)',
} as const;

const graphContainer = {
	background: 'linear-gradient(180deg, rgba(12,12,18,0.92) 0%, rgba(8,8,14,0.96) 50%, rgba(4,4,10,0.98) 100%)',
	backdropFilter: 'blur(32px)',
	border: '1px solid rgba(255,255,255,0.06)',
	borderRadius: 14,
	boxShadow: '0 8px 40px rgba(0,0,0,0.45), 0 2px 8px rgba(0,0,0,0.2), inset 0 -6px 20px rgba(0,0,0,0.3)',
} as const;

export const KnowledgeBaseScene: React.FC = () => {
	const frame = useCurrentFrame() * 1.2;
	const {fps} = useVideoConfig();

	// Overall scene fade-in
	const sceneProgress = spring({frame, fps, config: {damping: 200}});

	// Expand animation for Style of Voice
	const expandStart = 40;
	const expandProgress = spring({frame: Math.max(0, frame - expandStart), fps, config: {damping: 180}});

	// Blinking pulse for "Граф знаний" overlay (slow sine wave)
	const pulseOpacity = interpolate(Math.sin(frame / 12), [-1, 1], [0.05, 1]);

	return (
		<AbsoluteFill
			style={{
				backgroundColor: theme.bg,
				fontFamily,
				padding: '32px 40px',
				display: 'flex',
				flexDirection: 'column',
				opacity: sceneProgress,
			}}
		>
			{/* === TOP HEADER BAR === */}
			<div
				style={{
					display: 'flex',
					alignItems: 'center',
					justifyContent: 'space-between',
					marginBottom: 20,
					paddingBottom: 16,
					borderBottom: '1px solid rgba(255,255,255,0.06)',
				}}
			>
				<div style={{display: 'flex', alignItems: 'center', gap: 12}}>
					<span style={{fontSize: 14, color: 'rgba(255,255,255,0.4)'}}>← Рабочий стол</span>
					<span
						style={{
							fontSize: 24,
							fontWeight: 700,
							background: 'linear-gradient(135deg, #ff6482, #ff3b60)',
							WebkitBackgroundClip: 'text',
							WebkitTextFillColor: 'transparent',
						}}
					>
						База знаний
					</span>
				</div>
				<div style={{display: 'flex', gap: 8}}>
					<div
						style={{
							padding: '8px 16px',
							background: 'linear-gradient(135deg, #6366f1 0%, #818cf8 100%)',
							borderRadius: 10,
							fontSize: 13,
							fontWeight: 600,
							color: '#fff',
						}}
					>
						Документы
					</div>
					<div
						style={{
							padding: '8px 12px',
							background: 'rgba(255,255,255,0.06)',
							border: '1px solid rgba(255,255,255,0.1)',
							borderRadius: 10,
							fontSize: 13,
							color: 'rgba(255,255,255,0.6)',
						}}
					>
						↻
					</div>
				</div>
			</div>

			{/* === TWO-COLUMN LAYOUT === */}
			<div style={{display: 'flex', gap: 20, flex: 1, minHeight: 0}}>
				{/* LEFT: Graph container (2/5) */}
				<div
					style={{
						flex: 2,
						minWidth: 0,
						display: 'flex',
						flexDirection: 'column',
					}}
				>
					{/* Graph area */}
					<div
						style={{
							...graphContainer,
							flex: 1,
							padding: 20,
							display: 'flex',
							flexDirection: 'column',
						}}
					>
						{/* SVG Graph — blurred background */}
						<div style={{flex: 1, position: 'relative'}}>
							<svg
								viewBox="0 0 500 320"
								style={{width: '100%', height: '100%', filter: 'blur(7px)', opacity: 0.35}}
							>
								{/* Edges — quadratic bezier curves */}
								{graphEdges.map((edge) => {
									const from = graphNodes.find((n) => n.id === edge.from)!;
									const to = graphNodes.find((n) => n.id === edge.to)!;
									const mx = (from.x + to.x) / 2;
									const my = (from.y + to.y) / 2;
									const dx = to.x - from.x;
									const dy = to.y - from.y;
									const dist = Math.sqrt(dx * dx + dy * dy);
									const c = edge.curve ?? 0;
									const cx = mx - (dy / dist) * dist * c * 0.3;
									const cy = my + (dx / dist) * dist * c * 0.3;

									return (
										<path
											key={`${edge.from}-${edge.to}`}
											d={`M ${from.x} ${from.y} Q ${cx} ${cy} ${to.x} ${to.y}`}
											stroke="rgba(255,255,255,0.15)"
											strokeWidth={1}
											fill="none"
										/>
									);
								})}

								{/* Nodes — circles with type color + outer border */}
								{graphNodes.map((node) => {
									const color = NODE_TYPE_COLORS[node.type] ?? '#5D6D7E';

									return (
										<g
											key={node.id}
											transform={`translate(${node.x}, ${node.y})`}
										>
											<circle r={node.size} fill={color} stroke="rgba(255,255,255,0.65)" strokeWidth={0.7} />
										</g>
									);
								})}
							</svg>

							{/* Overlay: "Граф знаний" label with blinking animation */}
							<div
								style={{
									position: 'absolute',
									inset: 0,
									display: 'flex',
									alignItems: 'center',
									justifyContent: 'center',
									flexDirection: 'column',
									gap: 10,
								}}
							>
								{/* Main label */}
								<div
									style={{
										fontSize: 26,
										fontWeight: 700,
										color: '#ffffff',
										letterSpacing: -0.5,
										opacity: pulseOpacity,
										textShadow: `0 0 ${interpolate(pulseOpacity, [0.05, 1], [6, 40])}px rgba(129,140,248,0.8)`,
									}}
								>
									Граф знаний
								</div>
								{/* Subtitle */}
								<div
									style={{
										fontSize: 13,
										color: 'rgba(255,255,255,0.45)',
										opacity: pulseOpacity,
									}}
								>
									построение в процессе…
								</div>
							</div>
						</div>
					</div>
				</div>

				{/* RIGHT: Style of Voice panel (3/5) */}
				<div
					style={{
						flex: 3,
						minWidth: 280,
						maxWidth: 420,
						display: 'flex',
						flexDirection: 'column',
					}}
				>
					<div
						style={{
							...glassPanel,
							padding: 24,
							flex: 1,
							display: 'flex',
							flexDirection: 'column',
							overflow: 'hidden',
						}}
					>
						{/* Title */}
						<div style={{marginBottom: 4}}>
							<div
								style={{
									fontSize: 22,
									fontWeight: 700,
									color: '#ffffff',
									letterSpacing: -0.3,
								}}
							>
								Style of Voice
							</div>
							<div
								style={{
									fontSize: 14,
									color: '#8e8e93',
									marginTop: 4,
								}}
							>
								Ваши стили голоса
							</div>
						</div>

						{/* Add button */}
						<div
							style={{
								margin: '16px 0',
								padding: '10px 16px',
								background: 'linear-gradient(135deg, #6366f1 0%, #818cf8 100%)',
								borderRadius: 10,
								fontSize: 14,
								fontWeight: 600,
								color: '#fff',
								textAlign: 'center',
							}}
						>
							+ Новый анализ
						</div>

						{/* Brand voice items */}
						<div style={{display: 'flex', flexDirection: 'column', gap: 10, flex: 1, overflow: 'hidden'}}>
							{brandVoiceItems.map((item) => (
								<div
									key={item.name}
									style={{
										background: item.expanded ? 'rgba(255,255,255,0.06)' : 'rgba(255,255,255,0.04)',
										border: `1px solid ${item.expanded ? 'rgba(255,255,255,0.1)' : 'rgba(255,255,255,0.06)'}`,
										borderRadius: 12,
										padding: item.expanded ? '14px 16px' : '12px 16px',
										overflow: 'hidden',
									}}
								>
									{/* Item header */}
									<div
										style={{
											display: 'flex',
											alignItems: 'center',
											justifyContent: 'space-between',
										}}
									>
										<div>
											<div style={{fontSize: 15, fontWeight: 600, color: '#ffffff'}}>
												{item.expanded ? '▾' : '▸'} {item.name}
											</div>
											{!item.expanded && (
												<div style={{fontSize: 12, color: '#636366', marginTop: 3}}>
													{item.tone} · {item.audience}
												</div>
											)}
										</div>
									</div>

									{/* Expanded brand DNA */}
									{item.expanded && item.brandDna && (
										<div
											style={{
												marginTop: 12,
												display: 'flex',
												flexDirection: 'column',
												gap: 10,
												opacity: expandProgress,
												transform: `translateY(${interpolate(expandProgress, [0, 1], [12, 0])}px)`,
												overflow: 'hidden',
												maxHeight: interpolate(expandProgress, [0, 1], [0, 300]),
											}}
										>
											{/* Tone */}
											<div
												style={{
													padding: '10px 14px',
													background: 'rgba(44, 44, 46, 0.35)',
													borderRadius: 10,
												}}
											>
												<div
													style={{
														fontSize: 11,
														fontWeight: 600,
														textTransform: 'uppercase',
														letterSpacing: 0.5,
														color: '#8e8e93',
														marginBottom: 4,
													}}
												>
													Тон
												</div>
												<div style={{fontSize: 14, color: '#e5e5ea'}}>
													{item.brandDna.tone}
												</div>
											</div>

											{/* Formality */}
											<div
												style={{
													padding: '10px 14px',
													background: 'rgba(44, 44, 46, 0.35)',
													borderRadius: 10,
												}}
											>
												<div
													style={{
														fontSize: 11,
														fontWeight: 600,
														textTransform: 'uppercase',
														letterSpacing: 0.5,
														color: '#8e8e93',
														marginBottom: 4,
													}}
												>
													Формальность
												</div>
												<div style={{fontSize: 14, color: '#e5e5ea'}}>
													{item.brandDna.formality}
												</div>
											</div>

											{/* Vocabulary tags */}
											<div
												style={{
													padding: '10px 14px',
													background: 'rgba(44, 44, 46, 0.35)',
													borderRadius: 10,
												}}
											>
												<div
													style={{
														fontSize: 11,
														fontWeight: 600,
														textTransform: 'uppercase',
														letterSpacing: 0.5,
														color: '#8e8e93',
														marginBottom: 8,
													}}
												>
													Характерная лексика
												</div>
												<div style={{display: 'flex', flexWrap: 'wrap', gap: 6}}>
													{item.brandDna.vocabulary.map((word) => (
														<span
															key={word}
															style={{
																padding: '4px 10px',
																background: 'rgba(99,102,241,0.12)',
																color: '#a5b4fc',
																borderRadius: 8,
																fontSize: 13,
															}}
														>
															{word}
														</span>
													))}
												</div>
											</div>

											{/* Audience */}
											<div
												style={{
													padding: '10px 14px',
													background: 'rgba(44, 44, 46, 0.35)',
													borderRadius: 10,
												}}
											>
												<div
													style={{
														fontSize: 11,
														fontWeight: 600,
														textTransform: 'uppercase',
														letterSpacing: 0.5,
														color: '#8e8e93',
														marginBottom: 4,
													}}
												>
													Целевая аудитория
												</div>
												<div style={{fontSize: 14, color: '#e5e5ea'}}>
													{item.brandDna.audience}
												</div>
											</div>
										</div>
									)}
								</div>
							))}
						</div>
					</div>
				</div>
			</div>
		</AbsoluteFill>
	);
};
