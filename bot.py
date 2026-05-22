import logging
import os
import asyncio
import tempfile
from telegram import Update
from telegram.ext import Application, MessageHandler, CommandHandler, filters, ContextTypes
from dotenv import load_dotenv
from analyzer import analyze_competitor
from xlsx_reader import read_reviews_from_xlsx

load_dotenv()

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
sessions = {}


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Привет! Я анализирую карточки конкурентов на WB.\n\n"
        "Как пользоваться:\n"
        "1. Скинь скрины слайдов карточки конкурента\n"
        "2. Скинь xlsx файл с отзывами (скачать на WB) или просто вставь текст отзывов\n"
        "3. Напиши /analyze — получишь полный разбор\n\n"
        "Команды:\n"
        "/analyze — запустить анализ\n"
        "/clear — очистить и начать заново\n"
        "/status — сколько материалов собрано"
    )


def get_session(uid):
    if uid not in sessions:
        sessions[uid] = {"photos": [], "reviews": ""}
    return sessions[uid]


async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    session = get_session(uid)

    photo = update.message.photo[-1]
    file = await context.bot.get_file(photo.file_id)

    import io
    buf = io.BytesIO()
    await file.download_to_memory(buf)
    session["photos"].append(buf.getvalue())

    count = len(session["photos"])
    await update.message.reply_text(f"Фото {count} добавлено. Скидывай ещё или пиши /analyze")


async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    session = get_session(uid)
    doc = update.message.document

    if not doc:
        return

    fname = doc.file_name or ""

    if fname.endswith(".xlsx") or fname.endswith(".xls"):
        msg = await update.message.reply_text("Читаю отзывы из файла...")
        try:
            file = await context.bot.get_file(doc.file_id)
            tmp_path = os.path.join(tempfile.gettempdir(), f"wb_reviews_{uid}.xlsx")
            await file.download_to_drive(tmp_path)
            reviews_text = read_reviews_from_xlsx(tmp_path)
            try:
                os.unlink(tmp_path)
            except:
                pass

            session["reviews"] += "\n" + reviews_text
            count = reviews_text.count("\n") + 1
            await msg.edit_text(f"Загружено {count} отзывов из файла. Пиши /analyze когда готов.")
        except Exception as e:
            await msg.edit_text(f"Ошибка чтения файла: {str(e)[:200]}")
    else:
        await update.message.reply_text("Поддерживаю только .xlsx файлы с отзывами.")


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    text = update.message.text.strip()
    if text.startswith("/"):
        return
    session = get_session(uid)
    session["reviews"] += "\n" + text
    await update.message.reply_text("Отзывы добавлены. Пиши /analyze когда готов.")


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    session = get_session(uid)
    photos = len(session["photos"])
    reviews = len(session["reviews"].strip())
    await update.message.reply_text(
        f"Собрано:\nФото: {photos} шт\nОтзывы: {reviews} символов\n\nНапиши /analyze когда готов."
    )


async def clear(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    sessions[uid] = {"photos": [], "reviews": ""}
    await update.message.reply_text("Очищено. Начинай заново.")


async def analyze(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    session = get_session(uid)
    photos = session["photos"]
    reviews = session["reviews"].strip()

    if not photos and not reviews:
        await update.message.reply_text(
            "Нет материалов. Скинь скрины слайдов и/или xlsx с отзывами."
        )
        return

    msg = await update.message.reply_text("Анализирую, подожди...")

    try:
        result = await asyncio.get_event_loop().run_in_executor(
            None, analyze_competitor, photos, reviews
        )
        await msg.delete()
        for part in split_text(result, 4000):
            await update.message.reply_text(part)
        sessions[uid] = {"photos": [], "reviews": ""}
        await update.message.reply_text("Готово! Можешь скидывать следующего конкурента.")
    except Exception as e:
        logger.error(f"Error: {e}", exc_info=True)
        await msg.edit_text(f"Ошибка: {str(e)[:300]}")


def split_text(text, max_len):
    parts = []
    while len(text) > max_len:
        split_at = text.rfind('\n', 0, max_len)
        if split_at == -1:
            split_at = max_len
        parts.append(text[:split_at])
        text = text[split_at:].lstrip('\n')
    if text:
        parts.append(text)
    return parts


def main():
    if not BOT_TOKEN:
        raise ValueError("TELEGRAM_BOT_TOKEN not set in .env")

    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("analyze", analyze))
    app.add_handler(CommandHandler("clear", clear))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    app.add_handler(MessageHandler(filters.Document.ALL, handle_document))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    logger.info("Competitor Analysis Bot started!")
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(app.run_polling(allowed_updates=Update.ALL_TYPES))


if __name__ == "__main__":
    main()
