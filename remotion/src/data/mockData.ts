export type Expert = {
	id: number;
	name: string;
	niche: string;
	priority: 'Высокий' | 'Средний' | 'Низкий';
	description: string;
};

export const experts: Expert[] = [
	{
		id: 1,
		name: 'Анна Морозова',
		niche: 'Маркетинг',
		priority: 'Высокий',
		description: 'Эксперт по digital-маркетингу и воронкам продаж',
	},
	{
		id: 2,
		name: 'Дмитрий Волков',
		niche: 'Психология',
		priority: 'Средний',
		description: 'Клинический психолог, автор курсов по стрессу',
	},
	{
		id: 3,
		name: 'Елена Соколова',
		niche: 'Финансы',
		priority: 'Высокий',
		description: 'Финансовый консультант для малого бизнеса',
	},
	{
		id: 4,
		name: 'Игорь Петров',
		niche: 'Нутрициология',
		priority: 'Низкий',
		description: 'Нутрициолог, специалист по спортивному питанию',
	},
	{
		id: 5,
		name: 'Мария Козлова',
		niche: 'Бизнес',
		priority: 'Средний',
		description: 'Бизнес-трекер, ментор стартапов и EdTech',
	},
];

export const selectedExpert = experts[0]; // Анна Морозова

export type AnalysisCard = {
	icon: string;
	title: string;
	text: string;
};

export const analysisCards: AnalysisCard[] = [
	{
		icon: '👤',
		title: 'Профиль эксперта',
		text: 'Анна Морозова — маркетолог с 12-летним опытом в digital. Специализация: запуски инфопродуктов, воронки продаж, контент-стратегии. Работала с 50+ экспертами.',
	},
	{
		icon: '🛍️',
		title: 'Продуктовая линейка',
		text: 'Основной продукт — наставничество «Система запусков» (250K). Мини-курс «Воронки с нуля» (15K). Бесплатный вебинар-конвертер еженедельно.',
	},
	{
		icon: '💪',
		title: 'Сильные стороны',
		text: 'Системный подход к маркетингу. Сильная личная бренд-платформа. Высокая конверсия в продажи через контент. Лояльная аудитория 85K подписчиков.',
	},
	{
		icon: '🎨',
		title: 'Стиль и ценности',
		text: 'Экспертный, но живой тон. Ценности: прозрачность, результат, поддержка. Избегает агрессивных продаж.',
	},
	{
		icon: '🎯',
		title: 'Контекст для оффера',
		text: 'Высокий потенциал для совместного запуска. Аудитория 85K готова к масштабированию. Рекомендация: revenue share с фокусом на премиум-продукт.',
	},
];

export const priorityColors: Record<Expert['priority'], string> = {
	'Высокий': '#34c759',
	'Средний': '#ff9f0a',
	'Низкий': '#ff453a',
};

// === AutoSearch data ===

export type Channel = {
	id: number;
	username: string;
	title: string;
	subscribers: number;
	lastPostViews: number;
	engagement: number;
	status: 'unscanned' | 'scanning' | 'found';
};

export type Folder = {
	name: string;
	count: number;
	color: string;
	active?: boolean;
};

export const channels: Channel[] = [
	{id: 1, username: '@marketing_pro', title: 'Маркетинг PRO', subscribers: 45200, lastPostViews: 3100, engagement: 6.9, status: 'unscanned'},
	{id: 2, username: '@psy_online', title: 'Психология Онлайн', subscribers: 28700, lastPostViews: 1800, engagement: 6.3, status: 'unscanned'},
	{id: 3, username: '@finance_daily', title: 'Финансы Каждый День', subscribers: 67400, lastPostViews: 4500, engagement: 6.7, status: 'unscanned'},
	{id: 4, username: '@digital_nomad', title: 'Digital Кочевник', subscribers: 19300, lastPostViews: 1300, engagement: 6.7, status: 'unscanned'},
	{id: 5, username: '@biznes_rост', title: 'Бизнес Рост', subscribers: 53800, lastPostViews: 3600, engagement: 6.7, status: 'unscanned'},
	{id: 6, username: '@coach_zona', title: 'Коучинг Зона', subscribers: 31500, lastPostViews: 2200, engagement: 7.0, status: 'unscanned'},
];

export const folders: Folder[] = [
	{name: 'Все каналы', count: 34, color: '#007aff', active: true},
	{name: 'Маркетинг', count: 12, color: '#34c759'},
	{name: 'Психология', count: 8, color: '#af52de'},
	{name: 'Финансы', count: 14, color: '#ff9f0a'},
];

// === Objection Handler data ===

export type ObjectionSource = {
	title: string;
	snippet: string;
	relevance: number;
};

export const objectionText = '«У меня сейчас нет времени на запуск»';

export const objectionResponse =
	'Понимаю, Анна! Именно поэтому вам нужен продюсер. ' +
	'Вы занимаетесь экспертизой и контентом — мы берём на себя весь операционный процесс: воронки, маркетинг, техничку, команду. ' +
	'Один запуск с нами сэкономит вам 40+ часов и принесёт x2–x3 к выручке.';

export const objectionSources: ObjectionSource[] = [
	{title: 'Работа с возражением «нет времени»', snippet: 'Присоединение → показать, что продюсер снимает нагрузку → конкретная экономия часов...', relevance: 96},
	{title: 'Кейсы экономии времени', snippet: 'Эксперты с продюсером тратят на запуск в 3 раза меньше времени при большем результате...', relevance: 89},
];
