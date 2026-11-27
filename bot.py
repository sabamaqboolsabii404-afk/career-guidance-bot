"""AI-Powered Career Guidance Bot - Telegram front end (long polling)."""
import logging
import os

from telegram import Update
from telegram.constants import ChatAction
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)

import llm
import store

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s: %(message)s", level=logging.INFO
)
log = logging.getLogger("careerbot")

INTERESTS, SKILLS, GOALS = range(3)

HELP = (
    "Commands:\n"
    "/start - build your profile (interests, skills, goals)\n"
    "/careers - recommended career fields\n"
    "/skills - skills you should develop\n"
    "/roadmap - personalized learning roadmap\n"
    "/profile - show your saved profile\n"
    "/reset - delete your data and start over\n\n"
    "You can also just type any career question."
)


async def reply(update: Update, text: str) -> None:
    """Send text, splitting for Telegram's 4096 character limit."""
    for i in range(0, len(text), 4000):
        await update.message.reply_text(text[i : i + 4000])


async def generate(update: Update, prompt: str, use_history: bool = False) -> None:
    uid = update.effective_user.id
    await update.message.chat.send_action(ChatAction.TYPING)
    try:
        history = store.get_history(uid) if use_history else []
        answer = await llm.ask(history, prompt, store.profile_text(uid))
    except Exception:
        log.exception("LLM call failed")
        await update.message.reply_text("The AI service is busy right now. Please try again in a moment.")
        return
    if use_history:
        store.add_history(uid, prompt, answer)
    await reply(update, answer)


# ---- onboarding conversation -------------------------------------------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    name = update.effective_user.first_name or "there"
    await update.message.reply_text(
        f"Hi {name}! I'm CareerPath, your AI career guidance assistant.\n"
        "Let's build your profile in 3 quick questions.\n\n"
        "1/3: What subjects or activities are you interested in? (e.g. web development, design, data, helping people)"
    )
    return INTERESTS


async def got_interests(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["interests"] = update.message.text
    await update.message.reply_text("2/3: What skills do you already have? (programming languages, tools, soft skills)")
    return SKILLS


async def got_skills(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["skills"] = update.message.text
    await update.message.reply_text("3/3: What are your goals? (dream job, salary, remote work, further studies, etc.)")
    return GOALS


async def got_goals(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    d = context.user_data
    store.save_profile(update.effective_user.id, d["interests"], d["skills"], update.message.text)
    await update.message.reply_text("Thanks! Analyzing your profile...")
    await generate(
        update,
        "Based on my profile, recommend 3 to 4 suitable career fields. For each give: why it fits me, "
        "typical roles, and one first step. End by telling me I can use /skills and /roadmap.",
    )
    return ConversationHandler.END


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text("Cancelled. Send /start whenever you want to begin again.")
    return ConversationHandler.END


# ---- commands ------------------------------------------------------------------
async def need_profile(update: Update) -> bool:
    if store.get_profile(update.effective_user.id):
        return False
    await update.message.reply_text("I need your profile first. Send /start to set it up.")
    return True


async def careers(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if await need_profile(update):
        return
    await generate(update, "Recommend 3 to 4 career fields that match my profile, with reasons and typical roles.")


async def skills(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if await need_profile(update):
        return
    await generate(
        update,
        "Compare my current skills with what my best-fit career needs. List the skills I should develop, "
        "grouped as Must-have, Good-to-have and Soft skills, with one learning resource type for each.",
    )


async def roadmap(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if await need_profile(update):
        return
    await generate(
        update,
        "Create a personalized learning roadmap for my best-fit career: Phase 1 (months 1-2), Phase 2 "
        "(months 3-4), Phase 3 (months 5-6), and Phase 4 (months 7-12). Include topics, a mini project for "
        "each phase, and suggested free resources.",
    )


async def show_profile(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    p = store.get_profile(update.effective_user.id)
    if not p:
        await update.message.reply_text("No profile saved yet. Send /start to create one.")
        return
    await update.message.reply_text(
        f"Interests: {p['interests']}\nSkills: {p['skills']}\nGoals: {p['goals']}"
    )


async def reset(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    store.reset(update.effective_user.id)
    await update.message.reply_text("Your data has been deleted. Send /start to begin again.")


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(HELP)


async def chat(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await generate(update, update.message.text, use_history=True)


def main() -> None:
    app = Application.builder().token(os.environ["TELEGRAM_BOT_TOKEN"]).build()

    onboarding = ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={
            INTERESTS: [MessageHandler(filters.TEXT & ~filters.COMMAND, got_interests)],
            SKILLS: [MessageHandler(filters.TEXT & ~filters.COMMAND, got_skills)],
            GOALS: [MessageHandler(filters.TEXT & ~filters.COMMAND, got_goals)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )
    app.add_handler(onboarding)
    app.add_handler(CommandHandler("careers", careers))
    app.add_handler(CommandHandler("skills", skills))
    app.add_handler(CommandHandler("roadmap", roadmap))
    app.add_handler(CommandHandler("profile", show_profile))
    app.add_handler(CommandHandler("reset", reset))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, chat))

    log.info("CareerPath bot started (polling)")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
