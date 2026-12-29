import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder, CommandHandler, MessageHandler,
    CallbackQueryHandler, ContextTypes, filters
)

# Log වෙන විදිය
logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)

# ඔයාගේ BotFather Token එක සහ @ නැතුව username එක මෙතනට දාන්න
BOT_TOKEN = "9297353546:AAEVnegnsT0PtGBJO4GkXP6GBorvKf12fy4"
BOT_USERNAME = "vexgorupmd_bot"

# 1. අලුත් කෙනෙක් Group එකට ආවම (හෝ බොට්ව අලුත් Group එකකට Add කළාම)
async def welcome_member(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat
    bot_id = context.bot.id

    for member in update.message.new_chat_members:
        # බොට්වම අලුත් group එකකට add කළා නම්:
        if member.id == bot_id:
            await update.message.reply_text(
                f"🚀 **Thanks for adding me to {chat.title}!**\n\n"
                f"Please make me an **Admin** so I can welcome new members with their profile cards and reply properly!\n"
                f"⚡ *Powered by DTZ / SITHUWA*",
                parse_mode="Markdown"
            )
            continue

        if member.is_bot:
            continue  # වෙන බොට් කෙනෙක් නම් නොසලකා හරින්න

        # අලුත් member ගේ තොරතුරු ලබාගැනීම
        user_id = member.id
        first_name = member.first_name
        username = f"@{member.username}" if member.username else "Not Set"
        is_premium = "Telegram Premium 💎" if member.is_premium else "Normal Telegram 📱"

        caption = (
            f"╭────────────────────╮\n"
            f"  ✨ **ᴡᴇʟᴄᴏᴍᴇ ᴛᴏ {chat.title.upper()}** ✨\n"
            f"╰────────────────────╯\n\n"
            f"👤 **ɴᴀᴍᴇ:** {first_name}\n"
            f"🆔 **ᴜꜱᴇʀ ɪᴅ:** `{user_id}`\n"
            f"🔗 **ᴜꜱᴇʀɴᴀᴍᴇ:** {username}\n"
            f"📲 **ᴀᴄᴄᴏᴜɴᴛ:** {is_premium}\n\n"
            f"💬 *Type `hy` in the group to say hello!*\n"
            f"👇 *Use the buttons below:*"
        )

        # Inbox එකට යන්න සහ තමන්ගේ Group එකට Add කරගන්න Buttons
        keyboard = [
            [
                InlineKeyboardButton(
                    "🤖 Start Private Intro (Inbox)",
                    url=f"https://t.me/{BOT_USERNAME}?start=intro"
                )
            ],
            [
                InlineKeyboardButton(
                    "➕ Add Me To Your Group",
                    url=f"https://t.me/{BOT_USERNAME}?startgroup=true"
                )
            ]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        # Profile Photo (DP) එක අරගෙන Card එක යැවීම
        try:
            photos = await context.bot.get_user_profile_photos(user_id, limit=1)
            if photos.total_count > 0:
                photo_file_id = photos.photos[0][-1].file_id
                await update.message.reply_photo(
                    photo=photo_file_id,
                    caption=caption,
                    parse_mode="Markdown",
                    reply_markup=reply_markup
                )
            else:
                await update.message.reply_text(
                    text=caption,
                    parse_mode="Markdown",
                    reply_markup=reply_markup
                )
        except Exception as e:
            logging.error(f"Error sending welcome card: {e}")
            await update.message.reply_text(caption, parse_mode="Markdown", reply_markup=reply_markup)


# 2. කෙනෙක් "hy" හෝ "hi" දැම්මම English එකෙන් Reply කිරීම
async def handle_hy(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message and update.message.text:
        text = update.message.text.strip().lower()
        if text in ["hy", "hi", "hey"]:
            chat_name = update.effective_chat.title or "our group"
            user_name = update.effective_user.first_name
            reply_msg = (
                f"Hey **{user_name}**! 👋✨\n"
                f"Welcome to **{chat_name}**! Hope you have an awesome time here. "
                f"Feel free to chat and enjoy! 🚀"
            )
            await update.message.reply_text(reply_msg, parse_mode="Markdown")


# 3. බොට්ගේ Inbox එකට ආවම (/start)
async def start_private(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type == "private":
        keyboard = [
            [InlineKeyboardButton("💻 Developer / Bot Maker", callback_data="role_dev")],
            [InlineKeyboardButton("🎮 Gamer / Edits", callback_data="role_gamer")],
            [InlineKeyboardButton("💬 Just Here to Chat & Chill", callback_data="role_chill")],
            [InlineKeyboardButton("➕ Add Me To Your Group", url=f"https://t.me/{BOT_USERNAME}?startgroup=true")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text(
            f"Hello **{update.effective_user.first_name}**! 👋\n\n"
            f"Welcome to my inbox! To help me know you better, **what kind of person are you?** Choose one below (or add me to your own group!):",
            parse_mode="Markdown",
            reply_markup=reply_markup
        )


# Button එක click කළාම දෙන පිළිතුර
async def role_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    roles = {
        "role_dev": "Nice to meet a **Developer / Bot Maker**! 💻🚀 You're going to fit right in.",
        "role_gamer": "Awesome! A **Gamer / Editor** 🎮🔥 Enjoy sharing your vibes in the group.",
        "role_chill": "Cool! Someone who's here to **Chat & Chill** 💬✨ Have a great time!"
    }
    response = roles.get(query.data, "Nice to meet you!")
    
    # Role එක තෝරගත්තට පස්සෙත් group එකට add කරගන්න button එක පෙන්නනවා
    keyboard = [[InlineKeyboardButton("➕ Add Me To Your Group", url=f"https://t.me/{BOT_USERNAME}?startgroup=true")]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(
        text=f"{response}\n\nYour profile has been noted! ✅\nWant a cool welcome bot for your own group?",
        parse_mode="Markdown",
        reply_markup=reply_markup
    )


if __name__ == "__main__":
    app = ApplicationBuilder().token(BOT_TOKEN).build()

    app.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, welcome_member))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND & filters.ChatType.GROUPS, handle_hy))
    app.add_handler(CommandHandler("start", start_private))
    app.add_handler(CallbackQueryHandler(role_callback, pattern="^role_"))

    print("Bot is running...")
    app.run_polling()
