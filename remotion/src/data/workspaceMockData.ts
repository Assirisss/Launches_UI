// === Scene 0: Workspace Overview ===

export type WorkspaceCard = {
	icon: string;
	title: string;
	metrics: {value: string; label: string}[];
	color: string;
	id: string;
};

export const workspaceCards: WorkspaceCard[] = [
	{
		icon: '📅',
		title: 'Контент план',
		metrics: [
			{value: '5', label: 'Будущих'},
			{value: '2', label: 'На неделю'},
		],
		color: '#34d399',
		id: 'content',
	},
	{
		icon: '💰',
		title: 'Экономика',
		metrics: [
			{value: '156', label: 'Лидов'},
			{value: '23', label: 'Покупок'},
			{value: '14.7%', label: 'Конверсия'},
		],
		color: '#30d158',
		id: 'economics',
	},
	{
		icon: '👥',
		title: 'CustDev',
		metrics: [
			{value: '156', label: 'Участников'},
			{value: '89', label: 'Анкет'},
		],
		color: '#007aff',
		id: 'custdev',
	},
	{
		icon: '🤖',
		title: 'Telegram Бот',
		metrics: [
			{value: '248', label: 'Ответов'},
			{value: '87%', label: 'Завершено'},
		],
		color: '#22d3ee',
		id: 'telegram',
	},
	{
		icon: '✍️',
		title: 'Написание поста',
		metrics: [{value: '', label: 'Генерация постов с ИИ'}],
		color: '#3b82f6',
		id: 'post',
	},
	{
		icon: '📚',
		title: 'База знаний',
		metrics: [],
		color: '#818cf8',
		id: 'knowledge',
	},
];

export type WeeklyDay = {
	dayOfWeek: string;
	date: number;
	post?: {title: string};
};

export const weeklyCalendar: WeeklyDay[] = [
	{dayOfWeek: 'Пн', date: 24, post: {title: 'Кейс клиента'}},
	{dayOfWeek: 'Вт', date: 25},
	{dayOfWeek: 'Ср', date: 26, post: {title: 'Сторителлинг'}},
	{dayOfWeek: 'Чт', date: 27},
	{dayOfWeek: 'Пт', date: 28, post: {title: 'Анонс вебинара'}},
	{dayOfWeek: 'Сб', date: 1},
	{dayOfWeek: 'Вс', date: 2},
];

export const weeklyCalendarHeader = 'Фев 24 – Мар 2, 2026';

export type TodoItem = {
	text: string;
	done: boolean;
};

export const workspaceTodos: TodoItem[] = [
	{text: 'Проанализировать 5 экспертов', done: true},
	{text: 'Подготовить оффер для Анны', done: true},
	{text: 'Настроить бота для опроса', done: false},
	{text: 'Написать контент-план на март', done: false},
	{text: 'Загрузить скрипты продаж в базу', done: false},
];

// === Scene 1: Content Plan ===

export type ContentStat = {
	label: string;
	value: string;
};

export const contentStats: ContentStat[] = [
	{label: 'Всего', value: '47'},
	{label: 'На неделе', value: '5'},
	{label: 'Предстоящих', value: '12'},
	{label: 'Опубликовано', value: '30'},
];

export type CalendarPost = {
	day: number;
	title: string;
	preview?: string;
};

export const calendarPosts: CalendarPost[] = [
	{day: 9,  title: 'Кейс клиента',   preview: 'Как мы увеличили...'},
	{day: 11, title: 'Сторителлинг',   preview: 'История запуска...'},
	{day: 14, title: 'Анонс вебинара', preview: 'Приглашение на...'},
];

// === Scene 2: Post Writer ===

export const postTopicText = 'Автоматизация бизнес-процессов с N8N';

export const postAiResult =
	'N8N — это мощный инструмент для автоматизации. ' +
	'Вот 5 процессов, которые я перевела на автопилот:\n\n' +
	'1. Авто-рассылка по сегментам аудитории\n' +
	'2. Синхронизация CRM → Telegram-бот\n' +
	'3. Уведомления команды о новых лидах\n' +
	'4. Авто-статистика по оплатам в Notion\n' +
	'5. Онбординг новых клиентов без ручного труда';

// === Scene 3: Telegram Bot ===

export type BotQuestion = {
	text: string;
	type: 'text' | 'choice';
};

export const botConfig = {
	name: 'LaunchBot_Anna',
	token: '7281940:AAF••••••••••kQ',
};

export const botQuestions: BotQuestion[] = [
	{text: 'Какой ваш основной запрос?', type: 'text'},
	{text: 'Бюджет на продвижение?', type: 'choice'},
	{text: 'Опыт онлайн-запусков?', type: 'choice'},
	{text: 'Готовы начать в течение месяца?', type: 'choice'},
];

export type BotStat = {
	label: string;
	value: string;
	color: string;
};

export const botStats: BotStat[] = [
	{label: 'Прошли опрос', value: '248', color: '#34c759'},
	{label: 'В процессе', value: '31', color: '#ff9f0a'},
	{label: 'Конверсия', value: '87%', color: '#007aff'},
];

export const botChartData = [32, 45, 28, 61, 53, 72, 48];

// === Scene 4: CustDev ===

export type Subscriber = {
	name: string;
	source: string;
	status: 'Заполнена' | 'Ожидает';
	date: string;
};

export const subscribers: Subscriber[] = [
	{name: 'Ольга Иванова', source: 'Telegram', status: 'Заполнена', date: '25.02'},
	{name: 'Мария Петрова', source: 'Instagram', status: 'Заполнена', date: '24.02'},
	{name: 'Алексей Смирнов', source: 'Telegram', status: 'Ожидает', date: '24.02'},
	{name: 'Наталья Козлова', source: 'Telegram', status: 'Заполнена', date: '23.02'},
	{name: 'Дмитрий Соколов', source: 'VK', status: 'Ожидает', date: '23.02'},
	{name: 'Елена Новикова', source: 'Telegram', status: 'Заполнена', date: '22.02'},
];

export const custdevAiAnalysis =
	'Основная аудитория — женщины 28-35 лет, предприниматели в сфере услуг. ' +
	'78% готовы к запуску в течение месяца. Ключевой запрос: системность и делегирование. ' +
	'Рекомендация: фокус на кейсах с быстрым результатом (до 2 недель).';

// === Scene 5: Economics ===

export type EconStat = {
	label: string;
	value: string;
};

export const econStats: EconStat[] = [
	{label: 'Всего лидов', value: '156'},
	{label: 'Покупок', value: '23'},
	{label: 'Конверсия', value: '14.7%'},
	{label: 'Выручка', value: '₽2.4M'},
	{label: 'Не купили', value: '133'},
];

export type FunnelContact = {
	name: string;
	contact: string;
	telegram: string;
	notes: string;
	status: 'Купил' | 'Лид' | 'Отказ';
};

export const funnelContacts: FunnelContact[] = [
	{name: 'Ольга Иванова', contact: 'olga@mail.ru', telegram: '@olga_iv', notes: 'Интерес к премиум', status: 'Купил'},
	{name: 'Мария Петрова', contact: 'maria@gmail.com', telegram: '@m_petrova', notes: 'Повторный контакт', status: 'Купил'},
	{name: 'Алексей Смирнов', contact: 'alex@ya.ru', telegram: '@alex_sm', notes: 'Ждёт скидку', status: 'Лид'},
	{name: 'Наталья Козлова', contact: 'nat@mail.ru', telegram: '@n_kozlova', notes: 'Рекомендация', status: 'Купил'},
	{name: 'Дмитрий Соколов', contact: 'dmitry@bk.ru', telegram: '@d_sokolov', notes: 'Холодный лид', status: 'Отказ'},
	{name: 'Елена Новикова', contact: 'elena@ya.ru', telegram: '@e_novikova', notes: 'С вебинара', status: 'Лид'},
];

// === Scene 6: Knowledge Base ===

export type KBDocument = {
	icon: string;
	title: string;
	size: string;
	date: string;
};

export const kbDocuments: KBDocument[] = [
	{icon: '📄', title: 'Стратегия запуска Q1', size: '2.4 MB', date: '20.02'},
	{icon: '📊', title: 'Анализ конкурентов', size: '1.8 MB', date: '18.02'},
	{icon: '📝', title: 'Скрипты продаж', size: '890 KB', date: '15.02'},
	{icon: '📈', title: 'Воронка продаж', size: '1.2 MB', date: '12.02'},
	{icon: '🎯', title: 'Целевая аудитория', size: '650 KB', date: '10.02'},
];

export type GraphNode = {
	id: string;
	x: number;
	y: number;
	type: 'event' | 'concept' | 'method' | 'person' | 'artifact';
	size: number;
};

export type GraphEdge = {
	from: string;
	to: string;
	curve?: number;
};

export const graphNodes: GraphNode[] = [
	// Hub nodes
	{id: 'h1', x: 248, y: 162, type: 'concept',  size: 11},
	{id: 'h2', x: 220, y: 192, type: 'event',    size: 8},
	{id: 'h3', x: 278, y: 188, type: 'method',   size: 8},
	{id: 'h4', x: 248, y: 213, type: 'event',    size: 7},
	// Medium nodes
	{id: 'm1',  x: 205, y: 167, type: 'concept',  size: 5},
	{id: 'm2',  x: 264, y: 148, type: 'method',   size: 5},
	{id: 'm3',  x: 296, y: 174, type: 'event',    size: 5},
	{id: 'm4',  x: 286, y: 210, type: 'concept',  size: 4},
	{id: 'm5',  x: 230, y: 222, type: 'method',   size: 4},
	{id: 'm6',  x: 194, y: 196, type: 'artifact', size: 4},
	{id: 'm7',  x: 214, y: 148, type: 'concept',  size: 4},
	{id: 'm8',  x: 312, y: 196, type: 'person',   size: 4},
	{id: 'm9',  x: 240, y: 237, type: 'event',    size: 4},
	{id: 'm10', x: 258, y: 134, type: 'method',   size: 4},
	// Small cluster nodes
	{id: 's1',  x: 184, y: 150, type: 'concept',  size: 3},
	{id: 's2',  x: 248, y: 116, type: 'event',    size: 3},
	{id: 's3',  x: 311, y: 154, type: 'method',   size: 2},
	{id: 's4',  x: 322, y: 221, type: 'concept',  size: 2},
	{id: 's5',  x: 260, y: 252, type: 'event',    size: 2},
	{id: 's6',  x: 210, y: 247, type: 'method',   size: 2},
	{id: 's7',  x: 174, y: 216, type: 'artifact', size: 2},
	{id: 's8',  x: 174, y: 176, type: 'concept',  size: 2},
	{id: 's9',  x: 200, y: 130, type: 'event',    size: 2},
	{id: 's10', x: 286, y: 130, type: 'method',   size: 2},
	{id: 's11', x: 336, y: 170, type: 'concept',  size: 2},
	{id: 's12', x: 331, y: 236, type: 'event',    size: 2},
	{id: 's13', x: 270, y: 272, type: 'method',   size: 2},
	{id: 's14', x: 224, y: 270, type: 'artifact', size: 2},
	{id: 's15', x: 185, y: 242, type: 'concept',  size: 2},
	{id: 's16', x: 167, y: 196, type: 'method',   size: 2},
	{id: 's17', x: 167, y: 156, type: 'event',    size: 2},
	{id: 's18', x: 229, y: 112, type: 'concept',  size: 2},
	{id: 's19', x: 278, y: 108, type: 'method',   size: 2},
	{id: 's20', x: 316, y: 140, type: 'event',    size: 2},
	// Outlier nodes
	{id: 'o1', x: 74,  y: 88,  type: 'concept',  size: 3},
	{id: 'o2', x: 110, y: 262, type: 'event',    size: 2},
	{id: 'o3', x: 420, y: 78,  type: 'method',   size: 2},
	{id: 'o4', x: 452, y: 240, type: 'concept',  size: 2},
	{id: 'o5', x: 380, y: 292, type: 'person',   size: 2},
	{id: 'o6', x: 54,  y: 222, type: 'artifact', size: 1.5},
	{id: 'o7', x: 89,  y: 140, type: 'concept',  size: 1.5},
	{id: 'o8', x: 476, y: 155, type: 'event',    size: 1.5},
	// Additional nodes — fill empty zones
	{id: 'a1',  x: 90,  y: 100, type: 'concept',  size: 3},
	{id: 'a2',  x: 130, y: 80,  type: 'method',   size: 2},
	{id: 'a3',  x: 55,  y: 170, type: 'event',    size: 2},
	{id: 'a4',  x: 140, y: 200, type: 'concept',  size: 3},
	{id: 'a5',  x: 380, y: 110, type: 'method',   size: 3},
	{id: 'a6',  x: 445, y: 80,  type: 'event',    size: 2},
	{id: 'a7',  x: 470, y: 130, type: 'concept',  size: 2},
	{id: 'a8',  x: 400, y: 190, type: 'artifact', size: 3},
	{id: 'a9',  x: 460, y: 200, type: 'method',   size: 2},
	{id: 'a10', x: 430, y: 270, type: 'event',    size: 3},
	{id: 'a11', x: 360, y: 250, type: 'concept',  size: 2},
	{id: 'a12', x: 350, y: 310, type: 'person',   size: 2},
	{id: 'a13', x: 280, y: 300, type: 'method',   size: 2},
	{id: 'a14', x: 190, y: 295, type: 'event',    size: 2},
	{id: 'a15', x: 135, y: 265, type: 'concept',  size: 2},
	{id: 'a16', x: 80,  y: 250, type: 'artifact', size: 2},
	{id: 'a17', x: 55,  y: 130, type: 'method',   size: 2},
	{id: 'a18', x: 170, y: 100, type: 'event',    size: 3},
	{id: 'a19', x: 340, y: 60,  type: 'concept',  size: 2},
	{id: 'a20', x: 180, y: 60,  type: 'method',   size: 2},
];

export const graphEdges: GraphEdge[] = [
	// Hub–hub
	{from: 'h1', to: 'h2', curve:  0.15},
	{from: 'h1', to: 'h3', curve: -0.12},
	{from: 'h1', to: 'h4', curve:  0.10},
	{from: 'h2', to: 'h3', curve: -0.18},
	{from: 'h3', to: 'h4', curve:  0.13},
	{from: 'h2', to: 'h4', curve: -0.10},
	// Hub–medium
	{from: 'h1', to: 'm1',  curve:  0.20},
	{from: 'h1', to: 'm2',  curve: -0.15},
	{from: 'h1', to: 'm3',  curve:  0.18},
	{from: 'h1', to: 'm7',  curve: -0.22},
	{from: 'h1', to: 'm10', curve:  0.12},
	{from: 'h2', to: 'm1',  curve: -0.15},
	{from: 'h2', to: 'm5',  curve:  0.20},
	{from: 'h2', to: 'm6',  curve: -0.18},
	{from: 'h2', to: 'm9',  curve:  0.15},
	{from: 'h3', to: 'm3',  curve: -0.12},
	{from: 'h3', to: 'm4',  curve:  0.17},
	{from: 'h3', to: 'm8',  curve: -0.20},
	{from: 'h4', to: 'm5',  curve:  0.13},
	{from: 'h4', to: 'm9',  curve: -0.15},
	// Medium–small
	{from: 'm1',  to: 's1',  curve:  0.20},
	{from: 'm1',  to: 's8',  curve: -0.18},
	{from: 'm2',  to: 's2',  curve:  0.15},
	{from: 'm2',  to: 's10', curve: -0.20},
	{from: 'm3',  to: 's3',  curve:  0.18},
	{from: 'm3',  to: 's11', curve: -0.15},
	{from: 'm4',  to: 's4',  curve:  0.22},
	{from: 'm4',  to: 's12', curve: -0.18},
	{from: 'm5',  to: 's5',  curve:  0.15},
	{from: 'm5',  to: 's6',  curve: -0.20},
	{from: 'm6',  to: 's7',  curve:  0.18},
	{from: 'm6',  to: 's15', curve: -0.15},
	{from: 'm7',  to: 's9',  curve:  0.20},
	{from: 'm7',  to: 's18', curve: -0.18},
	{from: 'm8',  to: 's11', curve:  0.15},
	{from: 'm8',  to: 's4',  curve: -0.22},
	{from: 'm9',  to: 's13', curve:  0.18},
	{from: 'm9',  to: 's5',  curve: -0.15},
	{from: 'm10', to: 's19', curve:  0.20},
	{from: 'm10', to: 's2',  curve: -0.18},
	// Cross-small
	{from: 's1',  to: 's8',  curve:  0.25},
	{from: 's2',  to: 's19', curve: -0.20},
	{from: 's3',  to: 's20', curve:  0.18},
	{from: 's4',  to: 's11', curve: -0.15},
	{from: 's9',  to: 's17', curve:  0.22},
	{from: 's16', to: 's7',  curve: -0.20},
	{from: 's18', to: 's10', curve:  0.18},
	// Outlier→cluster
	{from: 'o1', to: 'h2', curve: -0.15},
	{from: 'o2', to: 'm5', curve:  0.20},
	{from: 'o3', to: 'm3', curve: -0.18},
	{from: 'o4', to: 'm8', curve:  0.15},
	{from: 'o5', to: 'm4', curve: -0.20},
	{from: 'o7', to: 'm1', curve:  0.18},
	// Additional nodes
	{from: 'a1',  to: 'o7',  curve:  0.15},
	{from: 'a1',  to: 'a2',  curve: -0.20},
	{from: 'a3',  to: 'o6',  curve:  0.18},
	{from: 'a4',  to: 'o2',  curve: -0.15},
	{from: 'a5',  to: 'o3',  curve:  0.20},
	{from: 'a6',  to: 'a7',  curve: -0.18},
	{from: 'a8',  to: 'o4',  curve:  0.15},
	{from: 'a9',  to: 'o8',  curve: -0.20},
	{from: 'a10', to: 'o5',  curve:  0.18},
	{from: 'a11', to: 'a10', curve: -0.15},
	{from: 'a12', to: 'a13', curve:  0.20},
	{from: 'a13', to: 's13', curve: -0.18},
	{from: 'a14', to: 's14', curve:  0.15},
	{from: 'a15', to: 'o2',  curve: -0.20},
	{from: 'a16', to: 'o6',  curve:  0.18},
	{from: 'a17', to: 'o1',  curve: -0.15},
	{from: 'a18', to: 's9',  curve:  0.20},
	{from: 'a19', to: 's20', curve: -0.18},
	{from: 'a20', to: 's18', curve:  0.15},
];

export const kbSearchQuery = 'воронка продаж';

export type BrandVoiceItem = {
	name: string;
	tone: string;
	audience: string;
	expanded: boolean;
	brandDna?: {
		tone: string;
		formality: string;
		vocabulary: string[];
		audience: string;
	};
};

export const brandVoiceItems: BrandVoiceItem[] = [
	{name: 'Экспертный', tone: 'Уверенный', audience: 'Предприниматели', expanded: false},
	{name: 'Дружеский', tone: 'Лёгкий', audience: 'Широкая аудитория', expanded: false},
	{
		name: 'Профессиональный',
		tone: 'Деловой',
		audience: 'Продюсеры',
		expanded: true,
		brandDna: {
			tone: 'Деловой, с элементами дружелюбия',
			formality: 'Средняя — баланс между формальностью и живым стилем',
			vocabulary: ['запуск', 'воронка', 'прогрев', 'конверсия', 'оффер'],
			audience: 'Продюсеры запусков, эксперты 25-40 лет',
		},
	},
];
