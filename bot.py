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
BOT_TOKEN = "9297353546:AAEVnegnsT0PtGBJO4GkXP6GBorvKf12fy4"  # 👈 @BotFather ගෙන් ගත්ත BOT TOKEN එක දාන්න
BOT_USERNAME = "vexgorupmd_bot"    # 👈 @ නැතුව Bot Username එක දාන්න
BOT_BANNER = "https://pomf2.lain.la/f/mskztoha.jpg"

SUPUN_API_KEY = "supun_804610930b9bf51b1bac544c42f92fa9"
BASE_URL = "https://supunofc.site/api"
CUKI_API_KEY = "cuki-x"


# ==========================================
# 🛠️ SMART API PARSER (JSON කෝඩ් නැතුව ලස්සනට පෙන්නයි)
# ==========================================
def clean_dict_to_text(d, indent=0):
    """JSON dict එකක් කියවන්න ලේසි සාමාන්‍ය Telegram text එකක් බවට පත් කරයි."""
    lines = []
    skip_keys = {"creator", "success", "status", "fallback", "usage", "cost_details", "prompt_tokens_details", "completion_tokens_details", "base64_sample", "supertonic_ai_weights"}
    prefix = "  " * indent
    if isinstance(d, dict):
        for k, v in d.items():
            if k in skip_keys or v is None or v == "" or v == []:
                continue
            label = str(k).replace("_", " ").title()
            if isinstance(v, (str, int, float, bool)):
                val_str = str(v)
                if len(val_str) > 600:
                    val_str = val_str[:600] + "..."
                lines.append(f"{prefix}• <b>{html.escape(label)}:</b> {html.escape(val_str)}")
            elif isinstance(v, dict):
                sub = clean_dict_to_text(v, indent + 1)
                if sub:
                    lines.append(f"{prefix}<b>▸ {html.escape(label)}:</b>\n{sub}")
            elif isinstance(v, list):
                if len(v) == 0:
                    continue
                if all(isinstance(x, (str, int, float)) for x in v):
                    joined = ", ".join(str(x) for x in v[:20])
                    lines.append(f"{prefix}• <b>{html.escape(label)}:</b> {html.escape(joined)}")
                else:
                    lines.append(f"{prefix}<b>▸ {html.escape(label)}:</b>")
                    for idx, item in enumerate(v[:10], 1):
                        if isinstance(item, dict):
                            t = item.get("title") or item.get("name") or item.get("headline") or item.get("text") or item.get("word") or ""
                            u = item.get("url") or item.get("link") or item.get("download_url") or item.get("dl_url") or ""
                            if t:
                                line = f"{prefix}  <b>{idx}.</b> {html.escape(str(t)[:120])}"
                                if u:
                                    line += f"\n{prefix}     🔗 {html.escape(str(u))}"
                                lines.append(line)
                            else:
                                sub = clean_dict_to_text(item, indent + 1)
                                if sub:
                                    lines.append(f"{prefix}  <b>{idx}.</b>\n{sub}")
    elif isinstance(d, list):
        for idx, item in enumerate(d[:12], 1):
            if isinstance(item, dict):
                t = item.get("title") or item.get("name") or item.get("headline") or item.get("text") or ""
                u = item.get("url") or item.get("link") or item.get("download_url") or ""
                if t:
                    line = f"<b>{idx}.</b> {html.escape(str(t)[:120])}"
                    if u:
                        line += f"\n   🔗 {html.escape(str(u))}"
                    lines.append(line)
                else:
                    lines.append(f"<b>{idx}.</b>\n{clean_dict_to_text(item, indent + 1)}")
            else:
                lines.append(f"• {html.escape(str(item)[:200])}")
    return "\n".join(lines)


def find_media_url(obj):
    if isinstance(obj, str) and obj.startswith("http"):
        return obj
    if isinstance(obj, dict):
        for k in ["url", "download_url", "dl_url", "image_url", "imageUrl", "image", "img", "thumbnail", "thumb", "video", "short_url", "shortUrl", "link", "result", "data"]:
            if k in obj:
                found = find_media_url(obj[k])
                if found:
                    return found
    if isinstance(obj, list) and obj:
        return find_media_url(obj[0])
    return None


async def call_api_and_reply(update: Update, path: str, params: dict = None, title: str = "Result", method="GET", files=None, mode="auto"):
    """
    mode:
      - 'auto' : smart detection
      - 'text' : AI / Study text replies
      - 'audio': audio/stream_url
      - 'image': photo replies
      - 'media': video/photo/link replies
      - 'info' : clean key-value card (stalker, finance, economy, news, etc.)
    """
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

        # Direct Binary Responses
        if "audio/" in content_type:
            bio = io.BytesIO(resp.content)
            bio.name = "audio.mp3"
            await update.message.reply_audio(audio=bio, title=title, caption=f"🔊 <b>{html.escape(title)}</b>", parse_mode="HTML")
            await msg.delete()
            return

        if "image/" in content_type:
            bio = io.BytesIO(resp.content)
            bio.name = "image.png"
            await update.message.reply_photo(photo=bio, caption=f"🖼 <b>{html.escape(title)}</b>", parse_mode="HTML")
            await msg.delete()
            return

        if "application/zip" in content_type or "octet-stream" in content_type:
            bio = io.BytesIO(resp.content)
            bio.name = "file.zip"
            await update.message.reply_document(document=bio, caption=f"📦 <b>{html.escape(title)}</b>", parse_mode="HTML")
            await msg.delete()
            return

        # Parse JSON
        try:
            data = resp.json()
        except ValueError:
            text = resp.text[:3500]
            await msg.edit_text(f"✅ <b>{html.escape(title)}</b>\n\n{html.escape(text)}", parse_mode="HTML")
            return

        # 1. Audio Mode (ai-voice / migii stream)
        if mode == "audio" and isinstance(data, dict):
            audio_obj = data.get("audio") or (data.get("result", {}).get("audio") if isinstance(data.get("result"), dict) else None)
            stream_url = audio_obj.get("stream_url") if isinstance(audio_obj, dict) else find_media_url(data.get("result") or data)
            if stream_url:
                try:
                    a_resp = requests.get(stream_url, timeout=30)
                    bio = io.BytesIO(a_resp.content)
                    bio.name = "voice.mp3"
                    await update.message.reply_audio(audio=bio, title=title, caption=f"🔊 <b>{html.escape(title)}</b>", parse_mode="HTML")
                    await msg.delete()
                    return
                except Exception:
                    await msg.edit_text(f"🔊 <b>{html.escape(title)}</b>\n\n🔗 {html.escape(stream_url)}", parse_mode="HTML")
                    return

        # 2. Text / AI / Study Mode
        if mode == "text" and isinstance(data, dict):
            ai_text = None
            res = data.get("result")
            if isinstance(res, dict):
                for k in ["text", "response", "answer", "letter", "content", "output", "message", "solution"]:
                    if isinstance(res.get(k), str) and res.get(k).strip():
                        ai_text = res[k]
                        break
            elif isinstance(res, str):
                ai_text = res
            if not ai_text:
                for k in ["text", "response", "answer", "letter", "content", "output", "message", "data"]:
                    if isinstance(data.get(k), str) and data.get(k).strip():
                        ai_text = data[k]
                        break
            if ai_text:
                await msg.edit_text(f"🤖 <b>{html.escape(title)}</b>\n\n{html.escape(ai_text)[:3900]}", parse_mode="HTML")
                return

        # 3. Image Mode (prompt-to-image, logo-gen, yt-thumb, img-process, screenshot, qr)
        if mode == "image" and isinstance(data, dict):
            img_url = find_media_url(data.get("result") or data.get("data") or data)
            if img_url:
                try:
                    await update.message.reply_photo(photo=img_url, caption=f"🖼 <b>{html.escape(title)}</b>", parse_mode="HTML")
                    await msg.delete()
                    return
                except Exception:
                    await msg.edit_text(f"🖼 <b>{html.escape(title)}</b>\n\n🔗 {html.escape(img_url)}", parse_mode="HTML")
                    return

        # 4. Media / Downloader / Upload Mode
        if mode == "media" and isinstance(data, dict):
            media_url = find_media_url(data.get("result") or data.get("data") or data)
            if media_url:
                low = media_url.lower()
                if any(ext in low for ext in [".jpg", ".jpeg", ".png", ".webp"]):
                    try:
                        await update.message.reply_photo(photo=media_url, caption=f"✅ <b>{html.escape(title)}</b>\n🔗 {html.escape(media_url)}", parse_mode="HTML")
                        await msg.delete()
                        return
                    except Exception:
                        pass
                if ".mp4" in low:
                    try:
                        await update.message.reply_video(video=media_url, caption=f"✅ <b>{html.escape(title)}</b>\n🔗 {html.escape(media_url)}", parse_mode="HTML")
                        await msg.delete()
                        return
                    except Exception:
                        pass
                await msg.edit_text(f"✅ <b>{html.escape(title)}</b>\n\n🔗 {html.escape(media_url)}", parse_mode="HTML")
                return

        # 5. Clean Human-Readable Output for Everything Else
        payload = data.get("result") if isinstance(data, dict) and data.get("result") is not None else (
            data.get("data") if isinstance(data, dict) and data.get("data") is not None else data
        )
        formatted = clean_dict_to_text(payload)
        if not formatted.strip():
            formatted = html.escape(str(payload)[:3500])
        await msg.edit_text(f"✅ <b>{html.escape(title)}</b>\n\n{formatted[:3900]}", parse_mode="HTML")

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
        try:
            photos = await context.bot.get_user_profile_photos(user_id, limit=1)
            photo_to_send = photos.photos[0][-1].file_id if photos.total_count > 0 else BOT_BANNER
            await update.message.reply_photo(photo=photo_to_send, caption=caption, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(keyboard))
        except Exception as e:
            logging.error(f"Welcome error: {e}")
            await update.message.reply_text(caption, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(keyboard))


async def handle_hy(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message and update.message.text:
        if update.message.text.strip().lower() in ["hy", "hi", "hey"]:
            chat_name = html.escape(update.effective_chat.title or "our group")
            user_name = html.escape(update.effective_user.first_name)
            await update.message.reply_text(
                f"Hey <b>{user_name}</b>! 👋✨\nWelcome to <b>{chat_name}</b>! Use /menu to explore all my tools! 🚀",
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
            caption=f"Hello <b>{user_name}</b>! 👋\n\nWelcome to <b>VEXBOT All-Tool & Group Manager</b>!\n<b>What kind of person are you?</b>",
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
        await query.edit_message_caption(caption=f"{response}\n\nYour profile has been noted! ✅", parse_mode="HTML", reply_markup=InlineKeyboardMarkup(keyboard))
    else:
        await query.edit_message_text(text=f"{response}\n\nYour profile has been noted! ✅", parse_mode="HTML", reply_markup=InlineKeyboardMarkup(keyboard))


# ==========================================
# 📋 2. MENU SYSTEM (ALL CATEGORIES)
# ==========================================
MENU_TEXT = {
    "menu_home": "🛠 <b>VEXBOT ALL-TOOL MENU</b>\n\nSelect a category below:",
    "menu_ai": (
        "🤖 <b>AI TOOLS</b>\n\n"
        "• <code>/wormgpt &lt;prompt&gt;</code> - WormGPT AI\n"
        "• <code>/grok &lt;prompt&gt;</code> - Grok AI\n"
        "• <code>/blackbox &lt;prompt&gt;</code> - Blackbox AI\n"
        "• <code>/deepchat &lt;prompt&gt;</code> - Deep Chat AI\n"
        "• <code>/mistral &lt;prompt&gt;</code> - Mistral AI\n"
        "• <code>/llama &lt;prompt&gt;</code> - Llama AI\n"
        "• <code>/chatai &lt;model&gt; &lt;prompt&gt;</code> - ChatAI (e.g. gpt)\n"
        "• <code>/imgai &lt;prompt&gt;</code> - Prompt to Image\n"
        "• <code>/letter &lt;prompt&gt;</code> - Letter Generator\n"
        "• <code>/aidetect &lt;image_url&gt;</code> - DeepAI Image Detect\n"
        "• <code>/aivoice &lt;text&gt;</code> - Sinhala AI Voice\n"
        "• <code>/logogen &lt;text&gt;|&lt;keywords&gt;|&lt;prompt&gt;</code> - Logo Gen"
    ),
    "menu_stalk": (
        "🕵️ <b>STALKER TOOLS</b>\n\n"
        "• <code>/ytstalk &lt;username&gt;</code> - YouTube Stalk\n"
        "• <code>/threads &lt;username&gt;</code> - Threads Stalk\n"
        "• <code>/ttstalk &lt;username&gt;</code> - TikTok Stalk\n"
        "• <code>/ghstalk &lt;username&gt;</code> - GitHub Stalk\n"
        "• <code>/roblox &lt;username&gt;</code> - Roblox Stalk\n"
        "• <code>/ffstalk &lt;id&gt;</code> - Free Fire Stalk\n"
        "• <code>/tgstalk &lt;username&gt;</code> - Telegram Stalk\n"
        "• <code>/wagroup &lt;url&gt;</code> - WhatsApp Group Info\n"
        "• <code>/wacontact &lt;url&gt;</code> - WhatsApp Contact\n"
        "• <code>/wachannel &lt;url&gt;</code> - WhatsApp Channel"
    ),
    "menu_anime": (
        "🎌 <b>ANIME & CARTOON</b>\n\n"
        "• <code>/animesl &lt;query&gt;</code> - Search AnimeSL\n"
        "• <code>/animeslhome</code> - AnimeSL Home\n"
        "• <code>/anime1home</code> - Anime1 Home\n"
        "• <code>/anime1cat [page]</code> - Anime1 Catalog\n"
        "• <code>/subcat &lt;query&gt;</code> - SubtitleCat Search\n"
        "• <code>/subcatdl &lt;url&gt;</code> - SubtitleCat Details\n"
        "• <code>/cartoon &lt;query&gt;</code> - SinhalaCartoons Search\n"
        "• <code>/cartoondl &lt;url&gt;</code> - SinhalaCartoons DL\n"
        "• <code>/cartooncat [slug] [page]</code> - Cartoon Category"
    ),
    "menu_papers": (
        "📝 <b>PAST PAPERS</b>\n\n"
        "• <code>/pplk &lt;query&gt;</code> - PastPapers.lk Search\n"
        "• <code>/pplkdl &lt;url&gt;</code> - PastPapers.lk Details\n"
        "• <code>/pp &lt;query&gt;</code> - PastPapers.wiki Search\n"
        "• <code>/ppdl &lt;url&gt;</code> - PastPapers.wiki DL\n"
        "• <code>/migii &lt;query&gt;</code> - Migii Search\n"
        "• <code>/migiistream &lt;url&gt;</code> - Migii Stream"
    ),
    "menu_study": (
        "🎓 <b>STUDY TOOLS</b>\n\n"
        "• <code>/maths &lt;prompt&gt;</code> - Maths AI Ask\n"
        "• <code>/solve &lt;expr&gt;</code> - Maths Solve\n"
        "• <code>/history &lt;prompt&gt;</code> - History AI Ask\n"
        "• <code>/today</code> - This Day in History\n"
        "• <code>/synonym &lt;word&gt;</code> - English Synonyms"
    ),
    "menu_finance": (
        "💰 <b>FINANCE & ECONOMY</b>\n\n"
        "• <code>/quote &lt;symbol&gt;</code> - Stock Quote (e.g. AAPL:NASDAQ)\n"
        "• <code>/currency &lt;base&gt; &lt;quote&gt;</code> - Currency Rate\n"
        "• <code>/forex</code> - Forex Rates\n"
        "• <code>/economy</code> - Economy Overview"
    ),
    "menu_img": (
        "🖼 <b>IMAGE TOOLS</b>\n\n"
        "• <code>/imgextract &lt;url&gt;</code> - Extract Images from URL\n"
        "• <code>/ytthumb &lt;yt_url&gt;</code> - YouTube Thumbnail\n"
        "• <code>/imgproc &lt;op&gt; &lt;url&gt;</code> - Process Image (e.g. grayscale)"
    ),
    "menu_upload": (
        "☁️ <b>UPLOAD TOOLS</b>\n\n"
        "• <code>/imgbb &lt;url&gt;</code> - ImgBB Upload\n"
        "• <code>/0x0 &lt;url&gt;</code> - 0x0.st Upload\n"
        "• <code>/catbox &lt;url&gt;</code> - Catbox Upload\n"
        "• <code>/fileio &lt;url&gt;</code> - File.io Upload"
    ),
    "menu_dl": (
        "📥 <b>DOWNLOAD TOOLS</b>\n\n"
        "• <code>/ig &lt;url&gt;</code> - Instagram DL\n"
        "• <code>/ttimg &lt;url&gt;</code> - TikTok Image DL\n"
        "• <code>/gdrive &lt;url&gt;</code> - Google Drive DL"
    ),
    "menu_search": (
        "🔍 <b>SEARCH & MOVIE</b>\n\n"
        "• <code>/bilibili &lt;q&gt;</code> - Bilibili Search\n"
        "• <code>/bilishort &lt;q&gt;</code> - Bilibili Shorts\n"
        "• <code>/baiscope &lt;url&gt;</code> - Baiscope DL\n"
        "• <code>/sinhalasub [pages]</code> - SinhalaSub TV\n"
        "• <code>/hoopla &lt;q&gt;</code> - HooplaDigital"
    ),
    "menu_news": (
        "📰 <b>NEWS & BOOKS</b>\n\n"
        "• <code>/deranacat [slug]</code> - Ada Derana Category\n"
        "• <code>/derana &lt;id&gt;</code> - Ada Derana Article\n"
        "• <code>/divaina</code> - Divaina News\n"
        "• <code>/novels [limit]</code> - Sinhala Novels\n"
        "• <code>/wishdetails &lt;url&gt;</code> - Wishes Details\n"
        "• <code>/books [limit]</code> - Sinhala Books"
    ),
    "menu_convert": (
        "🔄 <b>CONVERT & OTHER</b>\n\n"
        "• <code>/ss &lt;url&gt;</code> - Website Screenshot\n"
        "• <code>/web2zip &lt;url&gt;</code> - Web to ZIP\n"
        "• <code>/qr &lt;text&gt;</code> - QR Code\n"
        "• <code>/shorturl &lt;url&gt;</code> - Short URL\n"
        "• <code>/livescore [status]</code> - Goal Live Score\n"
        "• <code>/goal &lt;url&gt;</code> - Match Details\n"
        "• <code>/ffcalc &lt;amount&gt;</code> - FF Calculator\n"
        "• <code>/yttags &lt;query&gt;</code> - YT Tags Gen\n"
        "• <code>/tgreport &lt;target&gt; &lt;reason&gt;</code> - TG Report\n"
        "• <code>/wikprompt</code> - Random Wiki Prompt"
    )
}


def get_menu_keyboard(current="menu_home"):
    if current == "menu_home":
        return InlineKeyboardMarkup([
            [InlineKeyboardButton("🤖 AI Tools", callback_data="menu_ai"),
             InlineKeyboardButton("🕵️ Stalker", callback_data="menu_stalk")],
            [InlineKeyboardButton("🎌 Anime/Cartoon", callback_data="menu_anime"),
             InlineKeyboardButton("📝 Past Papers", callback_data="menu_papers")],
            [InlineKeyboardButton("🎓 Study", callback_data="menu_study"),
             InlineKeyboardButton("💰 Finance", callback_data="menu_finance")],
            [InlineKeyboardButton("🖼 Image Tools", callback_data="menu_img"),
             InlineKeyboardButton("☁️ Upload", callback_data="menu_upload")],
            [InlineKeyboardButton("📥 Download", callback_data="menu_dl"),
             InlineKeyboardButton("🔍 Search/Movie", callback_data="menu_search")],
            [InlineKeyboardButton("📰 News/Books", callback_data="menu_news"),
             InlineKeyboardButton("🔄 Convert/Other", callback_data="menu_convert")]
        ])
    return InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Back to Menu", callback_data="menu_home")]])


async def show_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_photo(photo=BOT_BANNER, caption=MENU_TEXT["menu_home"], parse_mode="HTML", reply_markup=get_menu_keyboard("menu_home"))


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
async def cmd_imgbb(u, c): await call_api_and_reply(u, "/upload/imgbb/upload", {"url": c.args[0]}, "ImgBB Upload", mode="media") if c.args else await u.message.reply_text("Usage: /imgbb <url>")
async def cmd_0x0(u, c): await call_api_and_reply(u, "/upload/0x0/upload", {"url": c.args[0]}, "0x0 Upload", mode="media") if c.args else await u.message.reply_text("Usage: /0x0 <url>")
async def cmd_fileio(u, c): await call_api_and_reply(u, "/upload/fileio/upload", {"url": c.args[0]}, "File.io Upload", mode="media") if c.args else await u.message.reply_text("Usage: /fileio <url>")
async def cmd_catbox(u, c):
    if u.message.reply_to_message:
        rep = u.message.reply_to_message
        tg_file = await rep.photo[-1].get_file() if rep.photo else (await rep.document.get_file() if rep.document else None)
        if tg_file:
            buf = io.BytesIO()
            await tg_file.download_to_memory(buf)
            buf.seek(0)
            fname = rep.document.file_name if rep.document else "media.jpg"
            return await call_api_and_reply(u, "/upload/catbox/upload", {}, "Catbox Upload", method="POST", files={"file": (fname, buf)}, mode="media")
    if not c.args:
        return await u.message.reply_text("Usage: /catbox <url> or reply to a photo/file")
    await call_api_and_reply(u, "/upload/catbox/upload", {"url": c.args[0]}, "Catbox Upload", method="POST", mode="media")


# ==========================================
# 📥 4. DOWNLOAD COMMANDS
# ==========================================
async def cmd_ig(u, c): await call_api_and_reply(u, "/download/instagram/dl", {"url": c.args[0]}, "Instagram DL", mode="media") if c.args else await u.message.reply_text("Usage: /ig <url>")
async def cmd_ttimg(u, c): await call_api_and_reply(u, "/download/tt-img/dl", {"url": c.args[0]}, "TikTok Image DL", mode="media") if c.args else await u.message.reply_text("Usage: /ttimg <url>")
async def cmd_gdrive(u, c): await call_api_and_reply(u, "/download/gdrive/dl", {"url": c.args[0]}, "Google Drive DL", mode="media") if c.args else await u.message.reply_text("Usage: /gdrive <url>")


# ==========================================
# 🤖 5. AI COMMANDS
# ==========================================
async def cmd_wormgpt(update: Update, context: ContextTypes.DEFAULT_TYPE):
    prompt = " ".join(context.args)
    if not prompt:
        return await update.message.reply_text(
            "🐛 <b>WormGPT</b>\n\nUsage: <code>/wormgpt &lt;your question&gt;</code>",
            parse_mode="HTML"
        )
    msg = await update.message.reply_text("🕕 <i>WormGPT is thinking...</i>", parse_mode="HTML")
    try:
        resp = requests.get(
            "https://api.cuki.biz.id/api/ai/wormgpt",
            params={"apikey": CUKI_API_KEY, "question": prompt},
            timeout=30
        )
        data = resp.json()
        if not data.get("status") or not data.get("data", {}).get("response"):
            raise ValueError("API එකෙන් response එකක් ආවේ නැහැ (key එකේ limit ඉවර වෙලා වෙන්න පුළුවන්).")
        
        reply_text = data["data"]["response"]
        await msg.edit_text(f"🐛 <b>WormGPT</b>\n\n{html.escape(reply_text)[:3900]}", parse_mode="HTML")
    except Exception as e:
        await msg.edit_text(f"❌ <b>WormGPT Error:</b> <code>{html.escape(str(e))}</code>", parse_mode="HTML")

async def cmd_grok(u, c): await call_api_and_reply(u, "/ai/grok", {"prompt": " ".join(c.args)}, "Grok AI", mode="text") if c.args else await u.message.reply_text("Usage: /grok <prompt>")
async def cmd_blackbox(u, c): await call_api_and_reply(u, "/ai/blackbox", {"prompt": " ".join(c.args)}, "Blackbox AI", mode="text") if c.args else await u.message.reply_text("Usage: /blackbox <prompt>")
async def cmd_deepchat(u, c): await call_api_and_reply(u, "/ai/deep-chat", {"prompt": " ".join(c.args)}, "Deep Chat AI", mode="text") if c.args else await u.message.reply_text("Usage: /deepchat <prompt>")
async def cmd_mistral(u, c): await call_api_and_reply(u, "/ai/mistral", {"prompt": " ".join(c.args)}, "Mistral AI", mode="text") if c.args else await u.message.reply_text("Usage: /mistral <prompt>")
async def cmd_llama(u, c): await call_api_and_reply(u, "/ai/llama", {"prompt": " ".join(c.args)}, "Llama AI", mode="text") if c.args else await u.message.reply_text("Usage: /llama <prompt>")
async def cmd_chatai(u, c):
    if len(c.args) < 2: return await u.message.reply_text("Usage: /chatai <model> <prompt>\nExample: /chatai gpt Hi")
    await call_api_and_reply(u, "/ai/chatai/ask", {"model": c.args[0], "prompt": " ".join(c.args[1:])}, f"ChatAI ({c.args[0]})", mode="text")
async def cmd_imgai(u, c): await call_api_and_reply(u, "/ai/prompt-to-imag", {"prompt": " ".join(c.args)}, "AI Image Generator", mode="image") if c.args else await u.message.reply_text("Usage: /imgai <prompt>")
async def cmd_letter(u, c): await call_api_and_reply(u, "/ai/letter-generator", {"prompt": " ".join(c.args), "type": "leave", "tone": "formal"}, "Letter Generator", mode="text") if c.args else await u.message.reply_text("Usage: /letter <prompt>")
async def cmd_aidetect(u, c): await call_api_and_reply(u, "/ai/deepai/detect", {"url": c.args[0]}, "DeepAI Detect", mode="info") if c.args else await u.message.reply_text("Usage: /aidetect <image_url>")
async def cmd_aivoice(u, c): await call_api_and_reply(u, "/ai/ai-voice", {"text": " ".join(c.args), "lang": "si", "voiceId": "F1"}, "AI Voice (Sinhala)", mode="audio") if c.args else await u.message.reply_text("Usage: /aivoice <text>")
async def cmd_logogen(u, c):
    raw = " ".join(c.args)
    if "|" not in raw: return await u.message.reply_text("Usage: /logogen text | keywords | prompt")
    parts = [p.strip() for p in raw.split("|")]
    await call_api_and_reply(u, "/ai/logo-gen", {"text": parts[0], "keywords": parts[1] if len(parts) > 1 else "anime", "prompt": parts[2] if len(parts) > 2 else parts[0]}, "AI Logo Generator", mode="image")


# ==========================================
# 🕵️ 6. STALKER COMMANDS
# ==========================================
async def cmd_ytstalk(u, c): await call_api_and_reply(u, "/stalker/youtube/stalk", {"username": c.args[0]}, "YouTube Stalk", mode="info") if c.args else await u.message.reply_text("Usage: /ytstalk <username>")
async def cmd_threads(u, c): await call_api_and_reply(u, "/stalker/threads/stalk", {"username": c.args[0]}, "Threads Stalk", mode="info") if c.args else await u.message.reply_text("Usage: /threads <username>")
async def cmd_ttstalk(u, c): await call_api_and_reply(u, "/stalker/tiktok/stalk", {"username": c.args[0]}, "TikTok Stalk", mode="info") if c.args else await u.message.reply_text("Usage: /ttstalk <username>")
async def cmd_ghstalk(u, c): await call_api_and_reply(u, "/stalker/github/stalker", {"username": c.args[0]}, "GitHub Stalk", mode="info") if c.args else await u.message.reply_text("Usage: /ghstalk <username>")
async def cmd_roblox(u, c): await call_api_and_reply(u, "/stalker/roblox-stalk", {"username": c.args[0]}, "Roblox Stalk", mode="info") if c.args else await u.message.reply_text("Usage: /roblox <username>")
async def cmd_ffstalk(u, c): await call_api_and_reply(u, "/stalker/ff-stalk", {"id": c.args[0]}, "Free Fire Stalk", mode="info") if c.args else await u.message.reply_text("Usage: /ffstalk <id>")
async def cmd_tgstalk(u, c): await call_api_and_reply(u, "/stalker/telegram/stalk", {"username": c.args[0]}, "Telegram Stalk", mode="info") if c.args else await u.message.reply_text("Usage: /tgstalk <@username>")
async def cmd_wagroup(u, c): await call_api_and_reply(u, "/stalker/wa/group", {"url": c.args[0]}, "WhatsApp Group Info", mode="info") if c.args else await u.message.reply_text("Usage: /wagroup <url>")
async def cmd_wacontact(u, c): await call_api_and_reply(u, "/stalker/wa/contact", {"url": c.args[0]}, "WhatsApp Contact", mode="info") if c.args else await u.message.reply_text("Usage: /wacontact <url>")
async def cmd_wachannel(u, c): await call_api_and_reply(u, "/stalker/wa/channel", {"url": c.args[0]}, "WhatsApp Channel", mode="info") if c.args else await u.message.reply_text("Usage: /wachannel <url>")


# ==========================================
# 🎌 7. ANIME & CARTOON COMMANDS
# ==========================================
async def cmd_animesl(u, c): await call_api_and_reply(u, "/anime/animesl/search", {"q": " ".join(c.args)}, "AnimeSL Search", mode="info") if c.args else await u.message.reply_text("Usage: /animesl <query>")
async def cmd_animeslhome(u, c): await call_api_and_reply(u, "/anime/animesl/home", {}, "AnimeSL Home", mode="info")
async def cmd_anime1home(u, c): await call_api_and_reply(u, "/anime/anime1/home", {}, "Anime1 Home", mode="info")
async def cmd_anime1cat(u, c): await call_api_and_reply(u, "/anime/anime1/catalog", {"page": c.args[0] if c.args else "1", "order": "latest"}, "Anime1 Catalog", mode="info")
async def cmd_subcat(u, c): await call_api_and_reply(u, "/cartoon/subcat/search", {"q": " ".join(c.args)}, "SubtitleCat Search", mode="info") if c.args else await u.message.reply_text("Usage: /subcat <query>")
async def cmd_subcatdl(u, c): await call_api_and_reply(u, "/cartoon/subcat/details", {"url": c.args[0]}, "SubtitleCat Details", mode="info") if c.args else await u.message.reply_text("Usage: /subcatdl <url>")
async def cmd_cartoon(u, c): await call_api_and_reply(u, "/cartoon/sinhalacartoons/search", {"q": " ".join(c.args)}, "SinhalaCartoons Search", mode="info") if c.args else await u.message.reply_text("Usage: /cartoon <query>")
async def cmd_cartoondl(u, c): await call_api_and_reply(u, "/cartoon/sinhalacartoons/dl", {"url": c.args[0]}, "SinhalaCartoons DL", mode="media") if c.args else await u.message.reply_text("Usage: /cartoondl <url>")
async def cmd_cartooncat(u, c): await call_api_and_reply(u, "/cartoon/sinhalacartoons/category", {"slug": c.args[0] if c.args else "cartoon-movies", "page": c.args[1] if len(c.args) > 1 else "1"}, "Cartoon Category", mode="info")


# ==========================================
# 📝 8. PAST PAPERS COMMANDS
# ==========================================
async def cmd_pplk(u, c): await call_api_and_reply(u, "/pastpapers/pastpapers-lk/search", {"q": " ".join(c.args)}, "PastPapers.lk Search", mode="info") if c.args else await u.message.reply_text("Usage: /pplk <query>")
async def cmd_pplkdl(u, c): await call_api_and_reply(u, "/pastpapers/pastpapers-lk/details", {"url": c.args[0]}, "PastPapers.lk Details", mode="info") if c.args else await u.message.reply_text("Usage: /pplkdl <url>")
async def cmd_pp(u, c): await call_api_and_reply(u, "/pastpapers/pastpapers/search", {"q": " ".join(c.args)}, "PastPapers Search", mode="info") if c.args else await u.message.reply_text("Usage: /pp <query>")
async def cmd_ppdl(u, c): await call_api_and_reply(u, "/pastpapers/pastpapers/dl", {"url": c.args[0]}, "PastPapers DL", mode="media") if c.args else await u.message.reply_text("Usage: /ppdl <url>")
async def cmd_migii(u, c): await call_api_and_reply(u, "/pastpapers/migii/search", {"q": " ".join(c.args)}, "Migii Search", mode="info") if c.args else await u.message.reply_text("Usage: /migii <query>")
async def cmd_migiistream(u, c): await call_api_and_reply(u, "/pastpapers/migii/stream", {"url": c.args[0]}, "Migii Stream", mode="audio") if c.args else await u.message.reply_text("Usage: /migiistream <url>")


# ==========================================
# 🎓 9. STUDY TOOLS
# ==========================================
async def cmd_maths(u, c): await call_api_and_reply(u, "/study/maths/ask", {"prompt": " ".join(c.args)}, "Maths AI", mode="text") if c.args else await u.message.reply_text("Usage: /maths <prompt>")
async def cmd_solve(u, c): await call_api_and_reply(u, "/study/maths/solve", {"expr": " ".join(c.args)}, "Maths Solve", mode="text") if c.args else await u.message.reply_text("Usage: /solve <expression>")
async def cmd_history(u, c): await call_api_and_reply(u, "/study/history/ask", {"prompt": " ".join(c.args)}, "History AI", mode="text") if c.args else await u.message.reply_text("Usage: /history <prompt>")
async def cmd_today(u, c): await call_api_and_reply(u, "/study/history/today", {}, "This Day in History", mode="info")
async def cmd_synonym(u, c): await call_api_and_reply(u, "/study/english/synonyms", {"word": c.args[0]}, "English Synonyms", mode="info") if c.args else await u.message.reply_text("Usage: /synonym <word>")


# ==========================================
# 💰 10. FINANCE & ECONOMY
# ==========================================
async def cmd_quote(u, c): await call_api_and_reply(u, "/finance/finance/quote", {"symbol": c.args[0]}, "Stock Quote", mode="info") if c.args else await u.message.reply_text("Usage: /quote AAPL:NASDAQ")
async def cmd_currency(u, c):
    if len(c.args) < 2: return await u.message.reply_text("Usage: /currency USD LKR")
    await call_api_and_reply(u, "/finance/finance/currency", {"base": c.args[0], "quote": c.args[1]}, "Currency Rate", mode="info")
async def cmd_forex(u, c): await call_api_and_reply(u, "/economy/economy/forex", {}, "Forex Rates", mode="info")
async def cmd_economy(u, c): await call_api_and_reply(u, "/economy/economy/overview", {}, "Economy Overview", mode="info")


# ==========================================
# 🖼 11. IMAGE TOOLS
# ==========================================
async def cmd_imgextract(u, c): await call_api_and_reply(u, "/img_tool/imagetools/extract", {"url": c.args[0]}, "Extract Images", mode="info") if c.args else await u.message.reply_text("Usage: /imgextract <url>")
async def cmd_ytthumb(u, c): await call_api_and_reply(u, "/img_tool/imagetools/yt-thumb", {"url": c.args[0]}, "YouTube Thumbnail", mode="image") if c.args else await u.message.reply_text("Usage: /ytthumb <youtube_url>")
async def cmd_imgproc(u, c):
    if len(c.args) < 2: return await u.message.reply_text("Usage: /imgproc grayscale <image_url>")
    await call_api_and_reply(u, "/img_tool/imagetools/process", {"op": c.args[0], "url": c.args[1]}, "Image Process", mode="image")


# ==========================================
# 🔍 12. SEARCH / MOVIE / NEWS / BOOKS / CONVERT / OTHER
# ==========================================
async def cmd_bilibili(u, c): await call_api_and_reply(u, "/search/bilibili/search", {"q": " ".join(c.args)}, "Bilibili Search", mode="info") if c.args else await u.message.reply_text("Usage: /bilibili <query>")
async def cmd_bilishort(u, c): await call_api_and_reply(u, "/search/bilibili/short", {"q": " ".join(c.args)}, "Bilibili Shorts", mode="info") if c.args else await u.message.reply_text("Usage: /bilishort <query>")
async def cmd_baiscope(u, c): await call_api_and_reply(u, "/movie/baiscopes/dl", {"url": c.args[0]}, "Baiscope DL", mode="media") if c.args else await u.message.reply_text("Usage: /baiscope <url>")
async def cmd_sinhalasub(u, c): await call_api_and_reply(u, "/movie/sinhalasub/tvshows", {"maxPages": c.args[0] if c.args else "10"}, "SinhalaSub TV Shows", mode="info")
async def cmd_hoopla(u, c): await call_api_and_reply(u, "/movie/search/hoopladigitalmv", {"q": " ".join(c.args) if c.args else "New"}, "HooplaDigital", mode="info")
async def cmd_deranacat(u, c): await call_api_and_reply(u, "/news/adaderana/category", {"slug": c.args[0] if c.args else "hot-news"}, "Ada Derana News", mode="info")
async def cmd_derana(u, c): await call_api_and_reply(u, "/news/adaderana/article", {"id": c.args[0]}, "Ada Derana Article", mode="info") if c.args else await u.message.reply_text("Usage: /derana <id>")
async def cmd_divaina(u, c): await call_api_and_reply(u, "/news/divaina", {}, "Divaina News", mode="info")
async def cmd_novels(u, c): await call_api_and_reply(u, "/book/wishes/novel", {"limit": c.args[0] if c.args else "5"}, "Sinhala Novels", mode="info")
async def cmd_wishdetails(u, c): await call_api_and_reply(u, "/book/wishes/details", {"url": c.args[0]}, "Wishes Details", mode="info") if c.args else await u.message.reply_text("Usage: /wishdetails <url>")
async def cmd_books(u, c): await call_api_and_reply(u, "/book/wishes/book", {"limit": c.args[0] if c.args else "5"}, "Sinhala Books", mode="info")
async def cmd_ss(u, c): await call_api_and_reply(u, "/convert/website-screenshot", {"url": c.args[0]}, "Website Screenshot", mode="image") if c.args else await u.message.reply_text("Usage: /ss <url>")
async def cmd_web2zip(u, c): await call_api_and_reply(u, "/convert/web2zip/dl", {"url": c.args[0]}, "Web to ZIP", mode="media") if c.args else await u.message.reply_text("Usage: /web2zip <url>")
async def cmd_qr(u, c): await call_api_and_reply(u, "/convert/qr/dl", {"data": " ".join(c.args), "size": "300"}, "QR Code", mode="image") if c.args else await u.message.reply_text("Usage: /qr <text>")
async def cmd_shorturl(u, c): await call_api_and_reply(u, "/convert/shorturl/dl", {"url": c.args[0]}, "Short URL", mode="media") if c.args else await u.message.reply_text("Usage: /shorturl <url>")
async def cmd_livescore(u, c): await call_api_and_reply(u, "/other/goal/livescore", {"status": c.args[0] if c.args else "all"}, "Goal Live Score", mode="info")
async def cmd_goal(u, c): await call_api_and_reply(u, "/other/goal/details", {"url": c.args[0]}, "Goal Match Details", mode="info") if c.args else await u.message.reply_text("Usage: /goal <url>")
async def cmd_ffcalc(u, c): await call_api_and_reply(u, "/other/calculator-free-fire", {"q": c.args[0]}, "Free Fire Calculator", mode="info") if c.args else await u.message.reply_text("Usage: /ffcalc <amount>")
async def cmd_yttags(u, c): await call_api_and_reply(u, "/other/yt-tags-generater", {"q": " ".join(c.args)}, "YouTube Tags", mode="info") if c.args else await u.message.reply_text("Usage: /yttags <query>")
async def cmd_tgreport(u, c):
    if len(c.args) < 2: return await u.message.reply_text("Usage: /tgreport <target> <reason>")
    await call_api_and_reply(u, "/other/telegram/report", {"target": c.args[0], "reason": " ".join(c.args[1:])}, "Telegram Report", mode="info")
async def cmd_wikprompt(u, c): await call_api_and_reply(u, "/random/wikprompt/random", {}, "Random Wiki Prompt", mode="info")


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

    # All Commands
    cmds = {
        # Upload
        "imgbb": cmd_imgbb, "0x0": cmd_0x0, "catbox": cmd_catbox, "fileio": cmd_fileio,
        # Download
        "ig": cmd_ig, "ttimg": cmd_ttimg, "gdrive": cmd_gdrive,
        # AI
        "wormgpt": cmd_wormgpt, "worm": cmd_wormgpt,
        "grok": cmd_grok, "blackbox": cmd_blackbox, "deepchat": cmd_deepchat,
        "mistral": cmd_mistral, "llama": cmd_llama, "chatai": cmd_chatai,
        "imgai": cmd_imgai, "letter": cmd_letter, "aidetect": cmd_aidetect,
        "aivoice": cmd_aivoice, "logogen": cmd_logogen,
        # Stalker
        "ytstalk": cmd_ytstalk, "threads": cmd_threads, "ttstalk": cmd_ttstalk,
        "ghstalk": cmd_ghstalk, "roblox": cmd_roblox, "ffstalk": cmd_ffstalk,
        "tgstalk": cmd_tgstalk, "wagroup": cmd_wagroup, "wacontact": cmd_wacontact,
        "wachannel": cmd_wachannel,
        # Anime & Cartoon
        "animesl": cmd_animesl, "animeslhome": cmd_animeslhome,
        "anime1home": cmd_anime1home, "anime1cat": cmd_anime1cat,
        "subcat": cmd_subcat, "subcatdl": cmd_subcatdl,
        "cartoon": cmd_cartoon, "cartoondl": cmd_cartoondl, "cartooncat": cmd_cartooncat,
        # Past Papers
        "pplk": cmd_pplk, "pplkdl": cmd_pplkdl, "pp": cmd_pp, "ppdl": cmd_ppdl,
        "migii": cmd_migii, "migiistream": cmd_migiistream,
        # Study
        "maths": cmd_maths, "solve": cmd_solve, "history": cmd_history,
        "today": cmd_today, "synonym": cmd_synonym,
        # Finance & Economy
        "quote": cmd_quote, "currency": cmd_currency, "forex": cmd_forex, "economy": cmd_economy,
        # Image Tools
        "imgextract": cmd_imgextract, "ytthumb": cmd_ytthumb, "imgproc": cmd_imgproc,
        # Search / Movie / News / Books / Convert / Other
        "bilibili": cmd_bilibili, "bilishort": cmd_bilishort,
        "baiscope": cmd_baiscope, "sinhalasub": cmd_sinhalasub, "hoopla": cmd_hoopla,
        "deranacat": cmd_deranacat, "derana": cmd_derana, "divaina": cmd_divaina,
        "novels": cmd_novels, "wishdetails": cmd_wishdetails, "books": cmd_books,
        "ss": cmd_ss, "web2zip": cmd_web2zip, "qr": cmd_qr, "shorturl": cmd_shorturl,
        "livescore": cmd_livescore, "goal": cmd_goal, "ffcalc": cmd_ffcalc,
        "yttags": cmd_yttags, "tgreport": cmd_tgreport, "wikprompt": cmd_wikprompt,
    }
    for name, fn in cmds.items():
        app.add_handler(CommandHandler(name, fn))

    print("VEXBOT All-Tool Bot is running...")
    app.run_polling()

