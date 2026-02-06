# API Examples: Telegram Bot Message Customization

## Authentication

All endpoints require Bearer token authentication:

```bash
# Get token by logging in
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "your@email.com", "password": "your_password"}'

# Use token in subsequent requests
TOKEN="your_jwt_token_here"
```

## Example 1: Create Bot with Default Messages

```bash
curl -X POST http://localhost:8000/api/v1/telegram-bot \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Simple Survey Bot",
    "bot_token": "123456789:ABCdefGHIjklMNOpqrsTUVwxyz",
    "questions": [
      {
        "question_text": "Как вам наш продукт?",
        "question_order": 0,
        "options": [
          {"option_text": "Отлично", "option_order": 0},
          {"option_text": "Хорошо", "option_order": 1},
          {"option_text": "Плохо", "option_order": 2}
        ]
      },
      {
        "question_text": "Порекомендуете друзьям?",
        "question_order": 1,
        "options": [
          {"option_text": "Да", "option_order": 0},
          {"option_text": "Нет", "option_order": 1}
        ]
      }
    ]
  }'
```

**Result**: Bot created with default messages in Russian.

---

## Example 2: Create Bot with Custom Welcome Message

```bash
curl -X POST http://localhost:8000/api/v1/telegram-bot \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Product Launch Survey",
    "bot_token": "123456789:ABCdefGHIjklMNOpqrsTUVwxyz",
    "welcome_message": "Привет! 🚀\n\nСпасибо, что решили принять участие в нашем опросе о <b>новом продукте</b>!\n\nЭто займёт всего <i>2 минуты</i>.",
    "questions": [...]
  }'
```

**Result**: Bot shows custom welcome with HTML formatting.

---

## Example 3: Create Bot with Completion Message + Photo

**Step 1**: Upload image to materials

```bash
curl -X POST http://localhost:8000/api/v1/materials/upload \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@/path/to/completion_image.jpg"
```

Response:
```json
{
  "material": {
    "id": "abc123-def456-ghi789",
    "filename": "completion_image.jpg",
    "mime_type": "image/jpeg",
    ...
  }
}
```

**Step 2**: Create bot with media

```bash
curl -X POST http://localhost:8000/api/v1/telegram-bot \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Survey with Gift",
    "bot_token": "123456789:ABCdefGHIjklMNOpqrsTUVwxyz",
    "welcome_message": "Пройдите опрос и получите <b>подарок</b>! 🎁",
    "completion_message": "Спасибо за участие! ✅\n\n<b>Вот ваш промокод:</b>\n<code>SAVE20</code>\n\nИспользуйте его при оформлении заказа!",
    "completion_media_id": "abc123-def456-ghi789",
    "completion_media_type": "photo",
    "questions": [...]
  }'
```

**Result**:
- Welcome message with gift emoji
- After completion: Photo + completion message as caption

---

## Example 4: Create Bot with Video Completion

```bash
# Upload video first
curl -X POST http://localhost:8000/api/v1/materials/upload \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@/path/to/thank_you_video.mp4"

# Create bot
curl -X POST http://localhost:8000/api/v1/telegram-bot \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Video Thank You Bot",
    "bot_token": "123456789:ABCdefGHIjklMNOpqrsTUVwxyz",
    "completion_message": "Спасибо! Посмотрите короткое видео от нашего CEO 🎥",
    "completion_media_id": "video-material-uuid",
    "completion_media_type": "video",
    "questions": [...]
  }'
```

**Result**: Video message sent after survey completion.

---

## Example 5: Create Bot with PDF Document

```bash
# Upload PDF
curl -X POST http://localhost:8000/api/v1/materials/upload \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@/path/to/ebook.pdf"

# Create bot
curl -X POST http://localhost:8000/api/v1/telegram-bot \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Ebook Giveaway Bot",
    "bot_token": "123456789:ABCdefGHIjklMNOpqrsTUVwxyz",
    "welcome_message": "Получите <b>бесплатную книгу</b> за прохождение опроса! 📚",
    "completion_message": "Спасибо! 🎉\n\n<b>Вот ваша книга:</b>\n\"Как запустить успешный продукт\"",
    "completion_media_id": "pdf-material-uuid",
    "completion_media_type": "document",
    "questions": [...]
  }'
```

**Result**: PDF sent as document with caption.

---

## Example 6: Update Bot Messages (Bot Must Be Stopped)

```bash
# Stop bot first
curl -X POST http://localhost:8000/api/v1/telegram-bot/stop \
  -H "Authorization: Bearer $TOKEN"

# Update messages
curl -X PUT http://localhost:8000/api/v1/telegram-bot \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "welcome_message": "Новое приветствие! 👋\n\nМы обновили опрос!",
    "completion_message": "Спасибо за обратную связь! 💙"
  }'

# Start bot again
curl -X POST http://localhost:8000/api/v1/telegram-bot/start \
  -H "Authorization: Bearer $TOKEN"
```

---

## Example 7: Add Media to Existing Bot

```bash
# Stop bot
curl -X POST http://localhost:8000/api/v1/telegram-bot/stop \
  -H "Authorization: Bearer $TOKEN"

# Upload image
curl -X POST http://localhost:8000/api/v1/materials/upload \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@/path/to/image.png"

# Update bot with media
curl -X PUT http://localhost:8000/api/v1/telegram-bot \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "completion_media_id": "new-image-uuid",
    "completion_media_type": "photo"
  }'

# Start bot
curl -X POST http://localhost:8000/api/v1/telegram-bot/start \
  -H "Authorization: Bearer $TOKEN"
```

---

## Example 8: Remove Media from Bot

```bash
# Stop bot
curl -X POST http://localhost:8000/api/v1/telegram-bot/stop \
  -H "Authorization: Bearer $TOKEN"

# Remove media by setting to null
curl -X PUT http://localhost:8000/api/v1/telegram-bot \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "completion_media_id": null,
    "completion_media_type": null
  }'

# Start bot
curl -X POST http://localhost:8000/api/v1/telegram-bot/start \
  -H "Authorization: Bearer $TOKEN"
```

---

## Example 9: Get Current Bot Configuration

```bash
curl -X GET http://localhost:8000/api/v1/telegram-bot \
  -H "Authorization: Bearer $TOKEN"
```

**Response**:
```json
{
  "bot": {
    "id": "bot-uuid",
    "name": "My Survey Bot",
    "status": "running",
    "welcome_message": "Привет! 👋",
    "completion_message": "Спасибо! ✅",
    "completion_media_id": "media-uuid",
    "completion_media_type": "photo",
    "already_completed_message": "Вы уже прошли опрос.",
    "created_at": "2026-02-05T10:00:00",
    "started_at": "2026-02-05T10:05:00"
  },
  "questions": [...]
}
```

---

## Example 10: Custom "Already Completed" Message

```bash
curl -X POST http://localhost:8000/api/v1/telegram-bot \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "One-Time Survey",
    "bot_token": "123456789:ABCdefGHIjklMNOpqrsTUVwxyz",
    "already_completed_message": "Вы уже участвовали в этом опросе! 🎉\n\nМы очень ценим вашу обратную связь.\n\n<b>Следите за нашими обновлениями:</b>\n<a href=\"https://t.me/yourchannel\">Наш канал</a>",
    "questions": [...]
  }'
```

**Result**: Custom message with link when user tries /start again.

---

## HTML Formatting Examples

### Basic Formatting

```json
{
  "welcome_message": "<b>Жирный текст</b>\n<i>Курсив</i>\n<u>Подчеркнутый</u>\n<s>Зачеркнутый</s>"
}
```

### Links

```json
{
  "completion_message": "Перейдите на <a href='https://example.com'>наш сайт</a>"
}
```

### Code

```json
{
  "completion_message": "Ваш промокод: <code>SAVE20</code>"
}
```

### Preformatted

```json
{
  "completion_message": "<pre>Ваши ответы:\n1. Да\n2. Нет</pre>"
}
```

### Combined

```json
{
  "welcome_message": "Привет! 👋\n\n<b>Пройдите опрос</b> и получите:\n\n1. <i>Скидку 20%</i>\n2. <code>Промокод</code>\n3. <a href='https://example.com'>Доступ к материалам</a>"
}
```

---

## Error Handling

### Bot Already Exists

```bash
# Trying to create second bot
curl -X POST http://localhost:8000/api/v1/telegram-bot \
  -H "Authorization: Bearer $TOKEN" \
  -d '{...}'
```

**Response** (400):
```json
{
  "detail": "You already have a bot. Delete your existing bot first."
}
```

### Update While Running

```bash
# Trying to update without stopping
curl -X PUT http://localhost:8000/api/v1/telegram-bot \
  -H "Authorization: Bearer $TOKEN" \
  -d '{...}'
```

**Response** (400):
```json
{
  "detail": "Cannot update bot while it is running. Stop the bot first."
}
```

### Invalid Media ID

```bash
curl -X PUT http://localhost:8000/api/v1/telegram-bot \
  -H "Authorization: Bearer $TOKEN" \
  -d '{
    "completion_media_id": "non-existent-uuid",
    "completion_media_type": "photo"
  }'
```

**Response** (500):
```json
{
  "detail": "Failed to start bot: Material not found"
}
```

---

## Best Practices

### 1. Always Stop Before Update

```bash
# ✅ Correct
curl -X POST .../stop
curl -X PUT .../telegram-bot -d '{...}'
curl -X POST .../start

# ❌ Wrong
curl -X PUT .../telegram-bot -d '{...}'  # Will fail if running
```

### 2. Upload Media Before Creating Bot

```bash
# ✅ Correct
MEDIA_ID=$(curl -X POST .../materials/upload -F "file=@image.jpg" | jq -r '.material.id')
curl -X POST .../telegram-bot -d "{\"completion_media_id\": \"$MEDIA_ID\", ...}"

# ❌ Wrong
curl -X POST .../telegram-bot -d '{"completion_media_id": "???", ...}'  # No material yet
```

### 3. Test Messages with Markdown

```bash
# Test HTML rendering first
echo "Привет! <b>Жирный</b> и <i>курсив</i>" | \
  python -c "import html; print(html.escape(input()))"
```

### 4. Keep File Sizes Small

- Photos: < 5MB recommended
- Videos: < 10MB recommended
- Documents: < 10MB recommended

### 5. Use Meaningful Default Messages

Don't leave messages empty - always provide friendly defaults.

---

## Quick Reference

| Field | Type | Default | HTML | Required |
|-------|------|---------|------|----------|
| `welcome_message` | string | "Добро пожаловать! 👋" | ✅ | No |
| `completion_message` | string | "Спасибо за участие..." | ✅ | No |
| `already_completed_message` | string | "Вы уже прошли опрос..." | ✅ | No |
| `completion_media_id` | string | null | - | No |
| `completion_media_type` | enum | null | - | If media_id set |

**Media Types**: `photo`, `video`, `document`

**Supported HTML Tags**: `<b>`, `<i>`, `<u>`, `<s>`, `<code>`, `<pre>`, `<a>`

---

**Last Updated**: February 5, 2026
