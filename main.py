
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
        "Теперь напиши правильный ответ: Верю или Не верю?"
    )
    return ANSWER


async def get_answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    answer = update.message.text.strip().lower()

    if answer not in ("верю", "не верю"):
        await update.message.reply_text(
            "Напиши только «Верю» или «Не верю»."
        )
        return ANSWER

    context.user_data["answer"] = answer.capitalize()
    await update.message.reply_text(
        "Добавь интересное объяснение ответа:"
    )
    return EXPLANATION


async def get_explanation(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["explanation"] = update.message.text.strip()

    text = (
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
        text,
        reply_markup=InlineKeyboardMarkup(keyboard),
    )

    return CONFIRM


async def confirm(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data == "publish":
        if not CHANNEL:
            await query.edit_message_text(
                "Не указан CHANNEL_ID. Проверь секрет GitHub."
            )
            return ConversationHandler.END

        question_text = (
            "🐥 Лерри спрашивает!\n\n"
            + context.user_data["question"]
            + "\n\nВыбирай свой ответ:"
        )

        keyboard = [
            [
                InlineKeyboardButton("Верю ❤️", callback_data="vote:Верю"),
                InlineKeyboardButton("Не верю 🤔", callback_data="vote:Не верю"),
            ]
        ]

        sent_message = await context.bot.send_message(
            chat_id=CHANNEL,
            text=question_text,
            reply_markup=InlineKeyboardMarkup(keyboard),
        )

        posts = context.bot_data.setdefault("posts", {})
        posts[(sent_message.chat.id, sent_message.message_id)] = {
            "answer": context.user_data["answer"],
            "explanation": context.user_data["explanation"],
        }

        await query.edit_message_text("🐥 Опубликовано в канале!")

    else:
        await query.edit_message_text("Создание вопроса отменено.")

    context.user_data.clear()
    return ConversationHandler.END


async def handle_vote(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    message = query.message

    if message is None:
        await query.answer("Не удалось найти публикацию.")
        return

    posts = context.bot_data.setdefault("posts", {})
    post_key = (message.chat.id, message.message_id)
    post = posts.get(post_key)

    if post is None:
        await query.answer(
            "Информация об этом вопросе недоступна.",
            show_alert=True,
        )
        return

    voted = context.bot_data.setdefault("voted", set())
    vote_key = (message.chat.id, message.message_id, query.from_user.id)

    if vote_key in voted:
        await query.answer(
            "Ты уже ответил на этот вопрос! 🐥",
            show_alert=True,
        )
        return

    voted.add(vote_key)

    text = (
        "🐥 Правильный ответ: "
        + post["answer"]
        + "\n\n"
        + post["explanation"]
    )

    if len(text) > 200:
        text = text[:197] + "..."

    await query.answer(text=text, show_alert=True)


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
                CallbackQueryHandler(confirm, pattern="^(publish|cancel)$")
            ],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(conversation)
    app.add_handler(
        CallbackQueryHandler(handle_vote, pattern=r"^vote:(Верю|Не верю)$")
    )

    app.run_polling()


if __name__ == "__main__":
    main()
