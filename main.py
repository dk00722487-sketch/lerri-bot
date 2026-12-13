
import os
import logging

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


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🐥 Привет! Я Лерри!\n\n"
        "/new — создать вопрос\n"
        "/stats — посмотреть статистику голосования"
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
        "Какой правильный ответ?\n\nНапиши: Верю или Не верю."
    )
    return ANSWER


async def get_answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    answer = update.message.text.strip().lower().replace("ё", "е")

    if answer not in ("верю", "не верю"):
        await update.message.reply_text(
            "Пожалуйста, напиши только «Верю» или «Не верю»."
        )
        return ANSWER

    context.user_data["answer"] = answer
    await update.message.reply_text(
        "Теперь напиши объяснение правильного ответа."
    )
    return EXPLANATION


async def get_explanation(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    context.user_data["explanation"] = update.message.text.strip()

    preview = (
        "🐥 ПРЕДПРОСМОТР\n\n"
        f"{context.user_data['question']}\n\n"
        f"Правильный ответ: "
        f"{context.user_data['answer'].capitalize()}\n\n"
        f"{context.user_data['explanation']}"
    )

    keyboard = [[
        InlineKeyboardButton(
            "📢 Опубликовать",
            callback_data="confirm:publish"
        ),
        InlineKeyboardButton(
            "❌ Отмена",
            callback_data="confirm:cancel"
        ),
    ]]

    await update.message.reply_text(
        preview,
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    return CONFIRM


async def confirm_publish(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    query = update.callback_query
    await query.answer()

    if query.data == "confirm:cancel":
        await query.edit_message_text("Публикация отменена.")
        context.user_data.clear()
        return ConversationHandler.END

    question_text = (
        "🐥 Верю — Не верю?\n\n"
        f"{context.user_data['question']}"
    )

    keyboard = [[
        InlineKeyboardButton(
            "Верю ❤️",
            callback_data="vote:yes"
        ),
        InlineKeyboardButton(
            "Не верю 🤔",
            callback_data="vote:no"
        ),
    ]]

    try:
        sent_message = await context.bot.send_message(
            chat_id=CHANNEL_ID,
            text=question_text,
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

        key = (sent_message.chat.id, sent_message.message_id)

        context.bot_data.setdefault("posts", {})[key] = {
            "question": context.user_data["question"],
            "answer": context.user_data["answer"],
            "explanation": context.user_data["explanation"],
            "votes": {},
            "yes_count": 0,
            "no_count": 0,
        }

        await query.edit_message_text(
            "🐥 Готово! Вопрос опубликован в канале!"
        )

    except Exception:
        logging.exception("Ошибка публикации")
        await query.edit_message_text(
            "Не удалось опубликовать вопрос. "
            "Проверь настройки канала и CHANNEL_ID."
        )

    context.user_data.clear()
    return ConversationHandler.END


async def handle_vote(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    query = update.callback_query

    if not query.message:
        await query.answer("Не удалось определить публикацию.")
        return

    key = (query.message.chat.id, query.message.message_id)
    post = context.bot_data.get("posts", {}).get(key)

    if not post:
        await query.answer(
            "Информация об этом вопросе недоступна. "
            "Возможно, бот перезапускался.",
            show_alert=True
        )
        return

    user_id = query.from_user.id

    if user_id in post["votes"]:
        await query.answer(
            "Ты уже голосовал за этот вопрос! 🐥",
            show_alert=True
        )
        return

    vote = "yes" if query.data == "vote:yes" else "no"
    post["votes"][user_id] = vote

    if vote == "yes":
        post["yes_count"] += 1
    else:
        post["no_count"] += 1

    user_answer = "верю" if vote == "yes" else "не верю"

    if user_answer == post["answer"]:
        result = "🎉 Правильно! Ты угадал!"
    else:
        result = "🙂 На этот раз не угадал!"

    message = (
        f"{result}\n\n"
        f"Правильный ответ: {post['answer'].capitalize()}\n\n"
        f"{post['explanation']}"
    )

    await query.answer(message[:195], show_alert=True)


async def show_stats(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    if update.effective_chat.type != "private":
        await update.message.reply_text(
            "🐥 Статистику можно посмотреть в личном чате с Лерри."
        )
        return

    posts = context.bot_data.get("posts", {})

    if not posts:
        await update.message.reply_text(
            "🐥 Пока нет опубликованных вопросов."
        )
        return

    total_yes = sum(p["yes_count"] for p in posts.values())
    total_no = sum(p["no_count"] for p in posts.values())
    total_votes = total_yes + total_no

    result = (
        "🐥 СТАТИСТИКА ЛЕРРИ\n\n"
        f"Опубликовано вопросов: {len(posts)}\n\n"
        f"Верю ❤️: {total_yes}\n"
        f"Не верю 🤔: {total_no}\n\n"
        f"Всего голосов: {total_votes}"
    )

    await update.message.reply_text(result)


async def cancel(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    context.user_data.clear()
    await update.message.reply_text("Создание вопроса отменено.")
    return ConversationHandler.END


def main():
    if not TOKEN:
        raise RuntimeError("Не найден секрет BOT_TOKEN")

    if not CHANNEL_ID:
        raise RuntimeError("Не найден секрет CHANNEL_ID")

    app = Application.builder().token(TOKEN).build()

    conversation = ConversationHandler(
        entry_points=[CommandHandler("new", new_question)],
        states={
            QUESTION: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    get_question
                )
            ],
            ANSWER: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    get_answer
                )
            ],
            EXPLANATION: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    get_explanation
                )
            ],
            CONFIRM: [
                CallbackQueryHandler(
                    confirm_publish,
                    pattern=r"^confirm:(publish|cancel)$"
                )
            ],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
        allow_reentry=True,
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("stats", show_stats))
    app.add_handler(conversation)
    app.add_handler(
        CallbackQueryHandler(
            handle_vote,
            pattern=r"^vote:(yes|no)$"
        )
    )

    logging.info("Лерри запущен!")
    app.run_polling()


if __name__ == "__main__":
    main()
