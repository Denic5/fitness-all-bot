import sqlite3
import os
from datetime import datetime
from config import DB_PATH

os.makedirs(os.path.dirname(os.path.abspath(DB_PATH)), exist_ok=True)


class Database:
    """Работа с SQLite: пользователи, тренировки, питание, вес."""

    def __init__(self):
        self.conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        self.cursor = self.conn.cursor()
        self._create_tables()

    def _create_tables(self):
        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                name TEXT,
                gender TEXT,
                age INTEGER,
                height_cm REAL,
                weight_kg REAL,
                waist_cm REAL,
                hips_cm REAL,
                chest_cm REAL,
                created_at TEXT
            )
        """)
        # 🔧 Безопасная миграция: добавляем колонки, если их нет
        for col in ['waist_cm', 'hips_cm', 'chest_cm']:
            try:
                self.cursor.execute(f"ALTER TABLE users ADD COLUMN {col} REAL")
                self.conn.commit()
            except sqlite3.OperationalError:
                pass  # колонка уже существует

        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS workouts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                date TEXT, exercise TEXT, sets INTEGER, reps INTEGER, weight_kg REAL, notes TEXT
            )
        """)
        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS meals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                date TEXT, meal_type TEXT, food TEXT, calories REAL, protein REAL, carbs REAL, fat REAL
            )
        """)
        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS weight_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                date TEXT, weight_kg REAL, notes TEXT
            )
        """)
        self.conn.commit()

    # --- USERS ---
    def add_user(self, user_id, name, gender, age, height_cm, weight_kg,
                 waist_cm=None, hips_cm=None, chest_cm=None):
        date = datetime.now().strftime("%Y-%m-%d %H:%M")
        self.cursor.execute("""
            INSERT OR REPLACE INTO users
            (user_id, name, gender, age, height_cm, weight_kg, waist_cm, hips_cm, chest_cm, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (user_id, name, gender, age, height_cm, weight_kg,
              waist_cm, hips_cm, chest_cm, date))
        self.conn.commit()

    def get_user(self, user_id):
        self.cursor.execute("""
            SELECT user_id, name, gender, age, height_cm, weight_kg, waist_cm, hips_cm, chest_cm
            FROM users WHERE user_id = ?
        """, (user_id,))
        row = self.cursor.fetchone()
        if row:
            return {
                "user_id": row[0], "name": row[1], "gender": row[2],
                "age": row[3], "height_cm": row[4], "weight_kg": row[5],
                "waist_cm": row[6], "hips_cm": row[7], "chest_cm": row[8]
            }
        return None

    # --- WORKOUTS ---
    def save_workout(self, user_id, exercise, sets, reps, weight_kg, notes=""):
        date = datetime.now().strftime("%Y-%m-%d %H:%M")
        self.cursor.execute("""
            INSERT INTO workouts (user_id, date, exercise, sets, reps, weight_kg, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (user_id, date, exercise, sets, reps, weight_kg, notes))
        self.conn.commit()
        return f"✅ Тренировка сохранена: {exercise}, {sets}x{reps} с весом {weight_kg}кг"

    def get_workouts_today(self, user_id):
        today = datetime.now().strftime("%Y-%m-%d")
        self.cursor.execute("""
            SELECT exercise, sets, reps, weight_kg, notes
            FROM workouts WHERE user_id = ? AND date LIKE ? ORDER BY date DESC
        """, (user_id, f"{today}%"))
        return self.cursor.fetchall()

    # --- MEALS ---
    def save_meal(self, user_id, meal_type, food, calories, protein=0, carbs=0, fat=0):
        date = datetime.now().strftime("%Y-%m-%d %H:%M")
        self.cursor.execute("""
            INSERT INTO meals (user_id, date, meal_type, food, calories, protein, carbs, fat)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (user_id, date, meal_type, food, calories, protein, carbs, fat))
        self.conn.commit()
        return f"✅ Прием пищи сохранен: {food} ({calories} ккал)"

    def get_meals_today(self, user_id):
        today = datetime.now().strftime("%Y-%m-%d")
        self.cursor.execute("""
            SELECT meal_type, food, calories, protein, carbs, fat
            FROM meals WHERE user_id = ? AND date LIKE ? ORDER BY date DESC
        """, (user_id, f"{today}%"))
        return self.cursor.fetchall()

    def get_daily_calories(self, user_id):
        today = datetime.now().strftime("%Y-%m-%d")
        self.cursor.execute(
            "SELECT SUM(calories) FROM meals WHERE user_id = ? AND date LIKE ?",
            (user_id, f"{today}%")
        )
        result = self.cursor.fetchone()[0]
        return result if result else 0

    def get_daily_macros(self, user_id):
        today = datetime.now().strftime("%Y-%m-%d")
        self.cursor.execute("""
            SELECT SUM(protein), SUM(carbs), SUM(fat)
            FROM meals WHERE user_id = ? AND date LIKE ?
        """, (user_id, f"{today}%"))
        row = self.cursor.fetchone()
        return {
            "protein": round(row[0] or 0, 1),
            "carbs": round(row[1] or 0, 1),
            "fat": round(row[2] or 0, 1)
        }

    # --- WEIGHT ---
    def save_weight(self, user_id, weight_kg, notes=""):
        date = datetime.now().strftime("%Y-%m-%d %H:%M")
        self.cursor.execute("""
            INSERT INTO weight_log (user_id, date, weight_kg, notes)
            VALUES (?, ?, ?)
        """, (user_id, date, weight_kg, notes))
        self.conn.commit()
        return f"✅ Вес сохранен: {weight_kg} кг"

    def get_latest_weight(self, user_id):
        self.cursor.execute("""
            SELECT date, weight_kg, notes
            FROM weight_log WHERE user_id = ? ORDER BY date DESC LIMIT 1
        """, (user_id,))
        return self.cursor.fetchone()

    def get_weight_change(self, user_id, days=7):
        self.cursor.execute("""
            SELECT weight_kg FROM weight_log
            WHERE user_id = ? AND date >= date('now', '-{} days')
            ORDER BY date ASC LIMIT 1
        """.format(days), (user_id,))
        oldest = self.cursor.fetchone()
        self.cursor.execute("""
            SELECT weight_kg FROM weight_log
            WHERE user_id = ? ORDER BY date DESC LIMIT 1
        """, (user_id,))
        latest = self.cursor.fetchone()
        if oldest and latest:
            change = latest[0] - oldest[0]
            return {
                "oldest_weight": oldest[0],
                "latest_weight": latest[0],
                "change_kg": round(change, 2),
                "period_days": days
            }
        return None

    def get_daily_report(self, user_id):
        return {
            "date": datetime.now().strftime("%Y-%m-%d"),
            "total_calories": self.get_daily_calories(user_id),
            "macros": self.get_daily_macros(user_id),
            "meals": [{"type": m[0], "food": m[1], "calories": m[2]}
                      for m in self.get_meals_today(user_id)],
            "workouts": [{"exercise": w[0], "sets": w[1], "reps": w[2], "weight": w[3]}
                         for w in self.get_workouts_today(user_id)]
        }

    def close(self):
        self.conn.close()


db = Database()
