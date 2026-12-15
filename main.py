
import os
import logging
import json
import subprocess

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ConversationHandler,
    ContextTypes,
    filters,
)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)

TOKEN = os.getenv("BOT_TOKEN")
CHANNEL_ID = os.getenv("CHANNEL_ID")

QUESTION, ANSWER, EXPLANATION, CONFIRM = range(4)


# Постоянное хранение голосований
POLLS_FILE = "polls.json"


def load_polls():
    try:
        with open(POLLS_FILE, "r", encoding="utf-8") as file:
            return json.load(file)
    except FileNotFoundError:
        return {}
    except (json.JSONDecodeError, OSError):
        logging.exception("Ошибка загрузки polls.json")
        return {}


def save_polls():
    try:
        with open(POLLS_FILE, "w", encoding="utf-8") as file:
            json.dump(polls, file, ensure_ascii=False, indent=2)

        subprocess.run(["git", "add", POLLS_FILE], check=True)

        diff = subprocess.run(["git", "diff", "--cached", "--quiet"])

        if diff.returncode == 0:
            return

        if diff.returncode != 1:
            raise RuntimeError("Ошибка проверки изменений Git")

        subprocess.run(
            ["git", "commit", "-m", "Save poll data"],
            check=True,
        )
        subprocess.run(["git", "push"], check=True)

        logging.info("Данные голосований сохранены в GitHub")

    except Exception:
        logging.exception("Не удалось сохранить данные голосований")


polls = load_polls()



async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🐥 Привет! Я Лерри!\n\n"
        "Добро пожаловать в игру «Верю — Не верю?»\n\n"
        "/new — создать новый вопрос\n"
        "/stats — посмотреть статистику"
    )


async def new_question(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()

    await update.message.reply_text(
        "🐥 Давай подготовим новый вопрос!\n\n"
        "Напиши вопрос для игры «Верю — Не верю?»"
    )
    return QUESTION


async def get_question(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["question"] = update.message.text.strip()

    await update.message.reply_text(
        "Какой правильный ответ?\n\n"
        "Напиши: Верю или Не верю."
    )
    return ANSWER


async def get_answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    answer = update.message.text.strip().casefold().replace("ё", "е")

    if answer not in ("верю", "не верю"):
        await update.message.reply_text(
            "Пожалуйста, напиши только «Верю» или «Не верю»."
        )
        return ANSWER

    context.user_data["answer"] = (
        "Верю" if answer == "верю" else "Не верю"
    )

    await update.message.reply_text(
        "Теперь напиши объяснение правильного ответа."
    )
    return EXPLANATION


async def get_explanation(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    context.user_data["explanation"] = update.message.text.strip()

    preview = (
        "🐥 ПРЕДПРОСМОТР\n\n"
        f"{context.user_data['question']}\n\n"
        f"Правильный ответ: {context.user_data['answer']}\n\n"
        f"{context.user_data['explanation']}"
    )

    keyboard = [[
        InlineKeyboardButton(
            "Опубликовать",
            callback_data="confirm:publish",
        ),
        InlineKeyboardButton(
            "Отмена",
            callback_data="confirm:cancel",
        ),
    ]]

    await update.message.reply_text(
        preview,
        reply_markup=InlineKeyboardMarkup(keyboard),
    )

    return CONFIRM



async def confirm_publish(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    query = update.callback_query
    await query.answer()

    if query.data == "confirm:cancel":
        await query.edit_message_text("Публикация отменена.")
        context.user_data.clear()
        return ConversationHandler.END

    question_text = (
        "🐥 Лерри спрашивает!\n\n"
        + context.user_data["question"]
    )

    keyboard = [[
        InlineKeyboardButton(
            "❤️ Верю",
            callback_data="vote:believe",
        ),
        InlineKeyboardButton(
            "🤔 Не верю",
            callback_data="vote:not_believe",
        ),
    ]]

    message = await context.bot.send_message(
        chat_id=CHANNEL_ID,
        text=question_text,
        reply_markup=InlineKeyboardMarkup(keyboard),
    )

    poll_id = f"{message.chat.id}:{message.message_id}"

    polls[poll_id] = {
        "question": context.user_data["question"],
        "answer": context.user_data["answer"],
        "explanation": context.user_data["explanation"],
        "votes": {},
    }

    save_polls()

    await query.edit_message_text(
        "✅ Вопрос опубликован в канале!\n\n"
        "Лерри ждёт голосов участников. 🐥"
    )

    context.user_data.clear()
    return ConversationHandler.END

async def vote(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    query = update.callback_query
    message = query.message

    if message is None:
        await query.answer("Не удалось определить опрос.")
        return

    poll_id = f"{message.chat.id}:{message.message_id}"
    poll = polls.get(poll_id)

    if poll is None:
        await query.answer(
            "Данные этого голосования недоступны.",
            show_alert=True,
        )
        return

    choice = (
        "Верю"
        if query.data == "vote:believe"
        else "Не верю"
    )

    user_id = query.from_user.id
    poll["votes"][user_id] = choice
    save_polls()
    correct = choice == poll["answer"]

    result = "✅ Ты прав!" if correct else "❌ Не совсем!"

    feedback = (
        f"{result}\n\n"
        f"Правильный ответ: {poll['answer']}.\n\n"
        f"{poll['explanation']}"
    )

    await query.answer(
        text=feedback[:195],
        show_alert=True,
    )


async def stats(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not polls:
        await update.message.reply_text(
            "Пока нет опубликованных вопросов."
        )
        return

    lines = ["📊 Статистика Лерри:\n"]

    for number, poll in enumerate(list(polls.values())[-10:], 1):
        votes = list(poll["votes"].values())

        believe = votes.count("Верю")
        not_believe = votes.count("Не верю")

        lines.append(
            f"{number}. {poll['question'][:100]}\n"
            f"❤️ Верю: {believe}\n"
            f"🤔 Не верю: {not_believe}\n"
            f"Всего голосов: {len(votes)}\n"
        )

    await update.message.reply_text("\n".join(lines))


async def cancel(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    context.user_data.clear()

    await update.message.reply_text(
        "Создание вопроса отменено. 🐥"
    )
    return ConversationHandler.END


def main():
    if not TOKEN:
        raise RuntimeError("Не найден BOT_TOKEN")

    if not CHANNEL_ID:
        raise RuntimeError("Не найден CHANNEL_ID")

    app = Application.builder().token(TOKEN).build()

    conversation = ConversationHandler(
        entry_points=[
            CommandHandler("new", new_question),
        ],
        states={
            QUESTION: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    get_question,
                )
            ],
            ANSWER: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    get_answer,
                )
            ],
            EXPLANATION: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    get_explanation,
                )
            ],
            CONFIRM: [
                CallbackQueryHandler(
                    confirm_publish,
                    pattern=r"^confirm:(publish|cancel)$",
                )
            ],
        },
        fallbacks=[
            CommandHandler("cancel", cancel),
        ],
        per_message=False,
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("stats", stats))
    app.add_handler(conversation)

    app.add_handler(
        CallbackQueryHandler(
            vote,
            pattern=r"^vote:(believe|not_believe)$",
        )
    )

    logging.info("Лерри запущен!")

    app.run_polling()


if __name__ == "__main__":
    main()

