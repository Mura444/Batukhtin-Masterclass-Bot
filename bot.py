import logging
import os
from typing import Optional

from dotenv import load_dotenv
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ParseMode
from telegram.error import BadRequest
from telegram.ext import (
    Application,
    ApplicationBuilder,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
)
from telegram.request import HTTPXRequest

# ---------- Конфиг ----------

load_dotenv()

BOT_TOKEN: Optional[str] = os.getenv("BOT_TOKEN")
PROXY_URL: Optional[str] = os.getenv("PROXY_URL") or None  # пустую строку -> None
WEBINAR_DATE: str = os.getenv("WEBINAR_DATE", "скоро")
WEBINAR_LINK: str = os.getenv("WEBINAR_LINK", "https://example.com/webinar")

if not BOT_TOKEN:
    raise RuntimeError(
        "BOT_TOKEN не задан. Создай файл .env рядом с bot.py "
        "и добавь строку: BOT_TOKEN=123:ABC..."
    )

# ---------- Логирование ----------

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
# httpx сильно шумит на INFO — приглушим
logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger(__name__)

# ---------- Тексты и клавиатуры ----------

WELCOME_TEXT = (
    "👋 <b>Привет!</b>\n\n"
    "Это бот-помощник к бесплатному вебинару.\n"
    f"📅 Дата: <b>{WEBINAR_DATE}</b>\n\n"
    "Выбери, что тебе интересно:"
)

MENU_BUTTONS = [
    ("📚 Начать подготовку", "menu:start"),
    ("🕒 Когда вебинар?", "menu:when"),
    ("🔗 Ссылка на трансляцию", "menu:link"),
    ("❓ Частые вопросы", "menu:faq"),
]


def main_kb() -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(text, callback_data=cb)] for text, cb in MENU_BUTTONS]
    return InlineKeyboardMarkup(rows)


def back_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton("⬅️ Назад в меню", callback_data="menu:back")]]
    )


# ---------- Вспомогалки ----------

async def safe_edit(update: Update, text: str, kb: InlineKeyboardMarkup) -> None:
    """edit_message_text + защита от 'Message is not modified'."""
    query = update.callback_query
    try:
        await query.edit_message_text(
            text=text,
            reply_markup=kb,
            parse_mode=ParseMode.HTML,
            disable_web_page_preview=True,
        )
    except BadRequest as e:
        if "not modified" in str(e).lower():
            # Пользователь жмёт ту же кнопку — просто игнорируем
            return
        raise


# ---------- Хендлеры команд ----------

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        WELCOME_TEXT,
        reply_markup=main_kb(),
        parse_mode=ParseMode.HTML,
    )


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Команды:\n"
        "/start — главное меню\n"
        "/help — эта справка"
    )


# ---------- Хендлеры callback'ов ----------

async def on_menu_back(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.callback_query.answer()
    await safe_edit(update, WELCOME_TEXT, main_kb())


async def on_menu_item(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    data = query.data

    if data == "menu:start":
        text = (
            "📚 <b>С чего начать</b>\n\n"
            "1. Пролистай материалы в канале-сателлите.\n"
            "2. Приготовь вопросы — на вебинаре будет время на Q&A.\n"
            "3. Добавь дату в календарь, чтобы не забыть."
        )
    elif data == "menu:when":
        text = f"🕒 Вебинар пройдёт <b>{WEBINAR_DATE}</b>.\nЗа час до старта пришлём напоминание."
    elif data == "menu:link":
        text = (
            "🔗 Ссылка на трансляцию:\n"
            f"<a href=\"{WEBINAR_LINK}\">{WEBINAR_LINK}</a>\n\n"
            "Открывается за 15 минут до начала."
        )
    elif data == "menu:faq":
        text = (
            "❓ <b>Частые вопросы</b>\n\n"
            "• <b>Будет ли запись?</b> Да, пришлём в этот же чат.\n"
            "• <b>Это платно?</b> Нет, вебинар бесплатный.\n"
            "• <b>Нужно ли готовиться?</b> Желательно, но не обязательно."
        )
    else:
        # На всякий случай — не должно сюда попадать из-за pattern
        text = "Раздел пока пуст."

    await safe_edit(update, text, back_kb())


async def on_unknown_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Ловит любой callback, который не подошёл под предыдущие паттерны."""
    query = update.callback_query
    logger.warning("Неизвестный callback: %r от user_id=%s", query.data, query.from_user.id)
    await query.answer("Эта кнопка устарела 🙈 Открываю меню…", show_alert=False)
    await safe_edit(update, WELCOME_TEXT, main_kb())


# ---------- Обработчик ошибок ----------

async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    logger.exception("Ошибка при обработке апдейта", exc_info=context.error)


# ---------- Запуск ----------

def build_application() -> Application:
    builder = ApplicationBuilder().token(BOT_TOKEN)

    if PROXY_URL:
        logger.info("Использую прокси: %s", PROXY_URL)
        # Один и тот же прокси и для обычных запросов, и для getUpdates
        builder = builder.request(
            HTTPXRequest(proxy=PROXY_URL)
        ).get_updates_request(
            HTTPXRequest(proxy=PROXY_URL)
        )

    app = builder.build()

    # Команды
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))

    # Callback'и — порядок важен: сначала конкретные паттерны, потом fallback
    app.add_handler(CallbackQueryHandler(on_menu_back, pattern=r"^menu:back$"))
    app.add_handler(CallbackQueryHandler(on_menu_item, pattern=r"^menu:(start|when|link|faq)$"))
    app.add_handler(CallbackQueryHandler(on_unknown_callback))  # без pattern -> всё остальное

    # Ошибки
    app.add_error_handler(error_handler)

    return app


def main() -> None:
    app = build_application()
    logger.info("Бот запускается…")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()