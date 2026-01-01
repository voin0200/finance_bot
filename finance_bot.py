import csv
import os
import zipfile
import asyncio
from datetime import datetime, timedelta
from collections import defaultdict

import matplotlib.pyplot as plt

from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, FSInputFile

from apscheduler.schedulers.asyncio import AsyncIOScheduler

# ================= НАСТРОЙКИ =================

TOKEN = "8119248368:AAHISqWKQB5kyqScFCZWQzCALS8wcA0ZyYw"
CHAT_ID = 6220687489  # ТВОЙ chat_id (число)

DATA_FILE = "expenses.csv"

bot = Bot(token=TOKEN)
dp = Dispatcher()

# ================= КЛАВИАТУРА =================

keyboard = ReplyKeyboardMarkup(
    keyboard=[
        [
            KeyboardButton(text="➕ Добавить расход"),
            KeyboardButton(text="📊 Статистика")
        ],
        [
            KeyboardButton(text="📈 График"),
            KeyboardButton(text="🧠 Анализ")
        ],
        [
            KeyboardButton(text="⚡ Импульсивные"),
            KeyboardButton(text="📦 Бэкап данных")
        ]
    ],
    resize_keyboard=True
)

# ================= УТИЛИТЫ =================

def save_expense(amount, category, mood, comment):
    date = datetime.now().strftime("%Y-%m-%d")
    with open(DATA_FILE, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([date, amount, category, mood, comment])

def load_expenses():
    if not os.path.exists(DATA_FILE):
        return []
    with open(DATA_FILE, encoding="utf-8") as f:
        return list(csv.reader(f))

def make_graph():
    data = load_expenses()
    if not data:
        return None

    moods = [int(row[3]) for row in data]
    amounts = [float(row[1]) for row in data]

    plt.figure()
    plt.scatter(moods, amounts)
    plt.xlabel("Настроение (1–10)")
    plt.ylabel("Сумма")
    plt.title("Настроение и траты")

    path = "graph.png"
    plt.savefig(path)
    plt.close()
    return path

def make_backup():
    name = f"backup_{datetime.now().strftime('%Y%m%d_%H%M')}.zip"
    with zipfile.ZipFile(name, "w") as z:
        if os.path.exists(DATA_FILE):
            z.write(DATA_FILE)
    return name

# ================= ХЕНДЛЕРЫ =================

@dp.message(Command("start"))
async def start(msg: types.Message):
    await msg.answer(
        "💸 Финансово-психологический бот\nВыбирай действие кнопками 👇",
        reply_markup=keyboard
    )

@dp.message(F.text == "➕ Добавить расход")
async def add_expense_info(msg: types.Message):
    await msg.answer(
        "Введи данные так:\n"
        "сумма;категория;настроение(1–10);комментарий\n\n"
        "Пример:\n50;еда;3;стресс"
    )

@dp.message(F.text.contains(";"))
async def add_expense(msg: types.Message):
    try:
        amount, category, mood, comment = msg.text.split(";")
        save_expense(float(amount), category, int(mood), comment)
        await msg.answer("✅ Расход сохранён")
    except:
        await msg.answer("❌ Ошибка формата")

@dp.message(F.text == "📊 Статистика")
async def stats(msg: types.Message):
    data = load_expenses()
    if not data:
        await msg.answer("Нет данных")
        return

    totals = defaultdict(float)
    for row in data:
        category = row[2]
        amount = float(row[1])
        totals[category] += amount

    text = "📊 Статистика:\n"
    for cat, total in totals.items():
        text += f"{cat}: {round(total,2)}\n"

    await msg.answer(text)

@dp.message(F.text == "🧠 Анализ")
async def analysis(msg: types.Message):
    data = load_expenses()
    if not data:
        await msg.answer("Нет данных")
        return

    moods = defaultdict(list)
    for row in data:
        mood = int(row[3])
        amount = float(row[1])
        moods[mood].append(amount)

    text = "🧠 Психо-анализ:\n"
    for mood_level in sorted(moods):
        avg = sum(moods[mood_level]) / len(moods[mood_level])
        text += f"Настроение {mood_level}: ср. {round(avg,2)}\n"

    await msg.answer(text)

@dp.message(F.text == "⚡ Импульсивные")
async def impulsive(msg: types.Message):
    data = load_expenses()
    if not data:
        await msg.answer("Нет данных")
        return

    found = False
    text = "⚡ Импульсивные траты:\n"

    by_mood = defaultdict(list)
    for row in data:
        mood = int(row[3])
        amount = float(row[1])
        by_mood[mood].append(amount)

    for mood_level, amounts in by_mood.items():
        avg = sum(amounts) / len(amounts)
        spikes = [a for a in amounts if a > avg * 1.5 and mood_level <= 4]
        if spikes:
            found = True
            text += f"Настроение {mood_level}: {len(spikes)} всплесков\n"

    await msg.answer(text if found else "Не найдено")

@dp.message(F.text == "📈 График")
async def graph(msg: types.Message):
    path = make_graph()
    if not path:
        await msg.answer("Нет данных")
        return
    await msg.answer_photo(FSInputFile(path))

@dp.message(F.text == "📦 Бэкап данных")
async def backup(msg: types.Message):
    name = make_backup()
    await msg.answer_document(FSInputFile(name))

# ================= НЕДЕЛЬНЫЙ ОТЧЁТ =================

async def weekly_report():
    data = load_expenses()
    if not data:
        return

    week_ago = datetime.now() - timedelta(days=7)
    total = 0
    moods = []

    for row in data:
        date_str = row[0]
        date_obj = datetime.strptime(date_str, "%Y-%m-%d")
        if date_obj >= week_ago:
            total += float(row[1])
            moods.append(int(row[3]))

    if moods:
        avg_mood = round(sum(moods) / len(moods), 1)
        await bot.send_message(
            CHAT_ID,
            f"📅 Недельный отчёт\n💸 {round(total,2)}\n🧠 Ср. настроение: {avg_mood}"
        )

# ================= ЗАПУСК =================

async def main():
    scheduler = AsyncIOScheduler()
    scheduler.add_job(weekly_report, "cron", day_of_week="sun", hour=21)
    scheduler.start()

    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
