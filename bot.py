
import os
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

logging.basicConfig(level=logging.INFO)

BOT_TOKEN = os.getenv("BOT_TOKEN")
CHANNEL_ID = os.getenv("CHANNEL_ID")
ADMIN_ID = os.getenv("ADMIN_ID")

drafts = {}

def menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🐥 Создать вопрос", callback_data="new")]
    ])

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if str(update.effective_user.id) != ADMIN_ID:
        await update.message.reply_text("Доступ только для администратора.")
        return

    context.user_data["step"] = "question"
    await update.message.reply_text(
        "Привет! Я Лерри 🐥\n\nПришли текст вопроса для канала.",
        reply_markup=menu()
    )

async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if str(query.from_user.id) != ADMIN_ID:
        return

    if query.data == "new":
        context.user_data["step"] = "question"
        await query.message.reply_text("Напиши вопрос для игры.")

    elif query.data == "publish":
        draft = drafts.get(query.from_user.id)
        if not draft:
            await query.message.reply_text("Черновик не найден.")
            return

        await context.bot.send_message(
            chat_id=CHANNEL_ID,
            text=draft["post"]
        )
        drafts.pop(query.from_user.id, None)
        await query.message.reply_text("🐥 Опубликовано!")

    elif query.data == "cancel":
        drafts.pop(query.from_user.id, None)
        context.user_data.clear()
        await query.message.reply_text("Публикация отменена.", reply_markup=menu())

async def messages(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if str(update.effective_user.id) != ADMIN_ID:
        return

    text = update.message.text
    step = context.user_data.get("step")

    if step == "question":
        context.user_data["question"] = text
        context.user_data["step"] = "answer"
        await update.message.reply_text("Теперь напиши правильный ответ и объяснение.")

    elif step == "answer":
        question = context.user_data["question"]
        post = (
            f"🐥 Лерри спрашивает!\n\n"
            f"❓ {question}\n\n"
            f"Веришь или не веришь? Пиши свой ответ в комментариях!\n\n"
            f"Правильный ответ: {text}"
        )

        drafts[update.effective_user.id] = {"post": post}
        context.user_data.clear()

        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("✅ Опубликовать", callback_data="publish")],
            [InlineKeyboardButton("❌ Отмена", callback_data="cancel")]
        ])

        await update.message.reply_text(
            "Предварительный просмотр:\n\n" + post,
            reply_markup=keyboard
        )

def main():
    if not BOT_TOKEN or not CHANNEL_ID or not ADMIN_ID:
        raise RuntimeError("Не настроены секреты BOT_TOKEN, CHANNEL_ID, ADMIN_ID")

    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(buttons))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, messages))
    app.run_polling()

if __name__ == "__main__":
    main()
