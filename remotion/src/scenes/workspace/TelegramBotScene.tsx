import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {loadFont} from '@remotion/google-fonts/Inter';
import {botConfig, botQuestions, botStats, botChartData} from '../../data/workspaceMockData';
import {theme, glass, padding} from '../../styles/theme';

const {fontFamily} = loadFont('normal', {
	weights: ['400', '500', '600', '700'],
	subsets: ['latin', 'cyrillic'],
});

export const TelegramBotScene: React.FC = () => {
	const frame = useCurrentFrame() * 1.2;
	const {fps} = useVideoConfig();

	// Title
	const titleProgress = spring({frame, fps, config: {damping: 200}});
	const titleY = interpolate(titleProgress, [0, 1], [-30, 0]);

	// Status toggle (frame 45)
	const statusProgress = spring({frame, fps, config: {damping: 15, stiffness: 120}, delay: 45});

	// Chart bars animation (frame 85-130)
	const maxBar = Math.max(...botChartData);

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
				<span style={{fontSize: 36}}>🤖</span>
				<span
					style={{
						fontSize: 42,
						fontWeight: 700,
						background: 'linear-gradient(135deg, #0a84ff, #5ac8fa)',
						WebkitBackgroundClip: 'text',
						WebkitTextFillColor: 'transparent',
					}}
				>
					Telegram Бот
				</span>
			</div>

			{/* Two-section layout */}
			<div style={{display: 'flex', gap: 24, flex: 1}}>
				{/* LEFT — Config */}
				<div style={{flex: '0 0 50%', display: 'flex', flexDirection: 'column', gap: 20}}>
					{/* Bot config card */}
					<div
						style={{
							...glass,
							padding: 28,
							opacity: spring({frame, fps, config: {damping: 200}, delay: 5}),
						}}
					>
						<div style={{fontSize: 16, fontWeight: 600, color: theme.text, marginBottom: 18}}>
							Настройки бота
						</div>

						{/* Name field */}
						<div style={{marginBottom: 14}}>
							<div style={{fontSize: 12, color: theme.textTertiary, marginBottom: 6, textTransform: 'uppercase', letterSpacing: 0.5}}>
								Имя бота
							</div>
							<div
								style={{
									background: 'rgba(255, 255, 255, 0.04)',
									border: `1px solid ${theme.surfaceBorder}`,
									borderRadius: 10,
									padding: '12px 16px',
									fontSize: 15,
									color: theme.text,
								}}
							>
								@{botConfig.name}
							</div>
						</div>

						{/* Token field */}
						<div style={{marginBottom: 18}}>
							<div style={{fontSize: 12, color: theme.textTertiary, marginBottom: 6, textTransform: 'uppercase', letterSpacing: 0.5}}>
								Токен
							</div>
							<div
								style={{
									background: 'rgba(255, 255, 255, 0.04)',
									border: `1px solid ${theme.surfaceBorder}`,
									borderRadius: 10,
									padding: '12px 16px',
									fontSize: 14,
									color: theme.textTertiary,
									fontFamily: 'monospace',
								}}
							>
								{botConfig.token}
							</div>
						</div>

						{/* Status toggle */}
						<div style={{display: 'flex', alignItems: 'center', gap: 12}}>
							<div
								style={{
									width: 44,
									height: 24,
									borderRadius: 12,
									background: interpolate(statusProgress, [0, 1], [0, 1]) > 0.5
										? theme.success
										: 'rgba(255, 255, 255, 0.15)',
									padding: 2,
									display: 'flex',
									alignItems: 'center',
								}}
							>
								<div
									style={{
										width: 20,
										height: 20,
										borderRadius: '50%',
										background: '#fff',
										transform: `translateX(${interpolate(statusProgress, [0, 1], [0, 20])}px)`,
									}}
								/>
							</div>
							<span
								style={{
									fontSize: 14,
									fontWeight: 600,
									color: interpolate(statusProgress, [0, 1], [0, 1]) > 0.5
										? theme.success
										: theme.textSecondary,
								}}
							>
								{interpolate(statusProgress, [0, 1], [0, 1]) > 0.5 ? 'Активен' : 'Неактивен'}
							</span>
						</div>
					</div>

					{/* Questions */}
					<div style={{...glass, padding: 28, opacity: spring({frame, fps, config: {damping: 200}, delay: 8})}}>
						<div style={{fontSize: 16, fontWeight: 600, color: theme.text, marginBottom: 16}}>
							Вопросы опроса
						</div>
						{botQuestions.map((q, i) => {
							const qProgress = spring({frame, fps, config: {damping: 200}, delay: 12 + i * 5});
							return (
								<div
									key={q.text}
									style={{
										display: 'flex',
										alignItems: 'center',
										gap: 12,
										padding: '10px 0',
										borderBottom: i < botQuestions.length - 1 ? '1px solid rgba(255, 255, 255, 0.04)' : 'none',
										opacity: qProgress,
										transform: `translateX(${interpolate(qProgress, [0, 1], [20, 0])}px)`,
									}}
								>
									<div
										style={{
											width: 24,
											height: 24,
											borderRadius: '50%',
											background: 'rgba(10, 132, 255, 0.15)',
											display: 'flex',
											alignItems: 'center',
											justifyContent: 'center',
											fontSize: 12,
											fontWeight: 700,
											color: '#0a84ff',
											flexShrink: 0,
										}}
									>
										{i + 1}
									</div>
									<span style={{fontSize: 14, color: theme.textSecondary, flex: 1}}>{q.text}</span>
									<span
										style={{
											fontSize: 11,
											color: theme.textTertiary,
											padding: '2px 8px',
											background: 'rgba(255, 255, 255, 0.04)',
											borderRadius: 6,
										}}
									>
										{q.type === 'text' ? 'Текст' : 'Выбор'}
									</span>
								</div>
							);
						})}
					</div>
				</div>

				{/* RIGHT — Stats */}
				<div style={{flex: '0 0 calc(50% - 24px)', display: 'flex', flexDirection: 'column', gap: 20}}>
					{/* Stat cards */}
					<div style={{display: 'flex', gap: 12}}>
						{botStats.map((stat, i) => {
							const statProgress = spring({frame, fps, config: {damping: 200}, delay: 20 + i * 5});
							return (
								<div
									key={stat.label}
									style={{
										...glass,
										padding: '18px 20px',
										flex: 1,
										opacity: statProgress,
										transform: `translateY(${interpolate(statProgress, [0, 1], [15, 0])}px)`,
									}}
								>
									<div style={{fontSize: 26, fontWeight: 700, color: stat.color}}>{stat.value}</div>
									<div style={{fontSize: 12, color: theme.textSecondary, marginTop: 4}}>{stat.label}</div>
								</div>
							);
						})}
					</div>

					{/* Mini bar chart */}
					<div
						style={{
							...glass,
							padding: 28,
							flex: 1,
							display: 'flex',
							flexDirection: 'column',
						}}
					>
						<div style={{fontSize: 16, fontWeight: 600, color: theme.text, marginBottom: 20}}>
							Ответы за неделю
						</div>
						<div
							style={{
								display: 'flex',
								alignItems: 'flex-end',
								gap: 12,
								flex: 1,
								paddingBottom: 24,
							}}
						>
							{botChartData.map((value, i) => {
								const barDelay = 85 + i * 5;
								const barProgress = spring({frame, fps, config: {damping: 200}, delay: barDelay});
								const barHeight = interpolate(barProgress, [0, 1], [0, (value / maxBar) * 180]);

								return (
									<div
										key={i}
										style={{
											flex: 1,
											display: 'flex',
											flexDirection: 'column',
											alignItems: 'center',
											gap: 8,
										}}
									>
										<div
											style={{
												width: '100%',
												height: barHeight,
												borderRadius: '6px 6px 2px 2px',
												background: `linear-gradient(180deg, #0a84ff, rgba(10,132,255,0.5))`,
											}}
										/>
										<span style={{fontSize: 11, color: theme.textTertiary}}>
											{['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'][i]}
										</span>
									</div>
								);
							})}
						</div>
					</div>
				</div>
			</div>
		</AbsoluteFill>
	);
};
