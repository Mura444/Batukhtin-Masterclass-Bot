import asyncio
import os
import logging

from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

# Настройка логирования — чтобы видеть ошибки в Render Logs
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ====================== ТВОИ HANDLERS ======================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Привет! Я бот для мастер-класса Батухтина.")

async def echo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Простое эхо — повторяет сообщение пользователя"""
    await update.message.reply_text(update.message.text)

# Добавляй сюда свои остальные команды, например:
# async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
#     await update.message.reply_text("Вот список команд...")

# ====================== ЗАПУСК БОТА ======================
async def main():
    TOKEN = os.getenv("BOT_TOKEN")
    if not TOKEN:
        logger.error("BOT_TOKEN не найден в переменных окружения!")
        raise ValueError("BOT_TOKEN не найден!")

    application = (
        Application.builder()
        .token(TOKEN)
        .build()
    )

    # Регистрируем handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, echo))

    # Здесь добавляй остальные handlers:
    # application.add_handler(CommandHandler("help", help_command))

    logger.info("Бот успешно запущен и начал polling...")
    await application.run_polling()

if __name__ == "__main__":
    asyncio.run(main())
