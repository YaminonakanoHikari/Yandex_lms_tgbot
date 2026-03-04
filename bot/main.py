import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import asyncio
import logging
import json
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    InlineKeyboardMarkup, InlineKeyboardButton,
    ReplyKeyboardMarkup, KeyboardButton
)
from db.database import Database
from checker.code_checker import CodeChecker

logging.basicConfig(level=logging.INFO)

BOT_TOKEN = "8555708974:AAFsduiAijFyghIDwsKdO8UotmAY3XA_yYo"

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())
db = Database("db/tasks.db")
checker = CodeChecker()

TOPIC_EMOJI = {
    "Математика":  "📐",
    "Строки":      "🔤",
    "Циклы":       "🔁",
    "Списки":      "📋",
    "Словари":     "📖",
    "Рекурсия":    "🌀",
    "Разное":      "💡",
}

DIFFICULTY_EMOJI = {
    "easy":   "🟢",
    "medium": "🟡",
    "hard":   "🔴",
}

VERDICT_TEXT = {
    "OK":            "✅ Принято",
    "WRONG_ANSWER":  "❌ Неверный ответ",
    "RUNTIME_ERROR": "💥 Ошибка при выполнении",
    "ABNORMAL_EXIT": "⚠️ Аварийное завершение",
    "TLE":           "⏱ Превышен лимит времени",
}


class SolveStates(StatesGroup):
    waiting_for_code = State()


def main_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📚 Задачи по темам")],
            [KeyboardButton(text="📊 Мой прогресс"),
             KeyboardButton(text="🏆 Рейтинг")],
        ],
        resize_keyboard=True,
    )


def topics_keyboard():
    topics = db.get_topics()
    buttons = []
    for topic in topics:
        emoji = TOPIC_EMOJI.get(topic, "💡")
        count = len(db.get_tasks_by_topic(topic))
        buttons.append([InlineKeyboardButton(
            text=f"{emoji} {topic} ({count} задач)",
            callback_data=f"topic_{topic}"
        )])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def tasks_keyboard(tasks, solved_ids):
    buttons = []
    for task in tasks:
        diff = DIFFICULTY_EMOJI.get(task["difficulty"], "⚪")
        status = "✅" if task["id"] in solved_ids else "⭕"
        buttons.append([InlineKeyboardButton(
            text=f"{status} {diff} #{task['id']} {task['title']} — {task['points']}pts",
            callback_data=f"task_{task['id']}"
        )])
    buttons.append([InlineKeyboardButton(text="« Назад к темам", callback_data="back_topics")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def format_verdict_message(result: dict, task: dict) -> str:
    passed = result["passed"]
    total = result["total"]
    time_ms = result.get("time_ms", 0)
    details = result["details"]

    # Определяем общий вердикт
    if passed == total:
        overall_verdict = "OK"
    else:
        # Берём вердикт первого провального теста
        first_fail = next((d for d in details if not d["passed"]), None)
        overall_verdict = first_fail.get("verdict", "WRONG_ANSWER") if first_fail else "WRONG_ANSWER"
        if "лимит времени" in (first_fail.get("error") or ""):
            overall_verdict = "TLE"

    verdict_line = VERDICT_TEXT.get(overall_verdict, "❌ Ошибка")

    lines = []
    lines.append(f"{'═' * 30}")
    lines.append(f"  {verdict_line}")
    lines.append(f"{'═' * 30}")
    lines.append(f"")
    lines.append(f"📊 Тесты:   {passed}/{total} пройдено")
    lines.append(f"⏱ Время:    {time_ms} ms")
    lines.append(f"")

    if passed == total:
        score = task["points"]
        lines.append(f"🏆 +{score} очков начислено!")
        lines.append(f"")
        lines.append("🎉 Отличная работа!")
        return "\n".join(lines)

    # Показываем детали первого провального теста
    first_fail = next((d for d in details if not d["passed"]), None)
    if first_fail:
        test_num = details.index(first_fail) + 1
        lines.append(f"━━━ Тест #{test_num} ━━━")
        lines.append(f"")

        verdict_str = VERDICT_TEXT.get(first_fail.get("verdict", ""), "Ошибка")
        lines.append(f"Вердикт: {verdict_str}")
        lines.append(f"")

        # Ввод
        stdin = first_fail.get("stdin", "")
        if stdin:
            lines.append(f"📥 Ввод:")
            lines.append(f"`{stdin[:100]}`")
            lines.append(f"")

        # Ожидаемый результат
        lines.append(f"✅ Ожидаемый результат:")
        lines.append(f"`{first_fail['expected'][:100]}`")
        lines.append(f"")

        # Что получилось
        if first_fail.get("got"):
            lines.append(f"📤 stdout:")
            lines.append(f"`{first_fail['got'][:100]}`")
            lines.append(f"")

        # Лог ошибки
        stderr = first_fail.get("stderr", "")
        error = first_fail.get("error", "")
        if stderr or error:
            lines.append(f"📋 Лог ошибки:")
            if stderr:
                # Показываем последние строки traceback
                err_lines = stderr.strip().split("\n")
                short = "\n".join(err_lines[-5:])  # последние 5 строк
                lines.append(f"`{short[:300]}`")
            elif error:
                lines.append(f"`{error[:200]}`")
            lines.append(f"")

    lines.append(f"💡 Исправь ошибки и попробуй снова!")
    return "\n".join(lines)


@dp.message(CommandStart())
async def cmd_start(message: types.Message):
    db.add_user(
        message.from_user.id,
        message.from_user.username or message.from_user.first_name
    )
    name = message.from_user.first_name or "пользователь"
    await message.answer(
        f"👋 Привет, {name}!\n\n"
        f"Я — тренажёр по программированию на Python.\n"
        f"Решай задачи, получай баллы, расти в рейтинге!\n\n"
        f"Выбери раздел 👇",
        reply_markup=main_keyboard()
    )


@dp.message(F.text == "📚 Задачи по темам")
async def cmd_topics(message: types.Message):
    topics = db.get_topics()
    if not topics:
        await message.answer("Задач пока нет.")
        return
    await message.answer(
        "📚 Выбери тему:",
        reply_markup=topics_keyboard()
    )


@dp.callback_query(F.data == "back_topics")
async def back_to_topics(callback: types.CallbackQuery):
    await callback.message.edit_text(
        "📚 Выбери тему:",
        reply_markup=topics_keyboard()
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("topic_"))
async def show_topic(callback: types.CallbackQuery):
    topic = callback.data[6:]
    tasks = db.get_tasks_by_topic(topic)
    if not tasks:
        await callback.answer("Задач нет")
        return
    solved_ids = {s["task_id"] for s in db.get_user_solved(callback.from_user.id)}
    emoji = TOPIC_EMOJI.get(topic, "💡")
    solved_count = sum(1 for t in tasks if t["id"] in solved_ids)
    await callback.message.edit_text(
        f"{emoji} *{topic}*\n"
        f"Решено: {solved_count}/{len(tasks)}\n\n"
        f"Выбери задачу:",
        parse_mode="Markdown",
        reply_markup=tasks_keyboard(tasks, solved_ids)
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("task_"))
async def show_task(callback: types.CallbackQuery, state: FSMContext):
    task_id = int(callback.data.split("_")[1])
    task = db.get_task(task_id)
    if not task:
        await callback.answer("Задача не найдена")
        return
    await state.update_data(task_id=task_id)
    await state.set_state(SolveStates.waiting_for_code)

    diff_map = {"easy": "🟢 Лёгкая", "medium": "🟡 Средняя", "hard": "🔴 Сложная"}
    topic_emoji = TOPIC_EMOJI.get(task.get("topic", ""), "💡")

    text = (
        f"{'─' * 28}\n"
        f"{topic_emoji} *{task.get('topic', '')}*  |  {diff_map.get(task['difficulty'])}  |  {task['points']} pts\n"
        f"{'─' * 28}\n\n"
        f"*#{task['id']}: {task['title']}*\n\n"
        f"{task['description']}\n\n"
        f"*Пример ввода:*\n`{task['example_input']}`\n\n"
        f"*Пример вывода:*\n`{task['example_output']}`\n\n"
        f"⏱ Лимит: {task['time_limit']}с  |  💾 Память: {task['memory_limit']}MB\n\n"
        f"📤 Отправь решение на Python:"
    )
    await callback.message.answer(text, parse_mode="Markdown")
    await callback.answer()


@dp.message(SolveStates.waiting_for_code)
async def receive_solution(message: types.Message, state: FSMContext):
    data = await state.get_data()
    task = db.get_task(data.get("task_id"))
    if not task:
        await state.clear()
        return

    code = message.text.strip()
    if code.startswith("```"):
        lines = code.split("\n")
        code = "\n".join(lines[1:-1] if lines[-1] == "```" else lines[1:])

    # Анимация проверки
    msg = await message.answer("⏳ Отправляю на проверку...")
    await asyncio.sleep(0.4)
    await msg.edit_text("🔄 Компилирую и запускаю тесты...")

    test_cases = json.loads(task["test_cases"])
    result = await checker.check(
        code=code,
        test_cases=test_cases,
        time_limit=task["time_limit"],
        memory_limit=task["memory_limit"]
    )

    passed = result["passed"]
    total = result["total"]
    score = task["points"] if passed == total else int(task["points"] * passed / total)

    db.save_attempt(
        message.from_user.id, task["id"],
        code, passed, total, score,
        time_ms=result.get("time_ms", 0)
    )

    if passed == total:
        await state.clear()

    response = format_verdict_message(result, task)
    await msg.edit_text(response, parse_mode="Markdown")


@dp.message(F.text == "📊 Мой прогресс")
async def cmd_progress(message: types.Message):
    s = db.get_user_stats(message.from_user.id)
    total = db.get_tasks_count()
    filled = int(s["solved_count"] / total * 10) if total else 0
    bar = "█" * filled + "░" * (10 - filled)
    acc = int(s["solved_count"] / s["total_attempts"] * 100
              if s["total_attempts"] > 0 else 0)
    topics = db.get_topics()
    topic_lines = ""
    solved_ids = {s2["task_id"] for s2 in db.get_user_solved(message.from_user.id)}
    for topic in topics:
        tasks = db.get_tasks_by_topic(topic)
        done = sum(1 for t in tasks if t["id"] in solved_ids)
        emoji = TOPIC_EMOJI.get(topic, "💡")
        mini_bar = "█" * done + "░" * (len(tasks) - done)
        topic_lines += f"{emoji} {topic}: {mini_bar} {done}/{len(tasks)}\n"

    await message.answer(
        f"📊 *Мой прогресс*\n\n"
        f"[{bar}] {s['solved_count']}/{total} задач\n\n"
        f"🏆 Баллы: *{s['total_points']}*\n"
        f"✅ Решено: *{s['solved_count']}*\n"
        f"🔄 Попыток: *{s['total_attempts']}*\n"
        f"🎯 Точность: *{acc}%*\n\n"
        f"*По темам:*\n{topic_lines}",
        parse_mode="Markdown"
    )


@dp.message(F.text == "🏆 Рейтинг")
async def cmd_leaderboard(message: types.Message):
    leaders = db.get_leaderboard(10)
    medals = ["🥇", "🥈", "🥉"]
    text = "🏆 *Рейтинг*\n\n"
    for i, u in enumerate(leaders):
        m = medals[i] if i < 3 else f"{i+1}."
        text += f"{m} {u['username']} — *{u['total_points']}* pts ({u['solved_count']} задач)\n"
    await message.answer(text, parse_mode="Markdown")


async def main():
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())