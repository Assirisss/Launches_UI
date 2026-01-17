import requests
import json
import base64

# Ваши данные
ENDPOINT_ID = "gx1ec86mzbk43s"
API_KEY = "rpa_DBZWQ6KL394N0AYGXVACTWI3VJ84VI427JBB571Y1216v3"

url = f"https://api.runpod.ai/v2/{ENDPOINT_ID}/runsync"

headers = {
    "Content-Type": "application/json",
    "Authorization": f"Bearer {API_KEY}"
}

# Читаем локальный файл и конвертируем в base64
audio_file = "files_for_test/output000.mp3"
with open(audio_file, "rb") as f:
    audio_bytes = f.read()
    audio_base64 = base64.b64encode(audio_bytes).decode('utf-8')

payload = {
    "input": {
        "audio_base64": audio_base64,  # Используем base64 вместо URL
        "model": "medium",
        "language": "ru"  # Если файл на русском
    }
}

print(f"Отправка запроса на транскрипцию {audio_file}...")
response = requests.post(url, headers=headers, json=payload, timeout=300)

if response.status_code == 200:
    result = response.json()
    print("\n✅ Транскрипция завершена!")
    print(f"Текст: {result['output']['transcription']}")
    print(f"\nВремя выполнения: {result.get('executionTime', 'N/A')} мс")
else:
    print(f"❌ Ошибка: {response.status_code}")
    print(response.text)
