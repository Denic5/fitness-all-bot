import os
import base64
import uuid
import requests
import urllib3
from dotenv import load_dotenv

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
load_dotenv()

# 🔥 ВАЖНО: USER_DATA удалён — теперь все пользователи в БД

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
GIGACHAT_CREDENTIALS = os.getenv("GIGACHAT_CREDENTIALS")
GIGACHAT_SCOPE = os.getenv("GIGACHAT_SCOPE", "GIGACHAT_API_PERS")
GIGACHAT_BASE_URL = os.getenv("GIGACHAT_BASE_URL", "https://api.giga.chat/v1")
GIGACHAT_MODEL = os.getenv("GIGACHAT_MODEL", "GigaChat-3-Pro")
DB_PATH = os.getenv("DB_PATH", "data/agent.db")


def get_gigachat_token():
    """Получение токена GigaChat по OAuth."""
    if not GIGACHAT_CREDENTIALS:
        raise ValueError("GIGACHAT_CREDENTIALS не найден в .env")

    auth_b64 = base64.b64encode(GIGACHAT_CREDENTIALS.encode('utf-8')).decode('utf-8')
    rq_uid = str(uuid.uuid4())
    headers = {
        'Authorization': f'Basic {auth_b64}',
        'RqUID': rq_uid,
        'Content-Type': 'application/x-www-form-urlencoded',
        'Accept': 'application/json'
    }
    payload = f"scope={GIGACHAT_SCOPE}"
    url = "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"

    response = requests.post(url, headers=headers, data=payload, verify=False, timeout=10)
    if response.status_code == 200:
        return response.json()["access_token"]
    else:
        raise Exception(f"OAuth ошибка {response.status_code}: {response.text}")
    