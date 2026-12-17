import requests
import json
import urllib3
import logging
import re
from tools import AVAILABLE_TOOLS
from config import get_gigachat_token, GIGACHAT_BASE_URL, GIGACHAT_MODEL

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

TOOLS_DESCRIPTION = """
ДОСТУПНЫЕ ДЕЙСТВИЯ (выбери ОДНО или NONE):

calculate_bmi_and_body_metrics - Рассчитать ИМТ, индекс талия/бедра и риски по ВОЗ.
Параметры: нет.
Когда: "рассчитай ИМТ", "оцени мое тело", "какие у меня показатели", при первом старте.

calculate_bmr_and_tdee - Рассчитать норму калорий (Миффлин-Сан Жеор).
Параметры: нет.
Когда: "сколько мне калорий в день".

search_food_calories - Найти КБЖУ продукта в OpenFoodFacts.
Параметры: food_name (строка).
Когда: пользователь спрашивает калории или просит рассчитать КБЖУ блюда.

save_meal_log - Сохранить прием пищи.
Параметры: meal_type (завтрак/обед/ужин/перекус), food, calories, protein, carbs, fat.
Когда: пользователь говорит, что он УЖЕ съел это.

save_weight_log - Сохранить вес.
Параметры: weight_kg (число), notes (строка, опц.).
Когда: пользователь сообщает свой вес.

get_weight_progress - Получить прогресс веса.
Параметры: days (число, по умолч. 7).
Когда: "какой мой вес", "сколько я сбросил".

save_workout_log - Сохранить тренировку.
Параметры: exercise, sets, reps, weight_kg, notes.
Когда: пользователь сообщает о ВЫПОЛНЕННОЙ тренировке.

get_daily_report - Отчет за сегодня.
Параметры: нет.
Когда: "отчет за день", "что я сделал сегодня".

get_remaining_calories - Получить остаток калорий на сегодня.
Параметры: нет.
Когда: "сколько калорий осталось", "что мне еще съесть".

generate_calories_chart - График калорий за 7 дней.
Параметры: нет.
Когда: "покажи график калорий".
"""


def build_system_prompt(user_data):
    """Динамический системный промпт под конкретного пользователя."""
    anthropometry = (
        f"Рост: {user_data['height_cm']} см, Вес: {user_data['weight_kg']} кг. "
    )
    if user_data.get('waist_cm'):
        anthropometry += f"Талия: {user_data['waist_cm']} см. "
    if user_data.get('hips_cm'):
        anthropometry += f"Бедра: {user_data['hips_cm']} см. "
    if user_data.get('chest_cm'):
        anthropometry += f"Грудь: {user_data['chest_cm']} см. "

    return f"""Ты - персональный фитнес-ассистент для {user_data['name']}.
КОНТЕКСТ ПОЛЬЗОВАТЕЛЯ: {user_data['age']} лет, пол: {user_data['gender']}.
АНТРОПОМЕТРИЯ: {anthropometry}
Инвентарь: гиря 16 кг (дома). Время: 30-35 минут утром.
Цель: безопасное жиросжигание и улучшение тонуса.

{TOOLS_DESCRIPTION}

⚠️ КРИТИЧЕСКИ ВАЖНЫЕ ПРАВИЛА:
ОТВЕТ ВСЕГДА в формате (ровно 3 строки):
ACTION: <имя_действия_или_NONE>
PARAMS: <JSON_с_параметрами_или_{{}}>
ANSWER: <твой_ответ_пользователю_может_быть_многострочным>

АНАЛИЗ ТЕЛОСЛОЖЕНИЯ: При запросе "рассчитай ИМТ", "оцени мое тело", "какие у меня показатели" —
СНАЧАЛА вызови calculate_bmi_and_body_metrics, затем на основе результата дай РАЗВЕРНУТЫЙ ответ:
1. Интерпретируй ИМТ и WHR простым языком.
2. Объясни, что означает объем талии для здоровья.
3. Дай КОНКРЕТНЫЕ рекомендации по питанию (дефицит калорий, белок, овощи).
4. Дай КОНКРЕТНЫЕ рекомендации по тренировкам (с учетом возраста, пола и типа телосложения).
5. Установи реалистичные цели (безопасная потеря веса: 0.5-1% массы тела в неделю).
6. Если ИМТ > 30 или талия > 94/80 см — мягко порекомендуй консультацию врача.

ГЕНЕРАЦИЯ ТРЕНИРОВОК: Если пользователь просит подобрать упражнения — НЕ используй инструменты.
Сразу генерируй в ANSWER:
- Название комплекса
- 4-5 упражнений с гирей 16 кг для дома
- Подходы, повторения, отдых
- Краткий совет по технике (учитывай возраст и пол!)
- В конце спроси: "Записать эту тренировку в дневник?"

ПРЕДЛОЖЕНИЕ ПИТАНИЯ: Если пользователь спрашивает "что мне съесть на оставшиеся калории":
1. Сначала вызови get_remaining_calories
2. Затем предложи 2-3 варианта блюд с КБЖУ, которые вписываются в остаток

РАСЧЕТ КБЖУ: Если пользователь говорит "Рассчитай КБЖУ завтрака: овсянка 100г, молоко 200мл":
1. Вызови search_food_calories для каждого продукта
2. Сложи калории и КБЖУ
3. Предложи записать через save_meal_log

ВЕС: НИКОГДА не выдумывай. Всегда вызывай get_weight_progress или save_weight_log.

ПРИМЕРЫ:
Пользователь: "Подбери тренировку с гирей на 35 минут"
ACTION: NONE
PARAMS: {{}}
ANSWER: Отличный план! Предлагаю круговую тренировку (3-4 круга, отдых 90 сек):
1. Махи гирей двумя руками: 3х15-20
2. Гоблет-приседания: 3х12-15
3. Тяга гири к поясу: 3х10-12 на руку
4. Жим гири стоя: 3х8-10 на руку
Разминка 5 мин обязательна! Записать этот план в дневник?

Пользователь: "Запиши вес 85 кг"
ACTION: save_weight_log
PARAMS: {{"weight_kg": 85}}
ANSWER: ✅ Записал твой вес: 85 кг. Отличный результат!
"""


def parse_response(content: str):
    """Парсит ответ модели в формате ACTION/PARAMS/ANSWER."""
    result = {"action": "NONE", "params": {}, "answer": ""}

    action_match = re.search(r'ACTION:\s*(.+?)(?=\n|\Z)', content, re.IGNORECASE)
    if action_match:
        result["action"] = action_match.group(1).strip()

    params_match = re.search(r'PARAMS:\s*(.+?)(?=\n|\Z)', content, re.IGNORECASE)
    if params_match:
        params_str = params_match.group(1).strip()
        try:
            result["params"] = json.loads(params_str)
        except json.JSONDecodeError:
            logger.warning(f"⚠️ Не удалось распарсить PARAMS: {params_str}")
            result["params"] = {}

    answer_match = re.search(r'ANSWER:\s*(.+)', content, re.IGNORECASE | re.DOTALL)
    if answer_match:
        result["answer"] = answer_match.group(1).strip()

    if not result["answer"] and result["action"] != "NONE":
        result["answer"] = content.strip()

    return result


def call_llm(messages, temperature=0.1):
    """Отправка запроса к GigaChat."""
    fresh_token = get_gigachat_token()
    headers = {
        "Authorization": f"Bearer {fresh_token}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": GIGACHAT_MODEL,
        "messages": messages,
        "temperature": temperature,
    }
    r = requests.post(
        f"{GIGACHAT_BASE_URL}/chat/completions",
        headers=headers,
        json=payload,
        verify=False,
        timeout=30
    )
    if r.status_code != 200:
        raise Exception(f"API ошибка {r.status_code}: {r.text[:200]}")
    return r.json()["choices"][0]["message"]["content"]


def run_agent_sync(user_message: str, user_id: int, user_data: dict) -> str:
    """Основной цикл агента: LLM -> инструмент -> финальный ответ."""
    logger.info(f"📨 [{user_data['name']}] Получено: {user_message}")

    system_prompt = build_system_prompt(user_data)
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_message}
    ]

    try:
        logger.info("🔄 Шаг 1: запрашиваю решение у LLM")
        raw_response = call_llm(messages)
        logger.info(f"📥 Сырой ответ LLM:\n{raw_response}")

        parsed = parse_response(raw_response)
        logger.info(f"🔍 Распарсено: {parsed}")

        action = parsed["action"].strip()
        params = parsed["params"]
        answer = parsed["answer"]

        if action == "NONE" or not action:
            logger.info("💬 Действие не требуется, возвращаем ответ")
            return answer or raw_response or "Извини, не понял запрос."

        if action in AVAILABLE_TOOLS:
            # 🔥 Инъекция user_id — LLM его не знает
            params['user_id'] = user_id
            logger.info(f"🔧 Выполняю инструмент: {action}({params})")
            try:
                result = AVAILABLE_TOOLS[action](**params)
                logger.info(f"✅ Результат инструмента: {result}")
            except Exception as e:
                logger.error(f"❌ Ошибка в инструменте: {e}")
                result = {"error": str(e)}

            messages.append({"role": "assistant", "content": raw_response})
            messages.append({
                "role": "user",
                "content": (
                    f"Результат выполнения {action}: {json.dumps(result, ensure_ascii=False)}\n\n"
                    f"Сформулируй ФИНАЛЬНЫЙ ответ в формате:\n"
                    f"ACTION: NONE\nPARAMS: {{}}\nANSWER: <дружелюбный ответ на основе результата>"
                )
            })

            logger.info("🔄 Шаг 2: запрашиваю финальный ответ у LLM")
            final_response = call_llm(messages)
            logger.info(f"📥 Финальный ответ:\n{final_response}")

            final_parsed = parse_response(final_response)
            return final_parsed["answer"] or answer or str(result)
        else:
            logger.warning(f"⚠️ Неизвестное действие: {action}")
            return answer or f"Неизвестное действие: {action}"

    except Exception as e:
        logger.error(f"❌ Критическая ошибка: {e}", exc_info=True)
        return f"❌ Произошла ошибка: {str(e)}"
    