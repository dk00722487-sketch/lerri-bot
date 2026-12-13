
import os
import logging

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ConversationHandler,
    ContextTypes,
    filters,
)

logging.basicConfig(level=logging.INFO)

TOKEN = os.getenv("BOT_TOKEN")
CHANNEL = os.getenv("CHANNEL_ID")

QUESTION, ANSWER, EXPLANATION, CONFIRM = range(4)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Привет! Я Лерри! 🐥\n"
        "Помогу готовить вопросы для канала «Верю — Не верю?».\n\n"
        "Нажми /new, чтобы создать вопрос."
    )


async def new_question(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text("Напиши новый вопрос:")
    return QUESTION


async def get_question(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["question"] = update.message.text.strip()
    await update.message.reply_text(
        "Напиши правильный ответ: Верю или Не верю?"
    )
    return ANSWER


async def get_answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    answer = update.message.text.strip().lower()

    if answer not in ("верю", "не верю"):
        await update.message.reply_text(
            "Напиши «Верю» или «Не верю»."
        )
        return ANSWER

    context.user_data["answer"] = answer.capitalize()
    await update.message.reply_text(
        "Добавь интересное объяснение ответа:"
    )
    return EXPLANATION


async def get_explanation(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["explanation"] = update.message.text.strip()

    preview = (
        "🐥 ПРОВЕРЬ БУДУЩУЮ ПУБЛИКАЦИЮ:\n\n"
        + context.user_data["question"]
        + "\n\nПравильный ответ: "
        + context.user_data["answer"]
        + "\n\n"
        + context.user_data["explanation"]
    )

    keyboard = [
        [InlineKeyboardButton("Опубликовать", callback_data="publish")],
        [InlineKeyboardButton("Отмена", callback_data="cancel")],
    ]

    await update.message.reply_text(
        preview,
        reply_markup=InlineKeyboardMarkup(keyboard),
    )

    return CONFIRM


async def confirm(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data == "cancel":
        context.user_data.clear()
        await query.edit_message_text("Создание вопроса отменено.")
        return ConversationHandler.END

    if not CHANNEL:
        await query.edit_message_text("Не указан CHANNEL_ID.")
        return ConversationHandler.END

    question = context.user_data["question"]
    answer = context.user_data["answer"]
    explanation = context.user_data["explanation"]

    text = (
        "🐥 Лерри спрашивает!\n\n"
        + question
        + "\n\nВыбирай свой ответ:"
    )

    keyboard = [
        [
            InlineKeyboardButton("Верю ❤️", callback_data="vote:yes"),
            InlineKeyboardButton("Не верю 🤔", callback_data="vote:no"),
        ]
    ]

    sent = await context.bot.send_message(
        chat_id=CHANNEL,
        text=text,
        reply_markup=InlineKeyboardMarkup(keyboard),
    )

    context.bot_data.setdefault("posts", {})[
        (sent.chat.id, sent.message_id)
    ] = {
        "answer": answer,
        "explanation": explanation,
    }

    context.bot_data.setdefault("voted", set())

    await query.edit_message_text("🐥 Вопрос опубликован!")
    context.user_data.clear()

    return ConversationHandler.END


async def handle_vote(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    message = query.message

    if message is None:
        await query.answer("Не удалось найти вопрос.", show_alert=True)
        return

    key = (message.chat.id, message.message_id)
    posts = context.bot_data.setdefault("posts", {})
    post = posts.get(key)

    if post is None:
        await query.answer(
            "Данные вопроса недоступны. Возможно, бот перезапускался.",
            show_alert=True,
        )
        return

    vote_key = (message.chat.id, message.message_id, query.from_user.id)
    voted = context.bot_data.setdefault("voted", set())

    if vote_key in voted:
        await query.answer(
            "Ты уже голосовал за этот вопрос! 🐥",
            show_alert=True,
        )
        return

    voted.add(vote_key)

    result = (
        "🐥 Правильный ответ: "
        + post["answer"]
        + "\n\n"
        + post["explanation"]
    )

    if len(result) > 195:
        result = result[:192] + "..."

    await query.answer(result, show_alert=True)


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text("Создание отменено.")
    return ConversationHandler.END


def main():
    if not TOKEN:
        raise RuntimeError("Не найден BOT_TOKEN")

    if not CHANNEL:
        raise RuntimeError("Не найден CHANNEL_ID")

    app = Application.builder().token(TOKEN).build()

    conversation = ConversationHandler(
        entry_points=[CommandHandler("new", new_question)],
        states={
            QUESTION: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, get_question)
            ],
            ANSWER: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, get_answer)
            ],
            EXPLANATION: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, get_explanation)
            ],
            CONFIRM: [
                CallbackQueryHandler(
                    confirm,
                    pattern="^(publish|cancel)$"
                )
            ],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(conversation)
    app.add_handler(
        CallbackQueryHandler(
            handle_vote,
            pattern="^vote:(yes|no)$"
        )
    )

    app.run_polling()


if __name__ == "__main__":
    main()
