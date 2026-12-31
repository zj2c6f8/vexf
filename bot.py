import logging
import html
import io
import json
import requests
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder, CommandHandler, MessageHandler,
    CallbackQueryHandler, ContextTypes, filters
)

logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)

# ==========================================
# ⚙️ CONFIG (මෙතනට ඔයාගේ විස්තර දාන්න)
# ==========================================
BOT_TOKEN = "9297353546:AAEVnegnsT0PtGBJO4GkXP6GBorvKf12fy4"  # 👈 මෙතනට @BotFather ගෙන් ගත්ත BOT TOKEN එක දාන්න
BOT_USERNAME = "vexgorupmd_bot"    # 👈 @ නැතුව Bot Username එක දාන්න
BOT_BANNER = "https://pomf2.lain.la/f/mskztoha.jpg"

SUPUN_API_KEY = "supun_804610930b9bf51b1bac544c42f92fa9"
BASE_URL = "https://supunofc.site/api"


# ==========================================
# 🛠️ HELPER FUNCTIONS (SMART PARSER)
# ==========================================
def safe_json_format(data, max_len=3500):
    if isinstance(data, (dict, list)):
        text = json.dumps(data, indent=2, ensure_ascii=False)
    else:
        text = str(data)
    if len(text) > max_len:
        text = text[:max_len] + "\n... (truncated)"
    return f"<pre>{html.escape(text)}</pre>"


async def call_api_and_reply(update: Update, path: str, params: dict = None, title: str = "Result", method="GET", files=None):
    msg = await update.message.reply_text("⏳ <i>Processing...</i>", parse_mode="HTML")
    if params is None:
        params = {}
    params["apikey"] = SUPUN_API_KEY
    url = f"{BASE_URL}{path}"

    try:
        if method == "POST":
            resp = requests.post(url, params=params, files=files, timeout=45)
        else:
            resp = requests.get(url, params=params, timeout=45)

        content_type = resp.headers.get("Content-Type", "")

        # 1. කෙලින්ම Binary Audio / Image / ZIP ආවොත්
        if "audio/" in content_type:
            bio = io.BytesIO(resp.content)
            bio.name = "ai_voice.mp3"
            await update.message.reply_audio(audio=bio, title=title, caption=f"✅ <b>{html.escape(title)}</b>", parse_mode="HTML")
            await msg.delete()
            return

        if "image/" in content_type:
            bio = io.BytesIO(resp.content)
            bio.name = "result.png"
            await update.message.reply_photo(photo=bio, caption=f"✅ <b>{html.escape(title)}</b>", parse_mode="HTML")
            await msg.delete()
            return

        if "application/zip" in content_type or "octet-stream" in content_type:
            bio = io.BytesIO(resp.content)
            bio.name = "download.zip"
            await update.message.reply_document(document=bio, caption=f"✅ <b>{html.escape(title)}</b>", parse_mode="HTML")
            await msg.delete()
            return

        # 2. JSON Response එක Smart විදියට Extract කිරීම
        try:
            data = resp.json()
        except ValueError:
            text = resp.text[:3500]
            await msg.edit_text(f"✅ <b>{html.escape(title)}</b>\n\n{html.escape(text)}", parse_mode="HTML")
            return

        if isinstance(data, dict):
            # --- A. AI Voice (audio.stream_url) ---
            audio_obj = data.get("audio") or (data.get("result", {}).get("audio") if isinstance(data.get("result"), dict) else None)
            if isinstance(audio_obj, dict) and audio_obj.get("stream_url"):
                stream_url = audio_obj["stream_url"]
                try:
                    a_resp = requests.get(stream_url, timeout=30)
                    bio = io.BytesIO(a_resp.content)
                    bio.name = "ai_voice.mp3"
                    await update.message.reply_audio(audio=bio, title=title, caption=f"🔊 <b>{html.escape(title)}</b>", parse_mode="HTML")
                    await msg.delete()
                    return
                except Exception:
                    await msg.edit_text(f"🔊 <b>{html.escape(title)}</b>\n\n🔗 <a href='{html.escape(stream_url)}'>Listen Audio</a>", parse_mode="HTML")
                    return

            # --- B. AI Chat (result.text / result / response / answer) ---
            if title in ["Grok AI", "Blackbox AI", "Deep Chat AI"]:
                ai_text = None
                res = data.get("result")
                if isinstance(res, dict):
                    ai_text = res.get("text") or res.get("response") or res.get("answer") or res.get("message") or res.get("content")
                elif isinstance(res, str):
                    ai_text = res
                if not ai_text:
                    for key in ["response", "answer", "text", "message", "output", "data"]:
                        if isinstance(data.get(key), str):
                            ai_text = data.get(key)
                            break
                if ai_text:
                    await msg.edit_text(f"🤖 <b>{html.escape(title)}</b>\n\n{html.escape(ai_text)[:3900]}", parse_mode="HTML")
                    return

            # --- C. Image / Video / Download URLs ---
            def find_media_url(obj):
                if isinstance(obj, str) and obj.startswith("http"):
                    return obj
                if isinstance(obj, dict):
                    for k in ["url", "download_url", "dl_url", "link", "image", "img", "video", "short_url", "shortUrl", "result", "data"]:
                        if k in obj:
                            found = find_media_url(obj[k])
                            if found:
                                return found
                if isinstance(obj, list) and obj:
                    return find_media_url(obj[0])
                return None

            if any(x in title for x in ["Upload", "Short URL", "Logo", "Screenshot", "QR", "Downloader", "DL"]):
                media_url = find_media_url(data.get("result") or data.get("data") or data)
                if media_url:
                    low = media_url.lower()
                    if any(ext in low for ext in [".jpg", ".jpeg", ".png", ".webp"]) or "Logo" in title or "Screenshot" in title:
                        try:
                            await update.message.reply_photo(photo=media_url, caption=f"✅ <b>{html.escape(title)}</b>\n🔗 {html.escape(media_url)}", parse_mode="HTML")
                            await msg.delete()
                            return
                        except Exception:
                            pass
                    if ".mp4" in low or "video" in low:
                        try:
                            await update.message.reply_video(video=media_url, caption=f"✅ <b>{html.escape(title)}</b>\n🔗 {html.escape(media_url)}", parse_mode="HTML")
                            await msg.delete()
                            return
                        except Exception:
                            pass
                    await msg.edit_text(f"✅ <b>{html.escape(title)}</b>\n\n🔗 {html.escape(media_url)}", parse_mode="HTML")
                    return

        # --- D. අනිත් සියලුම JSON Responses ලස්සනට format කිරීම ---
        def format_clean(obj, limit=15):
            lines = []
            items = obj.get("result") or obj.get("data") or obj.get("articles") or obj.get("items") or obj
            if isinstance(items, list):
                for i, item in enumerate(items[:limit], 1):
                    if isinstance(item, dict):
                        t = item.get("title") or item.get("name") or item.get("text") or item.get("headline") or ""
                        u = item.get("url") or item.get("link") or item.get("download_url") or ""
                        line = f"<b>{i}.</b> {html.escape(str(t)[:120])}"
                        if u:
                            line += f"\n   🔗 {html.escape(str(u))}"
                        lines.append(line)
                    else:
                        lines.append(f"• {html.escape(str(item)[:150])}")
                return "\n\n".join(lines)
            return safe_json_format(obj)

        clean_out = format_clean(data)
        await msg.edit_text(f"✅ <b>{html.escape(title)}</b>\n\n{clean_out[:3900]}", parse_mode="HTML")

    except Exception as e:
        await msg.edit_text(f"❌ <b>Error:</b> <code>{html.escape(str(e))}</code>", parse_mode="HTML")


# ==========================================
# 🛡️ 1. GROUP MANAGEMENT
# ==========================================
async def welcome_member(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat
    bot_id = context.bot.id
    chat_title = html.escape(chat.title or "Our Group")

    for member in update.message.new_chat_members:
        if member.id == bot_id:
            await update.message.reply_photo(
                photo=BOT_BANNER,
                caption=(
                    f"🚀 <b>Thanks for adding me to {chat_title}!</b>\n\n"
                    f"Use /menu to see all my tools!\n"
                    f"Please make me an <b>Admin</b> so I can welcome new members.\n"
                    f"⚡ <i>Powered by DTZ / SITHUWA</i>"
                ),
                parse_mode="HTML"
            )
            continue

        if member.is_bot:
            continue

        user_id = member.id
        first_name = html.escape(member.first_name)
        username = f"@{member.username}" if member.username else "Not Set"
        is_premium = "Telegram Premium 💎" if member.is_premium else "Normal Telegram 📱"

        caption = (
            f"╭────────────────────╮\n"
            f"  ✨ <b>ᴡᴇʟᴄᴏᴍᴇ ᴛᴏ {chat_title.upper()}</b> ✨\n"
            f"╰────────────────────╯\n\n"
            f"👤 <b>ɴᴀᴍᴇ:</b> {first_name}\n"
            f"🆔 <b>ᴜꜱᴇʀ ɪᴅ:</b> <code>{user_id}</code>\n"
            f"🔗 <b>ᴜꜱᴇʀɴᴀᴍᴇ:</b> {username}\n"
            f"📲 <b>ᴀᴄᴄᴏᴜɴᴛ:</b> {is_premium}\n\n"
            f"💬 <i>Type <code>hy</code> in the group to say hello!</i>\n"
            f"🛠 <i>Type /menu for All Tools!</i>"
        )

        keyboard = [
            [InlineKeyboardButton("🤖 Start Private Intro (Inbox)", url=f"https://t.me/{BOT_USERNAME}?start=intro")],
            [InlineKeyboardButton("➕ Add Me To Your Group", url=f"https://t.me/{BOT_USERNAME}?startgroup=true")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        try:
            photos = await context.bot.get_user_profile_photos(user_id, limit=1)
            photo_to_send = photos.photos[0][-1].file_id if photos.total_count > 0 else BOT_BANNER
            await update.message.reply_photo(
                photo=photo_to_send,
                caption=caption,
                parse_mode="HTML",
                reply_markup=reply_markup
            )
        except Exception as e:
            logging.error(f"Welcome error: {e}")
            await update.message.reply_text(caption, parse_mode="HTML", reply_markup=reply_markup)


async def handle_hy(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message and update.message.text:
        text = update.message.text.strip().lower()
        if text in ["hy", "hi", "hey"]:
            chat_name = html.escape(update.effective_chat.title or "our group")
            user_name = html.escape(update.effective_user.first_name)
            await update.message.reply_text(
                f"Hey <b>{user_name}</b>! 👋✨\n"
                f"Welcome to <b>{chat_name}</b>! Feel free to chat or use /menu to try my tools! 🚀",
                parse_mode="HTML"
            )


async def start_private(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type == "private":
        user_name = html.escape(update.effective_user.first_name)
        keyboard = [
            [InlineKeyboardButton("💻 Developer / Bot Maker", callback_data="role_dev")],
            [InlineKeyboardButton("🎮 Gamer / Edits", callback_data="role_gamer")],
            [InlineKeyboardButton("💬 Just Here to Chat & Chill", callback_data="role_chill")],
            [InlineKeyboardButton("🛠 Open All Tools Menu", callback_data="menu_home")],
            [InlineKeyboardButton("➕ Add Me To Your Group", url=f"https://t.me/{BOT_USERNAME}?startgroup=true")]
        ]
        await update.message.reply_photo(
            photo=BOT_BANNER,
            caption=(
                f"Hello <b>{user_name}</b>! 👋\n\n"
                f"Welcome to <b>VEXBOT All-Tool & Group Manager</b>!\n"
                f"To help me know you better, <b>what kind of person are you?</b>"
            ),
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
    else:
        await show_menu(update, context)


async def role_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    roles = {
        "role_dev": "Nice to meet a <b>Developer / Bot Maker</b>! 💻🚀",
        "role_gamer": "Awesome! A <b>Gamer / Editor</b> 🎮🔥",
        "role_chill": "Cool! Here to <b>Chat & Chill</b> 💬✨"
    }
    response = roles.get(query.data, "Nice to meet you!")
    keyboard = [
        [InlineKeyboardButton("🛠 Open All Tools Menu", callback_data="menu_home")],
        [InlineKeyboardButton("➕ Add Me To Your Group", url=f"https://t.me/{BOT_USERNAME}?startgroup=true")]
    ]
    if query.message.photo:
        await query.edit_message_caption(
            caption=f"{response}\n\nYour profile has been noted! ✅",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
    else:
        await query.edit_message_text(
            text=f"{response}\n\nYour profile has been noted! ✅",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )


# ==========================================
# 📋 2. MENU SYSTEM (CATEGORIES)
# ==========================================
MENU_TEXT = {
    "menu_home": (
        "🛠 <b>VEXBOT ALL-TOOL MENU</b>\n\n"
        "Select a category below to view commands:"
    ),
    "menu_upload": (
        "☁️ <b>UPLOAD TOOLS</b>\n\n"
        "• <code>/imgbb &lt;url&gt;</code> - Upload URL to ImgBB\n"
        "• <code>/0x0 &lt;url&gt;</code> - Upload URL to 0x0.st\n"
        "• <code>/catbox &lt;url&gt;</code> - Upload URL (or reply to a photo/file) to Catbox\n"
        "• <code>/fileio &lt;url&gt;</code> - Upload URL to File.io"
    ),
    "menu_dl": (
        "📥 <b>DOWNLOAD TOOLS</b>\n\n"
        "• <code>/ig &lt;instagram_url&gt;</code> - Download Instagram Reel/Post\n"
        "• <code>/ttimg &lt;tiktok_url&gt;</code> - Download TikTok Images\n"
        "• <code>/gdrive &lt;gdrive_url&gt;</code> - Download Google Drive File"
    ),
    "menu_ai": (
        "🤖 <b>AI TOOLS</b>\n\n"
        "• <code>/grok &lt;prompt&gt;</code> - Chat with Grok AI\n"
        "• <code>/blackbox &lt;prompt&gt;</code> - Ask Blackbox AI\n"
        "• <code>/deepchat &lt;prompt&gt;</code> - Chat with Deep Chat AI\n"
        "• <code>/aidetect &lt;image_url&gt;</code> - DeepAI Image Detect\n"
        "• <code>/aivoice &lt;text&gt;</code> - Sinhala AI Voice (TTS)\n"
        "• <code>/logogen &lt;text&gt; | &lt;keywords&gt; | &lt;prompt&gt;</code> - AI Logo Generator"
    ),
    "menu_search": (
        "🔍 <b>SEARCH TOOLS</b>\n\n"
        "• <code>/bilibili &lt;query&gt;</code> - Search Bilibili Videos\n"
        "• <code>/bilishort &lt;query&gt;</code> - Search Bilibili Shorts"
    ),
    "menu_movie": (
        "🎬 <b>MOVIE & SUBTITLE TOOLS</b>\n\n"
        "• <code>/baiscope &lt;url&gt;</code> - Baiscope Subtitle DL\n"
        "• <code>/sinhalasub [maxPages]</code> - SinhalaSub TV Shows\n"
        "• <code>/hoopla &lt;query&gt;</code> - Search HooplaDigital Movies"
    ),
    "menu_news": (
        "📰 <b>NEWS TOOLS</b>\n\n"
        "• <code>/deranacat [slug]</code> - Ada Derana Category (default: hot-news)\n"
        "• <code>/derana &lt;id&gt;</code> - Ada Derana Article by ID\n"
        "• <code>/divaina</code> - Latest Divaina News"
    ),
    "menu_other": (
        "⚙️ <b>OTHER TOOLS</b>\n\n"
        "• <code>/livescore [status]</code> - Goal.com Live Scores (default: all)\n"
        "• <code>/goal &lt;url&gt;</code> - Goal.com Match Details\n"
        "• <code>/ffcalc &lt;amount&gt;</code> - Free Fire Calculator\n"
        "• <code>/yttags &lt;query&gt;</code> - YouTube Tags Generator\n"
        "• <code>/tgreport &lt;target&gt; &lt;reason&gt;</code> - Telegram Report Info"
    ),
    "menu_book": (
        "📚 <b>BOOK & WISHES TOOLS</b>\n\n"
        "• <code>/novels [limit]</code> - Sinhala Novels (default: 5)\n"
        "• <code>/wishdetails &lt;url&gt;</code> - Sinhala Wishes Details\n"
        "• <code>/books [limit]</code> - Sinhala Books (default: 5)"
    ),
    "menu_convert": (
        "🔄 <b>CONVERT TOOLS</b>\n\n"
        "• <code>/ss &lt;url&gt;</code> - Website Screenshot\n"
        "• <code>/web2zip &lt;url&gt;</code> - Website to ZIP\n"
        "• <code>/qr &lt;text&gt;</code> - Generate QR Code\n"
        "• <code>/shorturl &lt;url&gt;</code> - Shorten URL"
    ),
    "menu_random": (
        "🎲 <b>RANDOM TOOLS</b>\n\n"
        "• <code>/wikprompt</code> - Get Random Wiki Prompt"
    )
}


def get_menu_keyboard(current="menu_home"):
    if current == "menu_home":
        return InlineKeyboardMarkup([
            [InlineKeyboardButton("☁️ Upload", callback_data="menu_upload"),
             InlineKeyboardButton("📥 Download", callback_data="menu_dl")],
            [InlineKeyboardButton("🤖 AI Tools", callback_data="menu_ai"),
             InlineKeyboardButton("🔍 Search", callback_data="menu_search")],
            [InlineKeyboardButton("🎬 Movies", callback_data="menu_movie"),
             InlineKeyboardButton("📰 News", callback_data="menu_news")],
            [InlineKeyboardButton("📚 Books", callback_data="menu_book"),
             InlineKeyboardButton("🔄 Convert", callback_data="menu_convert")],
            [InlineKeyboardButton("⚙️ Other", callback_data="menu_other"),
             InlineKeyboardButton("🎲 Random", callback_data="menu_random")]
        ])
    return InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Back to Menu", callback_data="menu_home")]])


async def show_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_photo(
        photo=BOT_BANNER,
        caption=MENU_TEXT["menu_home"],
        parse_mode="HTML",
        reply_markup=get_menu_keyboard("menu_home")
    )


async def menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    key = query.data
    text = MENU_TEXT.get(key, MENU_TEXT["menu_home"])
    if query.message.photo:
        await query.edit_message_caption(caption=text, parse_mode="HTML", reply_markup=get_menu_keyboard(key))
    else:
        await query.edit_message_text(text=text, parse_mode="HTML", reply_markup=get_menu_keyboard(key))


# ==========================================
# ☁️ 3. UPLOAD COMMANDS
# ==========================================
async def cmd_imgbb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        return await update.message.reply_text("Usage: <code>/imgbb &lt;url&gt;</code>", parse_mode="HTML")
    await call_api_and_reply(update, "/upload/imgbb/upload", {"url": context.args[0]}, "ImgBB Upload")


async def cmd_0x0(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        return await update.message.reply_text("Usage: <code>/0x0 &lt;url&gt;</code>", parse_mode="HTML")
    await call_api_and_reply(update, "/upload/0x0/upload", {"url": context.args[0]}, "0x0 Upload")


async def cmd_catbox(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.reply_to_message:
        rep = update.message.reply_to_message
        tg_file = None
        filename = "media.jpg"
        if rep.photo:
            tg_file = await rep.photo[-1].get_file()
            filename = "media.jpg"
        elif rep.document:
            tg_file = await rep.document.get_file()
            filename = rep.document.file_name or "file.bin"
        if tg_file:
            buf = io.BytesIO()
            await tg_file.download_to_memory(buf)
            buf.seek(0)
            return await call_api_and_reply(
                update, "/upload/catbox/upload", {}, "Catbox Upload",
                method="POST", files={"file": (filename, buf)}
            )
    if not context.args:
        return await update.message.reply_text("Usage: <code>/catbox &lt;url&gt;</code> or reply to a photo/file.", parse_mode="HTML")
    await call_api_and_reply(update, "/upload/catbox/upload", {"url": context.args[0]}, "Catbox Upload", method="POST")


async def cmd_fileio(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        return await update.message.reply_text("Usage: <code>/fileio &lt;url&gt;</code>", parse_mode="HTML")
    await call_api_and_reply(update, "/upload/fileio/upload", {"url": context.args[0]}, "File.io Upload")


# ==========================================
# 📥 4. DOWNLOAD COMMANDS
# ==========================================
async def cmd_ig(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        return await update.message.reply_text("Usage: <code>/ig &lt;instagram_url&gt;</code>", parse_mode="HTML")
    await call_api_and_reply(update, "/download/instagram/dl", {"url": context.args[0]}, "Instagram Downloader")


async def cmd_ttimg(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        return await update.message.reply_text("Usage: <code>/ttimg &lt;tiktok_url&gt;</code>", parse_mode="HTML")
    await call_api_and_reply(update, "/download/tt-img/dl", {"url": context.args[0]}, "TikTok Image Downloader")


async def cmd_gdrive(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        return await update.message.reply_text("Usage: <code>/gdrive &lt;gdrive_url&gt;</code>", parse_mode="HTML")
    await call_api_and_reply(update, "/download/gdrive/dl", {"url": context.args[0]}, "Google Drive Downloader")


# ==========================================
# 🤖 5. AI COMMANDS
# ==========================================
async def cmd_grok(update: Update, context: ContextTypes.DEFAULT_TYPE):
    prompt = " ".join(context.args)
    if not prompt:
        return await update.message.reply_text("Usage: <code>/grok &lt;prompt&gt;</code>", parse_mode="HTML")
    await call_api_and_reply(update, "/ai/grok", {"prompt": prompt}, "Grok AI")


async def cmd_blackbox(update: Update, context: ContextTypes.DEFAULT_TYPE):
    prompt = " ".join(context.args)
    if not prompt:
        return await update.message.reply_text("Usage: <code>/blackbox &lt;prompt&gt;</code>", parse_mode="HTML")
    await call_api_and_reply(update, "/ai/blackbox", {"prompt": prompt}, "Blackbox AI")


async def cmd_deepchat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    prompt = " ".join(context.args)
    if not prompt:
        return await update.message.reply_text("Usage: <code>/deepchat &lt;prompt&gt;</code>", parse_mode="HTML")
    await call_api_and_reply(update, "/ai/deep-chat", {"prompt": prompt}, "Deep Chat AI")


async def cmd_aidetect(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        return await update.message.reply_text("Usage: <code>/aidetect &lt;image_url&gt;</code>", parse_mode="HTML")
    await call_api_and_reply(update, "/ai/deepai/detect", {"url": context.args[0]}, "DeepAI Image Detect")


async def cmd_aivoice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = " ".join(context.args)
    if not text:
        return await update.message.reply_text("Usage: <code>/aivoice &lt;text&gt;</code>", parse_mode="HTML")
    await call_api_and_reply(
        update, "/ai/ai-voice",
        {"text": text, "lang": "si", "voiceId": "F1"},
        "AI Voice (Sinhala)"
    )


async def cmd_logogen(update: Update, context: ContextTypes.DEFAULT_TYPE):
    raw = " ".join(context.args)
    if not raw or "|" not in raw:
        return await update.message.reply_text(
            "Usage: <code>/logogen &lt;text&gt; | &lt;keywords&gt; | &lt;prompt&gt;</code>\n"
            "Example: <code>/logogen VEXBOT | anime | modern dark neon logo</code>",
            parse_mode="HTML"
        )
    parts = [p.strip() for p in raw.split("|")]
    logo_text = parts[0]
    keywords = parts[1] if len(parts) > 1 else "anime"
    prompt = parts[2] if len(parts) > 2 else logo_text
    await call_api_and_reply(
        update, "/ai/logo-gen",
        {"text": logo_text, "keywords": keywords, "prompt": prompt},
        "AI Logo Generator"
    )


# ==========================================
# 🔍 6. SEARCH COMMANDS
# ==========================================
async def cmd_bilibili(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = " ".join(context.args)
    if not q:
        return await update.message.reply_text("Usage: <code>/bilibili &lt;query&gt;</code>", parse_mode="HTML")
    await call_api_and_reply(update, "/search/bilibili/search", {"q": q}, "Bilibili Search")


async def cmd_bilishort(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = " ".join(context.args)
    if not q:
        return await update.message.reply_text("Usage: <code>/bilishort &lt;query&gt;</code>", parse_mode="HTML")
    await call_api_and_reply(update, "/search/bilibili/short", {"q": q}, "Bilibili Shorts")


# ==========================================
# 🎬 7. MOVIE & SUBTITLE COMMANDS
# ==========================================
async def cmd_baiscope(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        return await update.message.reply_text("Usage: <code>/baiscope &lt;url&gt;</code>", parse_mode="HTML")
    await call_api_and_reply(update, "/movie/baiscopes/dl", {"url": context.args[0]}, "Baiscope DL")


async def cmd_sinhalasub(update: Update, context: ContextTypes.DEFAULT_TYPE):
    max_pages = context.args[0] if context.args else "10"
    await call_api_and_reply(update, "/movie/sinhalasub/tvshows", {"maxPages": max_pages}, "SinhalaSub TV Shows")


async def cmd_hoopla(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = " ".join(context.args) if context.args else "New"
    await call_api_and_reply(update, "/movie/search/hoopladigitalmv", {"q": q}, "HooplaDigital Movies")


# ==========================================
# 📰 8. NEWS COMMANDS
# ==========================================
async def cmd_deranacat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    slug = context.args[0] if context.args else "hot-news"
    await call_api_and_reply(update, "/news/adaderana/category", {"slug": slug}, f"Ada Derana ({slug})")


async def cmd_derana(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        return await update.message.reply_text("Usage: <code>/derana &lt;article_id&gt;</code>", parse_mode="HTML")
    await call_api_and_reply(update, "/news/adaderana/article", {"id": context.args[0]}, "Ada Derana Article")


async def cmd_divaina(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await call_api_and_reply(update, "/news/divaina", {}, "Divaina News")


# ==========================================
# ⚙️ 9. OTHER TOOLS
# ==========================================
async def cmd_livescore(update: Update, context: ContextTypes.DEFAULT_TYPE):
    status = context.args[0] if context.args else "all"
    await call_api_and_reply(update, "/other/goal/livescore", {"status": status}, "Goal Live Score")


async def cmd_goal(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        return await update.message.reply_text("Usage: <code>/goal &lt;url&gt;</code>", parse_mode="HTML")
    await call_api_and_reply(update, "/other/goal/details", {"url": context.args[0]}, "Goal Match Details")


async def cmd_ffcalc(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        return await update.message.reply_text("Usage: <code>/ffcalc &lt;amount&gt;</code>", parse_mode="HTML")
    await call_api_and_reply(update, "/other/calculator-free-fire", {"q": context.args[0]}, "Free Fire Calculator")


async def cmd_yttags(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = " ".join(context.args)
    if not q:
        return await update.message.reply_text("Usage: <code>/yttags &lt;query&gt;</code>", parse_mode="HTML")
    await call_api_and_reply(update, "/other/yt-tags-generater", {"q": q}, "YouTube Tags Generator")


async def cmd_tgreport(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) < 2:
        return await update.message.reply_text("Usage: <code>/tgreport &lt;target&gt; &lt;reason&gt;</code>", parse_mode="HTML")
    target = context.args[0]
    reason = " ".join(context.args[1:])
    await call_api_and_reply(update, "/other/telegram/report", {"target": target, "reason": reason}, "Telegram Report")


# ==========================================
# 📚 10. BOOK & WISHES COMMANDS
# ==========================================
async def cmd_novels(update: Update, context: ContextTypes.DEFAULT_TYPE):
    limit = context.args[0] if context.args else "5"
    await call_api_and_reply(update, "/book/wishes/novel", {"limit": limit}, "Sinhala Novels")


async def cmd_wishdetails(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        return await update.message.reply_text("Usage: <code>/wishdetails &lt;url&gt;</code>", parse_mode="HTML")
    await call_api_and_reply(update, "/book/wishes/details", {"url": context.args[0]}, "Wishes Details")


async def cmd_books(update: Update, context: ContextTypes.DEFAULT_TYPE):
    limit = context.args[0] if context.args else "5"
    await call_api_and_reply(update, "/book/wishes/book", {"limit": limit}, "Sinhala Books")


# ==========================================
# 🔄 11. CONVERT COMMANDS
# ==========================================
async def cmd_ss(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        return await update.message.reply_text("Usage: <code>/ss &lt;url&gt;</code>", parse_mode="HTML")
    await call_api_and_reply(update, "/convert/website-screenshot", {"url": context.args[0]}, "Website Screenshot")


async def cmd_web2zip(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        return await update.message.reply_text("Usage: <code>/web2zip &lt;url&gt;</code>", parse_mode="HTML")
    await call_api_and_reply(update, "/convert/web2zip/dl", {"url": context.args[0]}, "Web to ZIP")


async def cmd_qr(update: Update, context: ContextTypes.DEFAULT_TYPE):
    data = " ".join(context.args)
    if not data:
        return await update.message.reply_text("Usage: <code>/qr &lt;text&gt;</code>", parse_mode="HTML")
    await call_api_and_reply(update, "/convert/qr/dl", {"data": data, "size": "300"}, "QR Code")


async def cmd_shorturl(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        return await update.message.reply_text("Usage: <code>/shorturl &lt;url&gt;</code>", parse_mode="HTML")
    await call_api_and_reply(update, "/convert/shorturl/dl", {"url": context.args[0]}, "Short URL")


# ==========================================
# 🎲 12. RANDOM COMMANDS
# ==========================================
async def cmd_wikprompt(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await call_api_and_reply(update, "/random/wikprompt/random", {}, "Random Wiki Prompt")


# ==========================================
# 🚀 MAIN
# ==========================================
if __name__ == "__main__":
    app = ApplicationBuilder().token(BOT_TOKEN).build()

    # Group Management & Menu
    app.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, welcome_member))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND & filters.ChatType.GROUPS, handle_hy))
    app.add_handler(CommandHandler("start", start_private))
    app.add_handler(CommandHandler(["menu", "help"], show_menu))
    app.add_handler(CallbackQueryHandler(role_callback, pattern="^role_"))
    app.add_handler(CallbackQueryHandler(menu_callback, pattern="^menu_"))

    # Upload
    app.add_handler(CommandHandler("imgbb", cmd_imgbb))
    app.add_handler(CommandHandler("0x0", cmd_0x0))
    app.add_handler(CommandHandler("catbox", cmd_catbox))
    app.add_handler(CommandHandler("fileio", cmd_fileio))

    # Download
    app.add_handler(CommandHandler("ig", cmd_ig))
    app.add_handler(CommandHandler("ttimg", cmd_ttimg))
    app.add_handler(CommandHandler("gdrive", cmd_gdrive))

    # AI
    app.add_handler(CommandHandler("grok", cmd_grok))
    app.add_handler(CommandHandler("blackbox", cmd_blackbox))
    app.add_handler(CommandHandler("deepchat", cmd_deepchat))
    app.add_handler(CommandHandler("aidetect", cmd_aidetect))
    app.add_handler(CommandHandler("aivoice", cmd_aivoice))
    app.add_handler(CommandHandler("logogen", cmd_logogen))

    # Search
    app.add_handler(CommandHandler("bilibili", cmd_bilibili))
    app.add_handler(CommandHandler("bilishort", cmd_bilishort))

    # Movie
    app.add_handler(CommandHandler("baiscope", cmd_baiscope))
    app.add_handler(CommandHandler("sinhalasub", cmd_sinhalasub))
    app.add_handler(CommandHandler("hoopla", cmd_hoopla))

    # News
    app.add_handler(CommandHandler("deranacat", cmd_deranacat))
    app.add_handler(CommandHandler("derana", cmd_derana))
    app.add_handler(CommandHandler("divaina", cmd_divaina))

    # Other
    app.add_handler(CommandHandler("livescore", cmd_livescore))
    app.add_handler(CommandHandler("goal", cmd_goal))
    app.add_handler(CommandHandler("ffcalc", cmd_ffcalc))
    app.add_handler(CommandHandler("yttags", cmd_yttags))
    app.add_handler(CommandHandler("tgreport", cmd_tgreport))

    # Book & Wishes
    app.add_handler(CommandHandler("novels", cmd_novels))
    app.add_handler(CommandHandler("wishdetails", cmd_wishdetails))
    app.add_handler(CommandHandler("books", cmd_books))

    # Convert
    app.add_handler(CommandHandler("ss", cmd_ss))
    app.add_handler(CommandHandler("web2zip", cmd_web2zip))
    app.add_handler(CommandHandler("qr", cmd_qr))
    app.add_handler(CommandHandler("shorturl", cmd_shorturl))

    # Random
    app.add_handler(CommandHandler("wikprompt", cmd_wikprompt))

    print("VEXBOT All-Tool Bot is running...")
    app.run_polling()
