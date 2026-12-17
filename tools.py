import requests
import json
import urllib.parse
from datetime import datetime, timedelta
from database import db


def calculate_bmi_and_body_metrics(user_id):
    """ИМТ + индекс талия/бедра + риски по ВОЗ."""
    user = db.get_user(user_id)
    if not user:
        return {"error": "Пользователь не найден"}

    weight = user["weight_kg"]
    height_m = user["height_cm"] / 100
    bmi = weight / (height_m ** 2)

    if bmi < 18.5:
        bmi_cat = "Недостаточный вес"
    elif bmi < 25:
        bmi_cat = "Норма"
    elif bmi < 30:
        bmi_cat = "Избыточный вес (предожирение)"
    elif bmi < 35:
        bmi_cat = "Ожирение I степени"
    else:
        bmi_cat = "Ожирение II+ степени"

    result = {
        "bmi": round(bmi, 1),
        "bmi_category": bmi_cat,
        "weight_kg": weight,
        "height_cm": user["height_cm"],
        "age": user["age"],
        "gender": user["gender"]
    }

    waist = user.get("waist_cm")
    hips = user.get("hips_cm")
    gender = (user["gender"] or "").lower()
    is_male = gender in ['мужской', 'мужчина', 'male']

    if waist and hips and hips > 0:
        whr = waist / hips
        if is_male:
            if whr < 0.9:
                whr_cat = "Норма (гиноидный тип)"
            elif whr < 1.0:
                whr_cat = "Умеренный риск (смешанный тип)"
            else:
                whr_cat = "Высокий риск (абдоминальный тип)"
        else:
            if whr < 0.8:
                whr_cat = "Норма"
            elif whr < 0.85:
                whr_cat = "Умеренный риск"
            else:
                whr_cat = "Высокий риск"
        result["whr"] = round(whr, 2)
        result["whr_category"] = whr_cat

    if waist:
        if is_male:
            if waist < 94:
                waist_risk = "Низкий риск"
            elif waist < 102:
                waist_risk = "Повышенный риск"
            else:
                waist_risk = "Высокий риск (метаболические осложнения)"
        else:
            if waist < 80:
                waist_risk = "Низкий риск"
            elif waist < 88:
                waist_risk = "Повышенный риск"
            else:
                waist_risk = "Высокий риск"
        result["waist_cm"] = waist
        result["waist_risk"] = waist_risk

    if hips:
        result["hips_cm"] = hips
    if user.get("chest_cm"):
        result["chest_cm"] = user["chest_cm"]

    return result


def calculate_bmr_and_tdee(user_id):
    user = db.get_user(user_id)
    if not user:
        return {"error": "Пользователь не найден"}

    weight = user["weight_kg"]
    height = user["height_cm"]
    age = user["age"]
    gender = (user["gender"] or "").lower()

    if gender in ['мужской', 'мужчина', 'male']:
        bmr = 10 * weight + 6.25 * height - 5 * age + 5
    else:
        bmr = 10 * weight + 6.25 * height - 5 * age - 161

    tdee = bmr * 1.55
    deficit_calories = tdee * 0.85
    protein_target = round(weight * 1.8)

    return {
        "bmr": round(bmr),
        "tdee": round(tdee),
        "deficit_target": round(deficit_calories),
        "protein_target_g": protein_target,
        "recommendation": f"Цель: {round(deficit_calories)} ккал/день, белок {protein_target}г"
    }


def estimate_kettlebell_workout_calories(user_id, duration_minutes=35):
    user = db.get_user(user_id)
    weight = user["weight_kg"] if user else 80
    calories_burned = 8.0 * weight * (duration_minutes / 60)
    return {
        "duration_minutes": duration_minutes,
        "calories_burned": round(calories_burned),
        "exercise": "Тренировка с гирей 16кг"
    }


def save_weight_log(user_id, weight_kg, notes=""):
    return db.save_weight(user_id, weight_kg, notes)


def get_weight_progress(user_id, days=7):
    latest = db.get_latest_weight(user_id)
    if not latest:
        return {
            "error": "Нет данных о весе",
            "message": "Ты еще не записывал свой вес. Напиши 'Запиши вес XX кг'."
        }
    change = db.get_weight_change(user_id, days)
    result = {"latest_weight": latest[1], "latest_date": latest[0]}
    if change:
        result["change_kg"] = change["change_kg"]
        result["period_days"] = days
        if change["change_kg"] < 0:
            result["message"] = f"Отлично! Ты сбросил {abs(change['change_kg'])} кг за {days} дней!"
        elif change["change_kg"] > 0:
            result["message"] = f"За {days} дней вес увеличился на {change['change_kg']} кг"
        else:
            result["message"] = f"За {days} дней вес не изменился"
    else:
        result["message"] = "Недостаточно данных для анализа."
    return result


def search_food_calories(food_name):
    url = "https://ru.openfoodfacts.org/cgi/search.pl"
    params = {
        "search_terms": food_name,
        "search_simple": 1,
        "action": "process",
        "json": 1
    }
    try:
        response = requests.get(url, params=params, timeout=5)
        data = response.json()
        if data.get("products"):
            product = data["products"][0]
            nutriments = product.get("nutriments", {})
            return {
                "product": product.get("product_name", food_name),
                "calories_per_100g": nutriments.get("energy-kcal_100g", "неизвестно"),
                "protein_per_100g": nutriments.get("proteins_100g", 0),
                "carbs_per_100g": nutriments.get("carbohydrates_100g", 0),
                "fat_per_100g": nutriments.get("fat_100g", 0)
            }
        return {"error": f"Продукт '{food_name}' не найден"}
    except Exception as e:
        return {"error": f"Ошибка поиска: {str(e)}"}


def save_workout_log(user_id, exercise, sets, reps, weight_kg, notes=""):
    return db.save_workout(user_id, exercise, sets, reps, weight_kg, notes)


def save_meal_log(user_id, meal_type, food, calories, protein=0, carbs=0, fat=0):
    return db.save_meal(user_id, meal_type, food, calories, protein, carbs, fat)


def get_daily_report(user_id):
    report = db.get_daily_report(user_id)
    target = calculate_bmr_and_tdee(user_id)["deficit_target"]
    report["target_calories"] = target
    report["remaining"] = target - report["total_calories"]
    return report


def get_remaining_calories(user_id):
    target = calculate_bmr_and_tdee(user_id)["deficit_target"]
    consumed = db.get_daily_calories(user_id)
    remaining = target - consumed
    return {
        "target_calories": target,
        "consumed_calories": consumed,
        "remaining_calories": remaining,
        "message": f"Цель: {target} ккал. Съедено: {consumed} ккал. Осталось: {remaining} ккал."
    }


def generate_calories_chart(user_id):
    dates, calories = [], []
    for i in range(7):
        date = datetime.now() - timedelta(days=i)
        date_str = date.strftime("%Y-%m-%d")
        dates.append(date.strftime("%d.%m"))
        db.cursor.execute(
            "SELECT SUM(calories) FROM meals WHERE user_id = ? AND date LIKE ?",
            (user_id, f"{date_str}%")
        )
        result = db.cursor.fetchone()[0]
        calories.append(result if result else 0)
    dates.reverse()
    calories.reverse()

    chart_config = {
        "type": "line",
        "data": {
            "labels": dates,
            "datasets": [{
                "label": "Калории (ккал)",
                "data": calories,
                "borderColor": "rgb(75, 192, 192)",
                "backgroundColor": "rgba(75, 192, 192, 0.2)",
                "tension": 0.3,
                "fill": True
            }]
        },
        "options": {
            "responsive": True,
            "plugins": {
                "title": {"display": True, "text": "Динамика калорий за 7 дней", "font": {"size": 16}},
                "legend": {"display": True}
            },
            "scales": {"y": {"beginAtZero": True, "title": {"display": True, "text": "Калории"}}}
        }
    }
    chart_url = (
        f"https://quickchart.io/chart?c={urllib.parse.quote(json.dumps(chart_config))}"
        f"&width=600&height=400&backgroundColor=white"
    )
    return {
        "chart_url": chart_url,
        "description": f"График калорий за последние 7 дней. Среднее: {sum(calories) // 7} ккал/день"
    }


AVAILABLE_TOOLS = {
    "calculate_bmi_and_body_metrics": calculate_bmi_and_body_metrics,
    "calculate_bmr_and_tdee": calculate_bmr_and_tdee,
    "estimate_kettlebell_workout_calories": estimate_kettlebell_workout_calories,
    "search_food_calories": search_food_calories,
    "save_workout_log": save_workout_log,
    "save_meal_log": save_meal_log,
    "get_daily_report": get_daily_report,
    "get_remaining_calories": get_remaining_calories,
    "generate_calories_chart": generate_calories_chart,
    "save_weight_log": save_weight_log,
    "get_weight_progress": get_weight_progress
}
