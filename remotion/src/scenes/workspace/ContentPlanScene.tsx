import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {loadFont} from '@remotion/google-fonts/Inter';
import {contentStats, calendarPosts} from '../../data/workspaceMockData';
import {theme} from '../../styles/theme';

const {fontFamily} = loadFont('normal', {
	weights: ['400', '500', '600', '700'],
	subsets: ['latin', 'cyrillic'],
});

const DAYS = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'];

export const ContentPlanScene: React.FC = () => {
	const frame = useCurrentFrame() * 1.2;
	const {fps} = useVideoConfig();

	const titleProgress = spring({frame, fps, config: {damping: 200}});
	const titleY = interpolate(titleProgress, [0, 1], [-30, 0]);

	// Feb 2026: 1st is Sunday → offset = 6 in Mon-based grid
	const firstDayOffset = 6;
	const daysInMonth = 28;

	return (
		<AbsoluteFill
			style={{
				backgroundColor: theme.bg,
				fontFamily,
				padding: 80,
				justifyContent: 'flex-start',
				display: 'flex',
				flexDirection: 'column',
			}}
		>
			{/* Header: title + view toggle + add button */}
			<div
				style={{
					display: 'flex',
					alignItems: 'center',
					justifyContent: 'space-between',
					marginBottom: 24,
					opacity: titleProgress,
					transform: `translateY(${titleY}px)`,
				}}
			>
				<h1
					style={{
						fontSize: 24,
						fontWeight: 700,
						color: '#ffffff',
						margin: 0,
					}}
				>
					Контент-план
				</h1>
				<div style={{display: 'flex', alignItems: 'center', gap: 12}}>
					{/* View toggle */}
					<div
						style={{
							display: 'flex',
							background: 'rgba(118,118,128,0.24)',
							borderRadius: 10,
							padding: 3,
						}}
					>
						{['Месяц', 'Неделя'].map((tab, i) => (
							<div
								key={tab}
								style={{
									padding: '6px 16px',
									fontSize: 13,
									fontWeight: 600,
									borderRadius: 8,
									color: i === 0 ? '#ffffff' : 'rgba(255,255,255,0.5)',
									background: i === 0 ? 'rgba(255,255,255,0.12)' : 'transparent',
								}}
							>
								{tab}
							</div>
						))}
					</div>
					{/* Add button */}
					<div
						style={{
							padding: '8px 18px',
							fontSize: 14,
							fontWeight: 600,
							borderRadius: 10,
							background: 'rgba(10,132,255,0.9)',
							color: '#ffffff',
						}}
					>
						+ Новый
					</div>
				</div>
			</div>

			{/* Stat cards */}
			<div style={{display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 12, marginBottom: 20}}>
				{contentStats.map((stat, i) => {
					const statProgress = spring({frame, fps, config: {damping: 200}, delay: 5 + i * 4});
					return (
						<div
							key={stat.label}
							style={{
								background: 'rgba(255,255,255,0.04)',
								backdropFilter: 'blur(16px)',
								border: '1px solid rgba(255,255,255,0.08)',
								borderRadius: 14,
								padding: '14px 18px',
								opacity: statProgress,
								transform: `translateY(${interpolate(statProgress, [0, 1], [15, 0])}px)`,
							}}
						>
							<div
								style={{
									fontSize: 22,
									fontWeight: 700,
									color: '#007aff',
								}}
							>
								{stat.value}
							</div>
							<div style={{fontSize: 13, color: 'rgba(255,255,255,0.45)', marginTop: 4}}>
								{stat.label}
							</div>
						</div>
					);
				})}
			</div>

			{/* Calendar glass card */}
			<div
				style={{
					flex: 1,
					background: 'rgba(255,255,255,0.05)',
					backdropFilter: 'blur(20px)',
					border: '1px solid rgba(255,255,255,0.08)',
					borderRadius: 16,
					display: 'flex',
					flexDirection: 'column',
					overflow: 'hidden',
				}}
			>
				{/* Calendar navigation header */}
				<div
					style={{
						display: 'flex',
						alignItems: 'center',
						justifyContent: 'center',
						gap: 16,
						padding: '14px 20px',
						borderBottom: '1px solid rgba(255,255,255,0.06)',
					}}
				>
					<div
						style={{
							padding: '6px 14px',
							fontSize: 13,
							fontWeight: 500,
							borderRadius: 8,
							background: 'rgba(255,255,255,0.06)',
							border: '1px solid rgba(255,255,255,0.08)',
							color: 'rgba(255,255,255,0.7)',
						}}
					>
						← Назад
					</div>
					<div
						style={{
							padding: '6px 14px',
							fontSize: 13,
							fontWeight: 600,
							borderRadius: 8,
							background: 'rgba(10,132,255,0.12)',
							border: '1px solid rgba(10,132,255,0.2)',
							color: '#007aff',
						}}
					>
						Сегодня
					</div>
					<span style={{fontSize: 16, fontWeight: 600, color: '#ffffff'}}>
						Февраль 2026
					</span>
					<div
						style={{
							padding: '6px 14px',
							fontSize: 13,
							fontWeight: 500,
							borderRadius: 8,
							background: 'rgba(255,255,255,0.06)',
							border: '1px solid rgba(255,255,255,0.08)',
							color: 'rgba(255,255,255,0.7)',
						}}
					>
						Вперёд →
					</div>
				</div>

				{/* Day headers */}
				<div style={{display: 'grid', gridTemplateColumns: 'repeat(7, 1fr)', gap: 1, padding: '8px 12px 0'}}>
					{DAYS.map((day) => (
						<div
							key={day}
							style={{
								textAlign: 'center',
								fontSize: 13,
								fontWeight: 600,
								color: theme.textTertiary,
								padding: '6px 0',
							}}
						>
							{day}
						</div>
					))}
				</div>

				{/* Calendar grid */}
				<div
					style={{
						display: 'grid',
						gridTemplateColumns: 'repeat(7, 1fr)',
						gap: 1,
						flex: 1,
						padding: '4px 12px 12px',
						background: 'rgba(255,255,255,0.04)',
						border: '1px solid rgba(255,255,255,0.06)',
						borderRadius: 12,
						margin: '4px 12px 12px',
					}}
				>
					{/* Empty offset cells */}
					{Array.from({length: firstDayOffset}).map((_, i) => (
						<div key={`empty-${i}`} style={{minHeight: 68}} />
					))}

					{/* Day cells */}
					{Array.from({length: daysInMonth}).map((_, i) => {
						const day = i + 1;
						const post = calendarPosts.find((p) => p.day === day);
						const postIndex = post ? calendarPosts.indexOf(post) : -1;
						const isToday = day === 12;

						const cellProgress = post
							? spring({frame, fps, config: {damping: 200}, delay: 30 + postIndex * 3})
							: 1;

						return (
							<div
								key={day}
								style={{
									minHeight: 68,
									borderRadius: 6,
									background: isToday
										? 'rgba(10,132,255,0.06)'
										: 'rgba(255,255,255,0.015)',
									border: isToday
										? '1px solid rgba(10,132,255,0.3)'
										: '1px solid transparent',
									padding: '4px 6px',
									display: 'flex',
									flexDirection: 'column',
								}}
							>
								<span
									style={{
										fontSize: 12,
										fontWeight: isToday ? 700 : 400,
										color: isToday ? '#007aff' : theme.textTertiary,
									}}
								>
									{day}
								</span>
								{post && (
									<div
										style={{
											marginTop: 4,
											padding: '3px 6px',
											background: 'rgba(255,255,255,0.06)',
											border: '1px solid rgba(255,255,255,0.08)',
											borderRadius: 6,
											opacity: cellProgress,
											transform: `scale(${interpolate(cellProgress, [0, 1], [0.85, 1])})`,
										}}
									>
										<div
											style={{
												fontSize: 11,
												fontWeight: 700,
												color: '#ffffff',
												whiteSpace: 'nowrap',
												overflow: 'hidden',
												textOverflow: 'ellipsis',
											}}
										>
											{post.title}
										</div>
										{post.preview && (
											<div
												style={{
													fontSize: 11,
													color: 'rgba(255,255,255,0.4)',
													whiteSpace: 'nowrap',
													overflow: 'hidden',
													textOverflow: 'ellipsis',
													marginTop: 1,
												}}
											>
												{post.preview}
											</div>
										)}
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
