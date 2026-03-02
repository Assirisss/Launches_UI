import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {loadFont} from '@remotion/google-fonts/Inter';
import {econStats, funnelContacts} from '../../data/workspaceMockData';
import {theme} from '../../styles/theme';

const {fontFamily} = loadFont('normal', {
	weights: ['400', '500', '600', '700'],
	subsets: ['latin', 'cyrillic'],
});

const TABLE_COLUMNS = ['Имя', 'Контакт', 'Telegram', 'Заметки', 'Статус'] as const;

export const EconomicsScene: React.FC = () => {
	const frame = useCurrentFrame() * 1.2;
	const {fps} = useVideoConfig();

	const titleProgress = spring({frame, fps, config: {damping: 200}});
	const titleY = interpolate(titleProgress, [0, 1], [-30, 0]);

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
			{/* Title */}
			<h2
				style={{
					fontSize: 28,
					fontWeight: 700,
					color: '#ffffff',
					margin: 0,
					marginBottom: 24,
					opacity: titleProgress,
					transform: `translateY(${titleY}px)`,
				}}
			>
				Экономика
			</h2>

			{/* 5 Stat cards */}
			<div style={{display: 'grid', gridTemplateColumns: 'repeat(5, 1fr)', gap: 12, marginBottom: 20}}>
				{econStats.map((stat, i) => {
					const statProgress = spring({frame, fps, config: {damping: 200}, delay: 5 + i * 4});
					return (
						<div
							key={stat.label}
							style={{
								background: 'rgba(255,255,255,0.06)',
								backdropFilter: 'blur(10px)',
								borderRadius: 14,
								padding: '16px 18px',
								opacity: statProgress,
								transform: `translateY(${interpolate(statProgress, [0, 1], [15, 0])}px)`,
							}}
						>
							<div
								style={{
									fontSize: 26,
									fontWeight: 700,
									color: '#007aff',
								}}
							>
								{stat.value}
							</div>
							<div style={{fontSize: 13, color: '#86868b', marginTop: 4}}>
								{stat.label}
							</div>
						</div>
					);
				})}
			</div>

			{/* Pill toggle + Add button row */}
			<div
				style={{
					display: 'flex',
					alignItems: 'center',
					justifyContent: 'space-between',
					marginBottom: 16,
				}}
			>
				{/* Pill toggle */}
				<div
					style={{
						display: 'flex',
						background: 'rgba(118,118,128,0.24)',
						borderRadius: 12,
						padding: 3,
					}}
				>
					{['Анкета при записи', 'Покупки'].map((tab, i) => (
						<div
							key={tab}
							style={{
								padding: '8px 20px',
								fontSize: 14,
								fontWeight: 600,
								borderRadius: 10,
								color: i === 0 ? '#ffffff' : 'rgba(255,255,255,0.5)',
								background: i === 0 ? '#636366' : 'transparent',
								boxShadow: i === 0 ? '0 1px 4px rgba(0,0,0,0.3)' : 'none',
							}}
						>
							{tab}
						</div>
					))}
				</div>

				{/* Add contact button */}
				<div
					style={{
						padding: '8px 18px',
						fontSize: 14,
						fontWeight: 600,
						borderRadius: 10,
						background: 'rgba(94,92,230,0.15)',
						color: '#5e5ce6',
					}}
				>
					+ Добавить контакт
				</div>
			</div>

			{/* Table */}
			<div
				style={{
					flex: 1,
					background: 'rgba(255,255,255,0.05)',
					backdropFilter: 'blur(20px)',
					border: '1px solid rgba(255,255,255,0.08)',
					borderRadius: 16,
					overflow: 'hidden',
					display: 'flex',
					flexDirection: 'column',
				}}
			>
				{/* Table header */}
				<div
					style={{
						display: 'grid',
						gridTemplateColumns: '1.2fr 1.3fr 1fr 1.2fr 0.8fr',
						padding: '14px 24px',
						borderBottom: '1px solid rgba(255,255,255,0.08)',
					}}
				>
					{TABLE_COLUMNS.map((col) => (
						<div
							key={col}
							style={{
								fontSize: 13,
								fontWeight: 600,
								color: '#86868b',
							}}
						>
							{col}
						</div>
					))}
				</div>

				{/* Table rows */}
				{funnelContacts.map((contact, i) => {
					const rowProgress = spring({frame, fps, config: {damping: 200}, delay: 28 + i * 4});

					const statusColor =
						contact.status === 'Купил' ? '#30d158' :
						contact.status === 'Отказ' ? '#ff453a' : '#007aff';
					const statusBg =
						contact.status === 'Купил' ? 'rgba(48,209,88,0.15)' :
						contact.status === 'Отказ' ? 'rgba(255,69,58,0.15)' : 'rgba(0,122,255,0.15)';

					return (
						<div
							key={contact.name}
							style={{
								display: 'grid',
								gridTemplateColumns: '1.2fr 1.3fr 1fr 1.2fr 0.8fr',
								padding: '12px 24px',
								borderBottom: i < funnelContacts.length - 1 ? '1px solid rgba(255,255,255,0.04)' : 'none',
								opacity: rowProgress,
								transform: `translateX(${interpolate(rowProgress, [0, 1], [30, 0])}px)`,
								alignItems: 'center',
							}}
						>
							{/* Name */}
							<div style={{fontSize: 14, color: '#e5e5ea', fontWeight: 500}}>
								{contact.name}
							</div>
							{/* Contact */}
							<div style={{fontSize: 14, color: '#e5e5ea'}}>
								{contact.contact}
							</div>
							{/* Telegram */}
							<div style={{fontSize: 14, color: '#007aff'}}>
								{contact.telegram}
							</div>
							{/* Notes */}
							<div style={{fontSize: 14, color: '#e5e5ea', opacity: 0.6}}>
								{contact.notes}
							</div>
							{/* Status badge */}
							<div>
								<span
									style={{
										fontSize: 12,
										fontWeight: 600,
										padding: '3px 10px',
										borderRadius: 6,
										background: statusBg,
										color: statusColor,
										display: 'inline-block',
									}}
								>
									{contact.status}
								</span>
							</div>
							</div>
					);
				})}
			</div>
		</AbsoluteFill>
	);
};
