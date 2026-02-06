# Testing Guide: Telegram Bot Message Customization

## Quick Verification Checklist

### ✅ Phase 1: Code & Database (COMPLETED)

- [x] Database columns added
- [x] Backend models updated
- [x] Backend service logic updated
- [x] Worker models updated
- [x] Worker handlers updated
- [x] Services restarted
- [x] No compilation errors

### ⏳ Phase 2: API Testing (TODO)

#### Test 1: Create Bot with Default Messages

```bash
curl -X POST http://localhost:8000/api/v1/telegram-bot \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Test Bot 1",
    "bot_token": "YOUR_BOT_TOKEN",
    "questions": [
      {
        "question_text": "Вопрос 1?",
        "question_order": 0,
        "options": [
          {"option_text": "Да", "option_order": 0},
          {"option_text": "Нет", "option_order": 1}
        ]
      }
    ]
  }'
```

**Expected**: Bot created with default messages.

#### Test 2: Create Bot with Custom Messages

```bash
curl -X POST http://localhost:8000/api/v1/telegram-bot \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Test Bot 2",
    "bot_token": "YOUR_BOT_TOKEN",
    "welcome_message": "Привет! Это <b>кастомное</b> приветствие! 👋",
    "completion_message": "Спасибо! <i>Ваши ответы получены.</i> ✅",
    "already_completed_message": "Вы уже участвовали в опросе! 🎉",
    "questions": [...]
  }'
```

**Expected**: Bot created with custom messages.

#### Test 3: Update Bot Messages

```bash
curl -X PUT http://localhost:8000/api/v1/telegram-bot \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "welcome_message": "Новое приветствие!",
    "completion_message": "Новое финальное сообщение!"
  }'
```

**Expected**: Messages updated (bot must be stopped).

#### Test 4: Get Bot Configuration

```bash
curl -X GET http://localhost:8000/api/v1/telegram-bot \
  -H "Authorization: Bearer YOUR_TOKEN"
```

**Expected**: Response includes all message fields.

### ⏳ Phase 3: Telegram Bot Testing (TODO)

#### Test 5: Welcome Message Flow

1. Start bot via API: `POST /api/v1/telegram-bot/start`
2. Open Telegram and find your bot
3. Send `/start` command
4. **Expected**:
   - Message 1: Welcome message with HTML formatting
   - Message 2: First question with inline buttons

#### Test 6: Completion Without Media

1. Answer all questions
2. **Expected**:
   - Previous message buttons removed OR message replaced
   - Completion message shown with HTML formatting
   - No media attached

#### Test 7: Completion With Photo

**Setup**:
1. Upload an image via materials API
2. Note the material ID
3. Update bot:
```bash
curl -X PUT http://localhost:8000/api/v1/telegram-bot \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -d '{
    "completion_media_id": "MATERIAL_UUID",
    "completion_media_type": "photo",
    "completion_message": "Спасибо! <b>Вот ваш подарок:</b>"
  }'
```
4. Restart bot

**Test**:
1. Complete survey
2. **Expected**:
   - Photo sent with caption = completion_message
   - HTML formatting works in caption

#### Test 8: Completion With Video

Same as Test 7, but with:
- `completion_media_type: "video"`
- Upload MP4 video file

#### Test 9: Completion With Document

Same as Test 7, but with:
- `completion_media_type: "document"`
- Upload PDF file

#### Test 10: Already Completed Message

1. Complete survey (see completion message)
2. Send `/start` again
3. **Expected**: Custom "already completed" message

#### Test 11: HTML Formatting

Test various HTML tags in messages:

```json
{
  "welcome_message": "Привет! <b>Жирный</b>, <i>курсив</i>, <u>подчеркнутый</u>",
  "completion_message": "<code>Код</code> и <a href='https://example.com'>ссылка</a>"
}
```

**Expected**: All tags render correctly in Telegram.

### ⏳ Phase 4: Edge Cases (TODO)

#### Test 12: Large File (>10MB)

1. Upload large video (>10MB)
2. Set as completion media
3. Complete survey
4. **Expected**: May fail or timeout
   - **Solution**: Add file size validation

#### Test 13: Deleted Media File

1. Set completion_media_id
2. Delete material from database
3. Start bot
4. **Expected**:
   - Worker logs error
   - completion_media_data = None
   - Bot uses text-only completion

#### Test 14: Wrong Media Type

1. Upload PDF file
2. Set `completion_media_type: "photo"`
3. **Expected**:
   - Should fail with validation error (if validation added)
   - OR Telegram rejects the file

#### Test 15: Invalid HTML

1. Set message with script tags: `<script>alert('xss')</script>`
2. **Expected**: Telegram strips dangerous tags, shows plain text

#### Test 16: Empty Messages

1. Set `welcome_message: ""`
2. **Expected**:
   - May show empty message OR
   - Should validate non-empty in backend

### ⏳ Phase 5: Performance Testing (TODO)

#### Test 17: Multiple Completions with Media

1. 10+ users complete survey simultaneously
2. **Expected**:
   - All receive media successfully
   - No memory issues
   - Check worker memory usage

#### Test 18: Bot Restart with Media

1. Configure bot with media
2. Start bot (media loaded to memory)
3. Restart worker service
4. **Expected**:
   - Media reloaded on startup
   - Still works after restart

## Validation Rules (To Be Added)

Recommended validations to add:

1. **File Size**: Max 10MB for completion media
2. **MIME Type**: Validate media_type matches file MIME type
3. **Non-Empty**: Messages should not be empty strings
4. **HTML Sanitization**: Warn about unsupported tags
5. **Material Exists**: Check material exists before setting completion_media_id

## Success Criteria

✅ All API tests pass
✅ Welcome message appears separately
✅ HTML formatting works
✅ Media sent successfully (photo/video/document)
✅ "Already completed" message customizable
✅ No crashes or errors in logs
✅ Backwards compatible (existing bots work)

## Known Issues

1. **Bot Conflicts**: Multiple bot instances cause "terminated by other getUpdates" errors
   - Not related to this implementation
   - Existing issue in deployment

2. **Base64 Memory**: Large files use significant memory
   - Recommended: Add file size limits
   - Alternative: Stream files instead of base64

3. **No UI Yet**: Currently API-only
   - Frontend UI for message customization needed
   - Media upload UI needed

## Next Steps

1. ✅ Backend implementation (DONE)
2. ⏳ Manual API testing
3. ⏳ Telegram bot E2E testing
4. ⏳ Add validation rules
5. ⏳ Build frontend UI
6. ⏳ Update user documentation

---

**Status**: Implementation complete, ready for testing
**Testing Required**: API + Telegram E2E
**Documentation**: See TELEGRAM_BOT_CUSTOMIZATION.md
