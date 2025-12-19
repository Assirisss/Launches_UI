import React from 'react';
import './TelegramPreview.css';

/**
 * Парсит Telegram Markdown форматирование и возвращает массив элементов
 */
function parseTelegramMarkdown(text) {
  if (!text) return [];
  
  const elements = [];
  let index = 0;
  const textLength = text.length;
  
  // Регулярные выражения для различных типов форматирования (в порядке приоритета)
  const patterns = [
    { regex: /\*\*([^*]+)\*\*/g, type: 'bold' },      // **жирный**
    { regex: /\*([^*\n]+)\*/g, type: 'bold' },        // *жирный* (не включая переносы)
    { regex: /__([^_]+)__/g, type: 'italic' },        // __курсив__
    { regex: /_([^_\n]+)_/g, type: 'italic' },        // _курсив_ (не включая переносы)
    { regex: /`([^`]+)`/g, type: 'code' },           // `код`
    { regex: /\[([^\]]+)\]\(([^)]+)\)/g, type: 'link' }, // [текст](url)
    { regex: /~([^~]+)~/g, type: 'strikethrough' },   // ~зачеркнутый~
  ];
  
  // Находим все совпадения
  const matches = [];
  patterns.forEach(({ regex, type }) => {
    let match;
    regex.lastIndex = 0;
    while ((match = regex.exec(text)) !== null) {
      matches.push({
        type,
        start: match.index,
        end: match.index + match[0].length,
        content: match[1] || match[0],
        url: match[2] || null,
        fullMatch: match[0]
      });
    }
  });
  
  // Сортируем по позиции начала
  matches.sort((a, b) => a.start - b.start);
  
  // Удаляем перекрывающиеся совпадения (оставляем первое)
  const filteredMatches = [];
  let lastEnd = 0;
  for (const match of matches) {
    if (match.start >= lastEnd) {
      filteredMatches.push(match);
      lastEnd = match.end;
    }
  }
  
  // Строим массив элементов
  for (const match of filteredMatches) {
    // Добавляем текст до совпадения
    if (match.start > index) {
      const plainText = text.substring(index, match.start);
      if (plainText) {
        elements.push({ type: 'text', content: plainText });
      }
    }
    
    // Добавляем форматированный элемент
    if (match.type === 'link') {
      elements.push({
        type: 'link',
        content: match.content,
        url: match.url
      });
    } else {
      elements.push({
        type: match.type,
        content: match.content
      });
    }
    
    index = match.end;
  }
  
  // Добавляем оставшийся текст
  if (index < textLength) {
    const plainText = text.substring(index);
    if (plainText) {
      elements.push({ type: 'text', content: plainText });
    }
  }
  
  // Если не было совпадений, возвращаем весь текст как обычный
  if (elements.length === 0) {
    return [{ type: 'text', content: text }];
  }
  
  return elements;
}

/**
 * Рендерит элемент с форматированием
 */
function renderElement(element, key) {
  switch (element.type) {
    case 'bold':
      return <strong key={key}>{element.content}</strong>;
    case 'italic':
      return <em key={key}>{element.content}</em>;
    case 'code':
      return <code key={key}>{element.content}</code>;
    case 'link':
      return (
        <a key={key} href={element.url} target="_blank" rel="noopener noreferrer">
          {element.content}
        </a>
      );
    case 'strikethrough':
      return <del key={key}>{element.content}</del>;
    case 'text':
      // Сохраняем переносы строк и обрабатываем текст построчно
      const lines = element.content.split('\n');
      if (lines.length === 1) {
        return <span key={key}>{element.content}</span>;
      }
      return (
        <React.Fragment key={key}>
          {lines.map((line, i) => (
            <React.Fragment key={`${key}-line-${i}`}>
              {line}
              {i < lines.length - 1 && <br />}
            </React.Fragment>
          ))}
        </React.Fragment>
      );
    default:
      return <span key={key}>{element.content}</span>;
  }
}

function TelegramPreview({ text }) {
  if (!text) {
    return (
      <div className="telegram-preview telegram-preview-empty">
        <p>Введите текст для предпросмотра</p>
      </div>
    );
  }
  
  const elements = parseTelegramMarkdown(text);
  
  return (
    <div className="telegram-preview">
      <div className="telegram-preview-content">
        {elements.map((element, index) => renderElement(element, index))}
      </div>
    </div>
  );
}

export default TelegramPreview;
