export const theme = {
	bg: '#0a0a0a',
	surface: 'rgba(255, 255, 255, 0.04)',
	surfaceBorder: 'rgba(255, 255, 255, 0.08)',
	accent: '#007aff',
	accentGlow: 'rgba(0, 122, 255, 0.3)',
	text: '#ffffff',
	textSecondary: 'rgba(255, 255, 255, 0.6)',
	textTertiary: 'rgba(255, 255, 255, 0.35)',
	success: '#34c759',
	warning: '#ff9f0a',
	danger: '#ff453a',
	card: 'rgba(255, 255, 255, 0.06)',
	cardBorder: 'rgba(255, 255, 255, 0.1)',
	rowHover: 'rgba(0, 122, 255, 0.12)',
	selectedRow: 'rgba(0, 122, 255, 0.18)',
} as const;

export const moduleColors = {
	contentPlan: '#5ac8fa',  // light blue
	post: '#007aff',         // blue
	bot: '#af52de',          // purple
	custdev: '#ff9f0a',      // orange
	economics: '#34c759',    // green
	knowledgeBase: '#ff6482',// pink
	todo: '#64d2ff',         // cyan
} as const;

export const glass = {
	background: 'rgba(255, 255, 255, 0.05)',
	backdropFilter: 'blur(20px)',
	border: '1px solid rgba(255, 255, 255, 0.08)',
	borderRadius: 16,
} as const;

export const padding = {
	page: 80,
	card: 24,
	cardInner: 20,
} as const;
