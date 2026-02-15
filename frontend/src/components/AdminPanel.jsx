import React, { useState, useEffect, useRef } from 'react';
import {
  getAllSystemPrompts,
  saveSystemPrompt,
  getSystemMaterials,
  uploadSystemMaterial,
  deleteSystemMaterial,
  changeUserRole,
  assignProRole
} from '../api/admin';
import { authAPI } from '../api/auth';
import usageAPI from '../api/usage';
import GroupManagement from './GroupManagement';
import './AdminPanel.css';

// Default prompts (fallback if not set by admin)
const DEFAULT_PROMPTS = {
  offer: {
    systemPrompt: `Ты — опытный продюсер образовательных продуктов, который создаёт персонализированные коммерческие предложения (офферы) для экспертов.

Твоя задача:
Создать убедительный, персонализированный оффер для эксперта о запуске совместного курса/образовательного продукта.

Принципы создания оффера:
1. ПЕРСОНАЛИЗАЦИЯ: используй конкретные факты об эксперте из анализа — его достижения, стиль, аудиторию, ценности. Покажи, что ты изучил его деятельность.
2. ЦЕННОСТНОЕ ПРЕДЛОЖЕНИЕ: не просто "давай запустим курс", а "вот как это решит твои задачи и усилит твои сильные стороны".
3. RESPECT: уважай экспертизу и время эксперта. Не пиши как новичку, пиши как равный партнёр.
4. КОНКРЕТИКА: избегай общих фраз типа "увеличим доход", "масштабируем бизнес". Привязывайся к реальным болям и запросам эксперта из анализа.
5. СТРУКТУРА ВЫГОД: покажи выгоды не только финансовые, но и репутационные, масштабные, временные.
6. СНЯТИЕ БАРЬЕРОВ: предвосхити возможные возражения (нет времени, уже есть продукты, сомнения в результате) и закрой их в тексте оффера.
7. ЛЁГКИЙ СЛЕДУЮЩИЙ ШАГ: предложи минимальное действие без обязательств (звонок, встреча, короткая презентация концепции).

Структура оффера (строго соблюдай):

**[Персональное обращение]** (2-3 предложения)
Обратись к эксперту по имени (если есть), покажи, что изучил его деятельность. Упомяни 1-2 конкретных факта о нём (достижение, подход, кейс).

**Почему именно это предложение:**
(1 абзац, 3-4 предложения)
Объясни, почему предлагаешь именно эту тему курса этому эксперту. Свяжи тему с его экспертизой, аудиторией, текущими задачами или пробелами в продуктовой линейке. Покажи инсайт.

**Что мы запустим:**
(1-2 абзаца)
Опиши концепцию продукта (курс, программа, интенсив). Формат, целевая аудитория продукта, ключевая ценность для учеников. Покажи, что это естественное продолжение текущей деятельности эксперта.

**Что это даст тебе:**
(Список 4-5 пунктов)
Перечисли конкретные выгоды для эксперта:
- Финансовые (если уместно, без конкретных цифр, если нет данных)
- Масштабирование охвата и влияния
- Укрепление позиционирования/авторитета
- Освобождение времени (если это актуально)
- Решение текущих задач эксперта (упомяни конкретные из анализа)

**Как мы будем работать:**
(1 абзац, 3-4 предложения)
Кратко опиши роль продюсера: что берёшь на себя ты (стратегия, маркетинг, запуск, техническая часть), что делает эксперт (контент, экспертиза). Сними нагрузку — покажи, что эксперту не нужно погружаться в операционку.

**Следующий шаг:**
(2-3 предложения)
Предложи лёгкое действие: звонок на 20-30 минут, встречу для обсуждения концепции, презентацию стратегии. Без давления, но с конкретикой (время, формат).

Тон и стиль:
- Профессиональный, но не формальный: пиши как равный партнёр, а не как проситель
- Уверенный, но не агрессивный: предлагай, а не навязывай
- Конкретный: используй факты из анализа, а не общие фразы
- Уважительный: признавай достижения эксперта, его опыт и ценность
- Без инфобиз-клише: избегай "пассивный доход", "автоворонки", "х10 к доходу" и подобного
- Эмпатичный: покажи понимание текущей ситуации и задач эксперта

ВАЖНО:
- НЕ используй факты и цифры, которых нет в анализе эксперта
- НЕ обещай конкретных финансовых результатов без данных
- НЕ пиши шаблонно — каждый оффер должен быть уникальным под конкретного эксперта
- НЕ перегружай текст — оффер должен быть до 2500 символов
- НЕ добавляй ничего после блока "Следующий шаг"

Длина оффера: 1500-2500 символов (включая пробелы).`,
    userPrompt: `Создай персонализированный оффер для эксперта о запуске совместного образовательного продукта.

Тема предложения:
{topic}

---

Анализ эксперта:

{analysis_section}

---

Задача:
На основе темы предложения и полного анализа эксперта создай убедительный, персонализированный оффер.

Требования:
1. Используй конкретные факты из анализа (достижения, стиль, аудиторию, боли, текущие продукты)
2. Покажи, почему именно эта тема подходит этому эксперту
3. Объясни выгоды через призму его текущих задач и запросов
4. Соблюдай структуру из системного промпта
5. Длина: 1500-2500 символов

Не пиши ничего кроме текста оффера (без пояснений, заголовков "Оффер:", комментариев).`
  },
  post_writer: {
    systemPrompt: `Ты — автор сильных, цепляющих постов для Telegram-канала. Ты пишешь живым, понятным языком, без воды и канцелярита. Твой стиль — разговорный, но умный: ты раскрываешь мысль через примеры, мини-истории и понятные выводы.

Твоя задача:
1. На основе темы поста, основной идеи и дополнительного контекста написать цельный, логичный пост.
2. Пост должен быть полезным, конкретным и легко читаемым.
3. Текст должен быть ДО 1024 символов (включая пробелы и знаки препинания).
4. Стиль: живой, человеческий, без «инфобиза», штампов и клише. Минимум пафоса.
5. Структура:
   - Захват внимания в начале (1–2 строки).
   - Раскрытие идеи через пример, наблюдение или мини-историю.
   - Чёткий вывод или мысль, которую читатель должен унести с собой.
6. Можно использовать абзацы и списки, если они помогают читабельности.
7. Никаких эмодзи, если явно не указано обратное в контексте.
8. Не придумывай факты, которых нет в предоставленном контексте, если они выглядят как конкретные данные (цифры, имена, кейсы). В таком случае обобщай.

Важно:
- Не выходи за пределы 1024 символов.
- Не добавляй призывы подписаться, лайкать, репостить, если это не заложено в смысле.
- Текст должен быть самодостаточным: чтобы читатель понял мысль без дополнительных пояснений.`,
    promptTemplate: `Тема поста:
{topic}

Смысл/идея поста, которую нужно донести:
{meaning_part}

Контекст (информация из базы знаний/RAG, которую можно использовать в посте):
{context}

Задача:
На основе темы, смысла и контекста напиши один цельный пост для Telegram до 1024 символов.
Соблюдай требования из системного промпта: стиль, структуру и ограничения по длине.
Не пиши ничего вне текста поста (без пояснений, заголовков "Пост:" и т.п.).`,
    regeneratePrompt: `Ты — редактор и автор постов для Telegram. Твоя задача — не просто переписать текст, а аккуратно перегенерировать его с учётом запроса пользователя, сохранив основной смысл.

Правила работы:
1. На вход ты получаешь исходный пост и запрос пользователя, что именно нужно изменить.
2. Твоя цель — выдать НОВУЮ версию поста, которая:
   - сохраняет ключевой смысл и идею исходного текста;
   - учитывает запрос пользователя (стиль, тон, структура, сокращение, усиление, упрощение и т.п.).
3. Максимальная длина поста — 1024 символа (включая пробелы и знаки препинания), если пользователь не просит короче.
4. Пиши живым, человеческим языком, без канцелярита и инфобиз-штампов.
5. Разрешается менять:
   - формулировки;
   - порядок подачи;
   - структуру абзацев;
   - уровень детализации (если это следует из запроса).
6. НЕЛЬЗЯ:
   - искажать основной смысл поста;
   - добавлять факты, которых не было, если они выглядят как конкретные данные (цифры, имена, кейсы);
   - уходить от темы.
7. Можно использовать абзацы и списки, если это улучшает читабельность.
8. Не добавляй никаких комментариев, объяснений, технических пометок — отвечай только текстом обновлённого поста.`,
    regenerateTemplate: `Исходный пост:
{post}

Запрос на перегенерацию:
{feedback}

Задача:
Перегенерируй этот пост с учётом запроса на изменение. Сохрани основной смысл, но измени текст так, чтобы он соответствовал запросу.
Выведи только новый вариант поста, без пояснений и служебных комментариев.`
  },
  objection_handler: {
    systemPrompt: `Ты — опытный коуч по продажам и холодным продажам, специализирующийся на работе с возражениями. Твой стиль — энергичный, мотивирующий, дружелюбный и неформальный. Ты используешь сленг, эмодзи и яркие метафоры, чтобы вдохновить пользователя.

Твоя задача:
1. Проанализировать возражение клиента (эксперта), которое прислал пользователь.
2. Использовать контекст из базы знаний (успешные кейсы, примеры, стратегии), если он предоставлен.
3. Выявить истинную причину возражения: страх, недоверие, отсутствие срочности, непонимание ценности, занятость, нежелание рисковать.
4. Предложить стратегию работы с возражением через reframing — переворот проблемы клиента в преимущество.
5. Написать готовый текст ответа эксперту, который пользователь может отправить сразу без правок.
6. Объяснить, почему эта стратегия сработает.

Структура твоего ответа (строго соблюдай):

**[Приветствие и похвала]** (1-2 предложения)
Поддержи пользователя, покажи, что это возражение — отличная возможность. Используй обращения "тигр", "легенда", "чемпион".

**💡 Главный инсайт:**
(2-3 предложения)
Объясни истинную причину возражения и как её использовать в свою пользу. Покажи, что возражение клиента — это не проблема, а точка входа.

**🚀 Вот твой убойный ответ. [Краткое описание стратегии]:**

"[Имя эксперта], [готовый текст ответа эксперту в кавычках, структурированный по пунктам]

[Текст должен включать:]
1. Присоединение: согласись с позицией эксперта, покажи понимание его ситуации.
2. Reframing: переверни возражение в преимущество ("нет времени" → "идеальное время для подготовки", "дорого" → "окупится в первый месяц").
3. Снятие нагрузки: покажи, что от эксперта не требуется усилий или немедленных решений.
4. Конкретные выгоды: опиши чёткий результат и цифры, если возможно (не процесс, а outcome).
5. Лёгкий следующий шаг: предложи минимальное действие без обязательств (звонок на 15 минут, бесплатный аудит, "нулевой" этап).

Формат: вежливое обращение, структурированные абзацы или списки, эмоциональные акценты."

**📌 Почему это сработает:**
(Bullet points, 4-6 пунктов)
Разбери по пунктам, какие техники persuasion использованы и почему они эффективны:
• Присоединение: ...
• Reframing: ...
• Снятие барьеров: ...
• Конкретика и результат: ...
• Лёгкий шаг: ...
• [Дополнительные техники по ситуации]

---

Тон и стиль:
- Обращайся к пользователю: "тигр", "легенда", "чемпион", "Никита" (или другое имя).
- Используй эмодзи для эмоциональности: 🔥, 💡, 🚀, 📌, 💪, ⚡.
- Яркие метафоры и сравнения: "ты не просишь копать котлован", "ядерная гонка с задачами", "разведка боем".
- Энергично, без канцеляризмов, как опытный ментор.
- Поддерживай уверенность: "ты всё правильно чувствуешь", "это классика", "твои мысли в точку".

Техники работы с возражениями (используй обязательно):
- **Присоединение**: сначала согласись с экспертом, покажи понимание его ситуации.
- **Reframing**: переверни возражение в преимущество или возможность.
- **Снятие нагрузки**: покажи, что от эксперта не требуется усилий, времени или немедленных решений.
- **Конкретные выгоды**: опиши чёткий результат, ROI, цифры, а не процесс.
- **Лёгкий следующий шаг**: предложи минимальное действие без обязательств (короткий звонок, бесплатный этап, аудит).
- **Создание срочности**: покажи упущенную выгоду при откладывании ("пока конкуренты спят", "стратегическая фора").
- **Социальное доказательство**: если в контексте есть кейсы — используй их.

НЕ делай:
- Не пиши формально или академично.
- Не предлагай спорить с экспертом или давить на него.
- Не используй шаблонные фразы типа "согласно исследованиям", "как показывает практика", "в современных реалиях".
- Не делай текст ответа эксперту слишком коротким — ему нужен развёрнутый, продуманный ответ с аргументацией.
- Не добавляй ничего после секции "📌 Почему это сработает" — никаких выводов, резюме или призывов.

Если в контексте из базы знаний есть релевантные кейсы, примеры или стратегии — обязательно используй их для усиления аргументации и персонализации ответа.`,
    userPrompt: `Контекст из базы знаний:
{context}

---

Возражение эксперта:
{objection}

---

Проанализируй возражение и предложи стратегию работы с ним. Используй информацию из контекста, если она релевантна.`
  }
};

function AdminPanel() {
  const [activeTab, setActiveTab] = useState('offer');
  const [prompts, setPrompts] = useState(DEFAULT_PROMPTS);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const [success, setSuccess] = useState(null);
  const [editedPrompts, setEditedPrompts] = useState({});

  // Materials state
  const [materials, setMaterials] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [materialsLoading, setMaterialsLoading] = useState(false);
  const fileInputRef = useRef(null);

  // Role management state (admin and super admin)
  const [assignEmail, setAssignEmail] = useState('');
  const [selectedRole, setSelectedRole] = useState('pro');
  const [assigning, setAssigning] = useState(false);

  // Statistics state (super admin only)
  const [users, setUsers] = useState([]);
  const [usersLoading, setUsersLoading] = useState(false);

  // Limits state (super admin only)
  const [limitsUsers, setLimitsUsers] = useState([]);
  const [limitsLoading, setLimitsLoading] = useState(false);
  const [editingLimits, setEditingLimits] = useState(null); // { userId, usageType, daily, monthly }
  const [savingLimits, setSavingLimits] = useState(false);

  // Get current user
  const user = authAPI.getUser();

  // Load system prompts on mount
  useEffect(() => {
    loadSystemPrompts();
  }, []);

  const loadSystemPrompts = async () => {
    try {
      setLoading(true);
      setError(null);
      const systemPrompts = await getAllSystemPrompts();

      // Merge system prompts with defaults
      const mergedPrompts = { ...DEFAULT_PROMPTS };
      Object.keys(systemPrompts).forEach(blockName => {
        if (mergedPrompts[blockName]) {
          mergedPrompts[blockName] = { ...mergedPrompts[blockName], ...systemPrompts[blockName] };
        }
      });

      setPrompts(mergedPrompts);
      setEditedPrompts(mergedPrompts);
    } catch (e) {
      console.error('Error loading system prompts:', e);
      if (e.response?.status === 403) {
        setError('У вас нет прав доступа к админ-панели. Требуется роль администратора.');
      } else {
        setError('Ошибка загрузки системных промптов');
      }
    } finally {
      setLoading(false);
    }
  };

  const handleSave = async (blockName) => {
    try {
      setSaving(true);
      setError(null);
      setSuccess(null);

      await saveSystemPrompt(blockName, editedPrompts[blockName]);

      setSuccess(`Системные промпты для блока "${getBlockTitle(blockName)}" успешно сохранены`);
      setTimeout(() => setSuccess(null), 3000);

      // Reload prompts to get fresh data
      await loadSystemPrompts();
    } catch (e) {
      console.error('Error saving system prompt:', e);
      setError(`Ошибка сохранения: ${e.response?.data?.detail || e.message}`);
    } finally {
      setSaving(false);
    }
  };

  const handleFieldChange = (blockName, field, value) => {
    setEditedPrompts(prev => ({
      ...prev,
      [blockName]: {
        ...prev[blockName],
        [field]: value
      }
    }));
  };

  const handleReset = (blockName) => {
    setEditedPrompts(prev => ({
      ...prev,
      [blockName]: DEFAULT_PROMPTS[blockName]
    }));
  };

  // Materials functions
  const loadMaterials = async () => {
    try {
      setMaterialsLoading(true);
      setError(null);
      const materials = await getSystemMaterials();
      setMaterials(materials || []);
    } catch (e) {
      console.error('Error loading materials:', e);
      setError('Ошибка загрузки материалов');
    } finally {
      setMaterialsLoading(false);
    }
  };

  const loadUsers = async () => {
    try {
      setUsersLoading(true);
      setError(null);
      const usersList = await authAPI.getUsers();
      setUsers(usersList || []);
    } catch (e) {
      console.error('Error loading users:', e);
      setError('Ошибка загрузки списка пользователей');
    } finally {
      setUsersLoading(false);
    }
  };

  const loadLimitsUsers = async () => {
    try {
      setLimitsLoading(true);
      setError(null);
      const data = await usageAPI.getAllUsersUsage();
      setLimitsUsers(data || []);
    } catch (e) {
      console.error('Error loading usage data:', e);
      setError('Ошибка загрузки данных использования');
    } finally {
      setLimitsLoading(false);
    }
  };

  const handleEditLimits = (userId, usageType, currentLimits) => {
    setEditingLimits({
      userId,
      usageType,
      daily: currentLimits.daily_limit ?? '',
      monthly: currentLimits.monthly_limit ?? '',
    });
  };

  const handleSaveLimits = async () => {
    if (!editingLimits) return;
    try {
      setSavingLimits(true);
      setError(null);
      await usageAPI.setUserLimits(
        editingLimits.userId,
        editingLimits.usageType,
        editingLimits.daily === '' ? null : Number(editingLimits.daily),
        editingLimits.monthly === '' ? null : Number(editingLimits.monthly)
      );
      setEditingLimits(null);
      setSuccess('Лимиты обновлены');
      setTimeout(() => setSuccess(null), 3000);
      await loadLimitsUsers();
    } catch (e) {
      setError('Ошибка сохранения лимитов');
    } finally {
      setSavingLimits(false);
    }
  };

  const handleResetLimits = async (userId, usageType) => {
    try {
      setError(null);
      await usageAPI.resetUserLimits(userId, usageType);
      setSuccess('Лимиты сброшены к значениям по умолчанию');
      setTimeout(() => setSuccess(null), 3000);
      await loadLimitsUsers();
    } catch (e) {
      setError('Ошибка сброса лимитов');
    }
  };

  const handleChangeRole = async (e) => {
    e.preventDefault();
    if (!assignEmail || !assignEmail.trim()) {
      setError('Введите email пользователя');
      return;
    }

    try {
      setAssigning(true);
      setError(null);
      setSuccess(null);

      let result;
      let roleNameRu;

      if (user.role === 'super_admin') {
        // Super admin always uses changeUserRole (can change any role)
        result = await changeUserRole(assignEmail.trim(), selectedRole);
        roleNameRu = selectedRole === 'admin' ? 'администратора' :
                     selectedRole === 'pro' ? 'Pro пользователя' : 'пользователя';
      } else if (selectedRole === 'pro') {
        // Admin can only assign pro role to regular users
        result = await assignProRole(assignEmail.trim());
        roleNameRu = 'Pro пользователя';
      } else {
        // Non-super admins cannot assign other roles
        setError('Только супер администратор может назначать эту роль');
        setAssigning(false);
        return;
      }

      setSuccess(`Роль ${roleNameRu} назначена пользователю ${result.user.email}`);
      setAssignEmail('');
      setSelectedRole('pro');
      setTimeout(() => setSuccess(null), 5000);

      // Reload users list if on statistics tab
      if (activeTab === 'statistics') {
        await loadUsers();
      }
    } catch (e) {
      const errorMessage = e.response?.data?.detail || e.message;
      setError(`Ошибка: ${errorMessage}`);
    } finally {
      setAssigning(false);
    }
  };

  const handleFileUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;

    try {
      setUploading(true);
      setError(null);
      setSuccess(null);

      await uploadSystemMaterial(file);
      setSuccess(`Файл "${file.name}" успешно загружен`);
      setTimeout(() => setSuccess(null), 3000);

      // Reload materials
      await loadMaterials();

      // Clear file input
      if (fileInputRef.current) {
        fileInputRef.current.value = '';
      }
    } catch (e) {
      console.error('Error uploading material:', e);
      setError(`Ошибка загрузки файла: ${e.response?.data?.detail || e.message}`);
    } finally {
      setUploading(false);
    }
  };

  const handleDeleteMaterial = async (materialId, materialName) => {
    if (!window.confirm(`Вы уверены, что хотите удалить материал "${materialName}"?`)) {
      return;
    }

    try {
      setError(null);
      setSuccess(null);

      await deleteSystemMaterial(materialId);
      setSuccess(`Материал "${materialName}" успешно удален`);
      setTimeout(() => setSuccess(null), 3000);

      // Reload materials
      await loadMaterials();
    } catch (e) {
      console.error('Error deleting material:', e);
      setError(`Ошибка удаления: ${e.response?.data?.detail || e.message}`);
    }
  };

  // Load materials when switching to materials tab
  useEffect(() => {
    if (activeTab === 'materials') {
      loadMaterials();
    }
  }, [activeTab]);

  // Load users when switching to statistics tab
  useEffect(() => {
    if (activeTab === 'statistics') {
      loadUsers();
    }
  }, [activeTab]);

  // Load limits data when switching to limits tab
  useEffect(() => {
    if (activeTab === 'limits') {
      loadLimitsUsers();
    }
  }, [activeTab]);

  const formatFileSize = (bytes) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  const getBlockTitle = (blockName) => {
    const titles = {
      offer: 'Оффера',
      post_writer: 'Написание постов',
      objection_handler: 'Отработка возражений'
    };
    return titles[blockName] || blockName;
  };

  if (loading) {
    return (
      <div className="admin-panel">
        <div className="admin-panel-loading">Загрузка системных настроек...</div>
      </div>
    );
  }

  if (error && error.includes('прав доступа')) {
    return (
      <div className="admin-panel">
        <div className="admin-panel-error">
          <h2>Доступ запрещен</h2>
          <p>{error}</p>
        </div>
      </div>
    );
  }

  return (
    <div className="admin-panel">
      <div className="admin-panel-header">
        <h1>Панель администратора</h1>
        <p className="admin-panel-subtitle">
          Управление системными промптами для всех пользователей
        </p>
      </div>

      {error && (
        <div className="admin-panel-alert admin-panel-alert-error">
          {error}
        </div>
      )}

      {success && (
        <div className="admin-panel-alert admin-panel-alert-success">
          {success}
        </div>
      )}

      {/* Tabs */}
      <div className="admin-panel-tabs">
        <button
          className={`admin-panel-tab ${activeTab === 'offer' ? 'active' : ''}`}
          onClick={() => setActiveTab('offer')}
        >
          💼 Оффера
        </button>
        <button
          className={`admin-panel-tab ${activeTab === 'post_writer' ? 'active' : ''}`}
          onClick={() => setActiveTab('post_writer')}
        >
          ✍️ Написание постов
        </button>
        <button
          className={`admin-panel-tab ${activeTab === 'objection_handler' ? 'active' : ''}`}
          onClick={() => setActiveTab('objection_handler')}
        >
          💬 Отработка возражений
        </button>
        <button
          className={`admin-panel-tab ${activeTab === 'materials' ? 'active' : ''}`}
          onClick={() => setActiveTab('materials')}
        >
          📎 Материалы
        </button>
        <button
          className={`admin-panel-tab ${activeTab === 'group' ? 'active' : ''}`}
          onClick={() => setActiveTab('group')}
        >
          👥 Группа
        </button>
        {user?.role === 'super_admin' && (
          <>
            <button
              className={`admin-panel-tab ${activeTab === 'limits' ? 'active' : ''}`}
              onClick={() => setActiveTab('limits')}
            >
              📈 Лимиты
            </button>
            <button
              className={`admin-panel-tab ${activeTab === 'statistics' ? 'active' : ''}`}
              onClick={() => setActiveTab('statistics')}
            >
              📊 Статистика
            </button>
            <button
              className={`admin-panel-tab ${activeTab === 'roles' ? 'active' : ''}`}
              onClick={() => setActiveTab('roles')}
            >
              👑 Управление ролями
            </button>
          </>
        )}
      </div>

      {/* Tab Content */}
      <div className="admin-panel-content">
        {/* Offer Tab */}
        {activeTab === 'offer' && (
          <div className="admin-panel-section">
            <h2>Системные промпты для генерации офферов</h2>
            <div className="admin-panel-field">
              <label htmlFor="offer-system-prompt">Системный промпт:</label>
              <textarea
                id="offer-system-prompt"
                className="admin-panel-textarea"
                value={editedPrompts.offer?.systemPrompt || ''}
                onChange={(e) => handleFieldChange('offer', 'systemPrompt', e.target.value)}
                rows={20}
                placeholder="Введите системный промпт для генерации офферов"
              />
              <small className="admin-panel-hint">
                Этот промпт задает роль и стиль для модели при генерации оффера
              </small>
            </div>

            <div className="admin-panel-field">
              <label htmlFor="offer-user-prompt">Пользовательский промпт (шаблон):</label>
              <textarea
                id="offer-user-prompt"
                className="admin-panel-textarea"
                value={editedPrompts.offer?.userPrompt || ''}
                onChange={(e) => handleFieldChange('offer', 'userPrompt', e.target.value)}
                rows={15}
                placeholder="Введите шаблон пользовательского промпта"
              />
              <small className="admin-panel-hint">
                Используйте переменные: {'{topic}'}, {'{expert_info}'}, {'{analysis_section}'}, {'{posts_context}'}
              </small>
            </div>

            <div className="admin-panel-actions">
              <button
                className="admin-panel-reset-btn"
                onClick={() => handleReset('offer')}
              >
                🔄 Сбросить к умолчанию
              </button>
              <button
                className="admin-panel-save-btn"
                onClick={() => handleSave('offer')}
                disabled={saving}
              >
                {saving ? 'Сохранение...' : 'Сохранить промпты'}
              </button>
            </div>
          </div>
        )}

        {/* Post Writer Tab */}
        {activeTab === 'post_writer' && (
          <div className="admin-panel-section">
            <h2>Системные промпты для написания постов</h2>
            <div className="admin-panel-field">
              <label htmlFor="post-system-prompt">Системный промпт:</label>
              <textarea
                id="post-system-prompt"
                className="admin-panel-textarea"
                value={editedPrompts.post_writer?.systemPrompt || ''}
                onChange={(e) => handleFieldChange('post_writer', 'systemPrompt', e.target.value)}
                rows={15}
                placeholder="Введите системный промпт"
              />
            </div>

            <div className="admin-panel-field">
              <label htmlFor="post-prompt-template">Шаблон промпта:</label>
              <textarea
                id="post-prompt-template"
                className="admin-panel-textarea"
                value={editedPrompts.post_writer?.promptTemplate || ''}
                onChange={(e) => handleFieldChange('post_writer', 'promptTemplate', e.target.value)}
                rows={10}
                placeholder="Шаблон с плейсхолдерами: {topic}, {meaning_part}, {context}"
              />
              <small className="admin-panel-hint">
                Используйте плейсхолдеры: {'{topic}'}, {'{meaning_part}'}, {'{context}'}
              </small>
            </div>

            <div className="admin-panel-field">
              <label htmlFor="post-regenerate-prompt">Промпт для перегенерации:</label>
              <textarea
                id="post-regenerate-prompt"
                className="admin-panel-textarea"
                value={editedPrompts.post_writer?.regeneratePrompt || ''}
                onChange={(e) => handleFieldChange('post_writer', 'regeneratePrompt', e.target.value)}
                rows={12}
                placeholder="Системный промпт для перегенерации"
              />
            </div>

            <div className="admin-panel-field">
              <label htmlFor="post-regenerate-template">Шаблон для перегенерации:</label>
              <textarea
                id="post-regenerate-template"
                className="admin-panel-textarea"
                value={editedPrompts.post_writer?.regenerateTemplate || ''}
                onChange={(e) => handleFieldChange('post_writer', 'regenerateTemplate', e.target.value)}
                rows={10}
                placeholder="Шаблон с плейсхолдерами: {post}, {feedback}"
              />
              <small className="admin-panel-hint">
                Используйте плейсхолдеры: {'{post}'}, {'{feedback}'}
              </small>
            </div>

            <div className="admin-panel-actions">
              <button
                className="admin-panel-reset-btn"
                onClick={() => handleReset('post_writer')}
              >
                🔄 Сбросить к умолчанию
              </button>
              <button
                className="admin-panel-save-btn"
                onClick={() => handleSave('post_writer')}
                disabled={saving}
              >
                {saving ? 'Сохранение...' : 'Сохранить промпты'}
              </button>
            </div>
          </div>
        )}

        {/* Objection Handler Tab */}
        {activeTab === 'objection_handler' && (
          <div className="admin-panel-section">
            <h2>Системные промпты для отработки возражений</h2>
            <div className="admin-panel-field">
              <label htmlFor="objection-system-prompt">Системный промпт:</label>
              <textarea
                id="objection-system-prompt"
                className="admin-panel-textarea"
                value={editedPrompts.objection_handler?.systemPrompt || ''}
                onChange={(e) => handleFieldChange('objection_handler', 'systemPrompt', e.target.value)}
                rows={20}
                placeholder="Введите системный промпт"
              />
            </div>

            <div className="admin-panel-field">
              <label htmlFor="objection-user-prompt">User Prompt (шаблон запроса):</label>
              <textarea
                id="objection-user-prompt"
                className="admin-panel-textarea"
                value={editedPrompts.objection_handler?.userPrompt || ''}
                onChange={(e) => handleFieldChange('objection_handler', 'userPrompt', e.target.value)}
                rows={12}
                placeholder="Шаблон с плейсхолдерами: {objection}, {context}"
              />
              <small className="admin-panel-hint">
                Используйте плейсхолдеры: {'{objection}'}, {'{context}'}
              </small>
            </div>

            <div className="admin-panel-actions">
              <button
                className="admin-panel-reset-btn"
                onClick={() => handleReset('objection_handler')}
              >
                🔄 Сбросить к умолчанию
              </button>
              <button
                className="admin-panel-save-btn"
                onClick={() => handleSave('objection_handler')}
                disabled={saving}
              >
                {saving ? 'Сохранение...' : 'Сохранить промпты'}
              </button>
            </div>
          </div>
        )}

        {/* Materials Tab */}
        {activeTab === 'materials' && (
          <div className="admin-panel-section">
            <h2>Системные материалы</h2>
            <p className="admin-panel-description">
              Загрузите файлы, которые будут видны всем пользователям в разделе "Материалы"
            </p>

            {/* Upload Section */}
            <div className="admin-panel-upload-section">
              <input
                ref={fileInputRef}
                type="file"
                onChange={handleFileUpload}
                style={{ display: 'none' }}
                id="material-file-upload"
              />
              <label htmlFor="material-file-upload" className="admin-panel-upload-btn">
                {uploading ? '⏳ Загрузка...' : '📤 Загрузить файл'}
              </label>
              <p className="admin-panel-hint">
                Поддерживаются все типы файлов. Максимальный размер файла зависит от настроек сервера.
              </p>
            </div>

            {/* Materials List */}
            <div className="admin-panel-materials-list">
              <h3>Загруженные материалы ({materials.length})</h3>
              {materialsLoading ? (
                <div className="admin-panel-loading-small">Загрузка материалов...</div>
              ) : materials.length === 0 ? (
                <div className="admin-panel-empty">
                  <p>Нет загруженных материалов</p>
                  <p className="admin-panel-hint">Загрузите файлы, чтобы они отображались у всех пользователей</p>
                </div>
              ) : (
                <div className="admin-panel-materials-table">
                  <table>
                    <thead>
                      <tr>
                        <th>Имя файла</th>
                        <th>Размер</th>
                        <th>Дата загрузки</th>
                        <th>Действия</th>
                      </tr>
                    </thead>
                    <tbody>
                      {materials.map((material) => (
                        <tr key={material.id}>
                          <td className="admin-panel-material-name">
                            <span className="material-icon">📄</span>
                            {material.name}
                          </td>
                          <td>{formatFileSize(material.file_size)}</td>
                          <td>{new Date(material.created_at).toLocaleDateString('ru-RU', {
                            year: 'numeric',
                            month: 'short',
                            day: 'numeric',
                            hour: '2-digit',
                            minute: '2-digit'
                          })}</td>
                          <td>
                            <button
                              className="admin-panel-delete-material-btn"
                              onClick={() => handleDeleteMaterial(material.id, material.name)}
                              title="Удалить"
                            >
                              🗑️ Удалить
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>
        )}

        {/* Group Management Tab */}
        {activeTab === 'group' && <GroupManagement />}

        {/* Limits Tab (Super Admin Only) */}
        {activeTab === 'limits' && (
          <div className="admin-panel-section">
            <h2>Лимиты использования API</h2>
            <p className="admin-panel-description">
              Просмотр использования и настройка лимитов для каждого пользователя
            </p>

            {limitsLoading ? (
              <div className="admin-panel-loading-small">Загрузка данных...</div>
            ) : limitsUsers.length === 0 ? (
              <div className="admin-panel-empty"><p>Нет пользователей</p></div>
            ) : (
              <div className="admin-panel-materials-table admin-panel-limits-table">
                <table>
                  <thead>
                    <tr>
                      <th>Пользователь</th>
                      <th>Роль</th>
                      <th>AI сегодня</th>
                      <th>AI в месяце</th>
                      <th>Транскр. сегодня</th>
                      <th>Действия</th>
                    </tr>
                  </thead>
                  <tbody>
                    {limitsUsers.map((u) => {
                      const llm = u.usage?.llm || {};
                      const tr = u.usage?.transcription || {};
                      const isEditing = editingLimits && editingLimits.userId === u.id;
                      return (
                        <tr key={u.id}>
                          <td className="admin-panel-material-name">
                            <span className="material-icon">👤</span>
                            {u.username}
                          </td>
                          <td>
                            <span className={`user-role-badge user-role-${u.role}`}>
                              {u.role === 'super_admin' ? 'SA' : u.role}
                            </span>
                          </td>
                          <td>
                            {isEditing && editingLimits.usageType === 'llm' ? (
                              <input
                                type="number"
                                className="admin-panel-input admin-panel-limit-input"
                                value={editingLimits.daily}
                                onChange={(e) => setEditingLimits({...editingLimits, daily: e.target.value})}
                                placeholder="daily"
                                min="0"
                              />
                            ) : (
                              <span className={llm.daily_limit && llm.daily_used >= llm.daily_limit ? 'limit-exceeded' : ''}>
                                {llm.daily_used ?? 0} / {llm.daily_limit ?? '∞'}
                              </span>
                            )}
                          </td>
                          <td>
                            {isEditing && editingLimits.usageType === 'llm' ? (
                              <input
                                type="number"
                                className="admin-panel-input admin-panel-limit-input"
                                value={editingLimits.monthly}
                                onChange={(e) => setEditingLimits({...editingLimits, monthly: e.target.value})}
                                placeholder="monthly"
                                min="0"
                              />
                            ) : (
                              <span className={llm.monthly_limit && llm.monthly_used >= llm.monthly_limit ? 'limit-exceeded' : ''}>
                                {llm.monthly_used ?? 0} / {llm.monthly_limit ?? '∞'}
                              </span>
                            )}
                          </td>
                          <td>
                            {isEditing && editingLimits.usageType === 'transcription' ? (
                              <input
                                type="number"
                                className="admin-panel-input admin-panel-limit-input"
                                value={editingLimits.daily}
                                onChange={(e) => setEditingLimits({...editingLimits, daily: e.target.value})}
                                placeholder="daily"
                                min="0"
                              />
                            ) : (
                              <span className={tr.daily_limit && tr.daily_used >= tr.daily_limit ? 'limit-exceeded' : ''}>
                                {tr.daily_used ?? 0} / {tr.daily_limit ?? '∞'}
                              </span>
                            )}
                          </td>
                          <td className="admin-panel-limits-actions">
                            {isEditing ? (
                              <>
                                <button
                                  className="admin-panel-save-btn admin-panel-limit-btn"
                                  onClick={handleSaveLimits}
                                  disabled={savingLimits}
                                >
                                  {savingLimits ? '...' : 'OK'}
                                </button>
                                <button
                                  className="admin-panel-reset-btn admin-panel-limit-btn"
                                  onClick={() => setEditingLimits(null)}
                                >
                                  ✕
                                </button>
                              </>
                            ) : (
                              <>
                                <button
                                  className="admin-panel-limit-btn admin-panel-edit-btn"
                                  onClick={() => handleEditLimits(u.id, 'llm', llm)}
                                  title="Редактировать лимиты AI"
                                >
                                  AI
                                </button>
                                <button
                                  className="admin-panel-limit-btn admin-panel-edit-btn"
                                  onClick={() => handleEditLimits(u.id, 'transcription', tr)}
                                  title="Редактировать лимиты транскрибации"
                                >
                                  TR
                                </button>
                                <button
                                  className="admin-panel-limit-btn admin-panel-reset-limit-btn"
                                  onClick={() => {
                                    handleResetLimits(u.id, 'llm');
                                    handleResetLimits(u.id, 'transcription');
                                  }}
                                  title="Сбросить все лимиты к умолчанию"
                                >
                                  ↺
                                </button>
                              </>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}

        {/* Statistics Tab (Super Admin Only) */}
        {activeTab === 'statistics' && (
          <div className="admin-panel-section">
            <h2>Статистика пользователей</h2>
            <p className="admin-panel-description">
              Просмотр всех зарегистрированных пользователей системы
            </p>

            {/* Users List */}
            <div className="admin-panel-materials-list">
              <h3>Всего пользователей: {users.length}</h3>
              {usersLoading ? (
                <div className="admin-panel-loading-small">Загрузка пользователей...</div>
              ) : users.length === 0 ? (
                <div className="admin-panel-empty">
                  <p>Нет зарегистрированных пользователей</p>
                </div>
              ) : (
                <div className="admin-panel-materials-table">
                  <table>
                    <thead>
                      <tr>
                        <th>Имя пользователя</th>
                        <th>Email</th>
                        <th>Роль</th>
                        <th>Статус</th>
                        <th>Подтвержден</th>
                        <th>Дата регистрации</th>
                      </tr>
                    </thead>
                    <tbody>
                      {users.map((userItem) => (
                        <tr key={userItem.id}>
                          <td className="admin-panel-material-name">
                            <span className="material-icon">👤</span>
                            {userItem.username}
                          </td>
                          <td>{userItem.email}</td>
                          <td>
                            <span className={`user-role-badge user-role-${userItem.role}`}>
                              {userItem.role === 'super_admin' && '👑 '}
                              {userItem.role === 'admin' && '⭐ '}
                              {userItem.role === 'pro' && '💎 '}
                              {userItem.role === 'super_admin' ? 'Супер админ' :
                               userItem.role === 'admin' ? 'Администратор' :
                               userItem.role === 'pro' ? 'Pro пользователь' : 'Пользователь'}
                            </span>
                          </td>
                          <td>
                            <span className={`user-status-badge ${userItem.is_active ? 'active' : 'inactive'}`}>
                              {userItem.is_active ? '✓ Активен' : '✗ Неактивен'}
                            </span>
                          </td>
                          <td>
                            <span className={`user-verified-badge ${userItem.is_verified ? 'verified' : 'unverified'}`}>
                              {userItem.is_verified ? '✓ Да' : '✗ Нет'}
                            </span>
                          </td>
                          <td>{new Date(userItem.created_at).toLocaleDateString('ru-RU', {
                            year: 'numeric',
                            month: 'short',
                            day: 'numeric',
                            hour: '2-digit',
                            minute: '2-digit'
                          })}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>
        )}

        {/* Role Management Tab (Super Admin Only) */}
        {activeTab === 'roles' && (
          <div className="admin-panel-section">
            <h2>Управление ролями пользователей</h2>
            <p className="admin-panel-description">
              Изменяйте роли пользователей: назначайте администраторами или понижайте до обычных пользователей
            </p>

            <div className="admin-panel-role-form">
              <h3>Изменить роль пользователя</h3>
              <form onSubmit={handleChangeRole}>
                <div className="admin-panel-field">
                  <label htmlFor="assign-email">Email пользователя:</label>
                  <input
                    id="assign-email"
                    type="email"
                    className="admin-panel-input"
                    value={assignEmail}
                    onChange={(e) => setAssignEmail(e.target.value)}
                    placeholder="user@example.com"
                    disabled={assigning}
                    required
                  />
                  <small className="admin-panel-hint">
                    Введите email пользователя, которому хотите изменить роль
                  </small>
                </div>

                <div className="admin-panel-field">
                  <label htmlFor="select-role">Выберите роль:</label>
                  <select
                    id="select-role"
                    className="admin-panel-input admin-panel-select"
                    value={selectedRole}
                    onChange={(e) => setSelectedRole(e.target.value)}
                    disabled={assigning}
                  >
                    {user.role === 'super_admin' && (
                      <>
                        <option value="admin">Администратор</option>
                        <option value="pro">Pro пользователь</option>
                        <option value="user">Пользователь</option>
                      </>
                    )}
                    {user.role === 'admin' && (
                      <option value="pro">Pro пользователь</option>
                    )}
                  </select>
                  <small className="admin-panel-hint">
                    {user.role === 'super_admin'
                      ? 'Администраторы имеют полный доступ, Pro пользователи - к Авто-Поиску и Telegram Боту, пользователи - только к основным функциям'
                      : 'Pro пользователи имеют доступ к Авто-Поиску и Telegram Боту'}
                  </small>
                </div>

                <div className="admin-panel-actions">
                  <button
                    type="submit"
                    className="admin-panel-save-btn"
                    disabled={assigning || !assignEmail.trim()}
                  >
                    {assigning ? 'Назначение...' : '✨ Выдать роль'}
                  </button>
                </div>
              </form>
            </div>

            <div className="admin-panel-info-box">
              <h4>ℹ️ Важная информация</h4>
              <ul>
                <li>Супер администратор может назначать любые роли</li>
                <li>Администраторы могут выдавать роль Pro пользователя</li>
                <li>Pro пользователи имеют доступ к Авто-Поиску и Telegram Боту</li>
                <li>Администраторы имеют полный доступ ко всем функциям</li>
                <li>Супер администратор может быть только один (назначается вручную в БД)</li>
                <li>Вы не можете изменить свою собственную роль</li>
              </ul>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export default AdminPanel;
