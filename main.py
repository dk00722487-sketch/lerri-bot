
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
    await update.message.reply_text("🐥 Напиши новый вопрос:")
    return QUESTION


async def get_question(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["question"] = update.message.text
    await update.message.reply_text("Теперь напиши правильный ответ: Верю или Не верю?")
    return ANSWER


async def get_answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["answer"] = update.message.text
    await update.message.reply_text("Добавь интересное объяснение ответа:")
    return EXPLANATION


async def get_explanation(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["explanation"] = update.message.text

    text = (
        "🐥 ПРОВЕРЬ БУДУЩУЮ ПУБЛИКАЦИЮ:\n\n"
        + context.user_data["question"]
        + "\n\nПравильный ответ: "
        + context.user_data["answer"]
        + "\n\n"
        + context.user_data["explanation"]
    )

    keyboard = [
        [
            InlineKeyboardButton("📢 Опубликовать", callback_data="publish"),
            InlineKeyboardButton("❌ Отмена", callback_data="cancel"),
        ]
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
                "Не указан CHANNEL_ID. Нужно настроить секрет GitHub."
            )
            return ConversationHandler.END

        text = (
            "🐥 Верю — Не верю?\n\n"
            + context.user_data["question"]
            + "\n\n"
            + "Правильный ответ: "
            + context.user_data["answer"]
            + "\n\n"
            + context.user_data["explanation"]
        )

        await context.bot.send_message(chat_id=CHANNEL, text=text)
        await query.edit_message_text("✅ Опубликовано в канале!")
    else:
        await query.edit_message_text("Создание вопроса отменено.")

    context.user_data.clear()
    return ConversationHandler.END


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text("Создание отменено.")
    return ConversationHandler.END


def main():
    if not TOKEN:
        raise RuntimeError("Не найден BOT_TOKEN")

    app = Application.builder().token(TOKEN).build()

    conversation = ConversationHandler(
        entry_points=[CommandHandler("new", new_question)],
        states={
            QUESTION: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_question)],
            ANSWER: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_answer)],
            EXPLANATION: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_explanation)],
            CONFIRM: [CallbackQueryHandler(confirm)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(conversation)
    app.run_polling()


if __name__ == "__main__":
    main()
