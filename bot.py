#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🎬 CINEFLIX PREMIUM BOT
Clean | Smart | Premium | 100% Working
Deep Link | Force Join | Auto Cleanup
"""

import os
import sys
import logging
import re
from datetime import datetime
from typing import Optional, Dict, Any, List
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
    CallbackQueryHandler
)
from telegram.constants import ParseMode
from telegram.error import BadRequest, Forbidden
from pymongo import MongoClient, DESCENDING
from pymongo.errors import ConnectionFailure, DuplicateKeyError

# ==================== CONFIG ====================
BOT_TOKEN = os.getenv("BOT_TOKEN")
MONGO_URI = os.getenv("MONGO_URI")
ADMIN_ID = os.getenv("ADMIN_ID")
MINI_APP_URL = os.getenv("MINI_APP_URL", "https://cinaflix-streaming.vercel.app")

if not all([BOT_TOKEN, MONGO_URI, ADMIN_ID]):
    print("❌ Missing environment variables!")
    sys.exit(1)

try:
    ADMIN_ID = int(ADMIN_ID)
except:
    print("❌ ADMIN_ID must be number!")
    sys.exit(1)

# ==================== LOGGING ====================
logging.basicConfig(
    format='%(asctime)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)
logging.getLogger("httpx").setLevel(logging.WARNING)

# ==================== MONGODB ====================
try:
    logger.info("Connecting MongoDB...")
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=10000)
    client.server_info()
    db = client['cineflix_premium']
    
    contents = db['contents']
    channels = db['force_join']
    users = db['users']
    settings = db['settings']
    messages = db['messages']
    user_msgs = db['user_messages']
    
    # Indexes
    contents.create_index('content_id', unique=True)
    users.create_index('user_id', unique=True)
    channels.create_index('channel_id', unique=True)
    
    logger.info("✅ MongoDB Connected!")
except Exception as e:
    logger.error(f"❌ MongoDB Failed: {e}")
    sys.exit(1)

# ==================== CHANNEL CONFIG ====================
CHANNELS = {
    'moviedatabage': {'prefix': 'MOV', 'name': 'Movie', 'emoji': '🎬'},
    'seriesdatabasee': {'prefix': 'EP', 'name': 'Episode', 'emoji': '📺'},
    'adultdatabage': {'prefix': 'ADT', 'name': 'Adult', 'emoji': '🔞'},
    'Cinaflixsteem': {'prefix': 'CNT', 'name': 'Content', 'emoji': '📦'}
}

def get_config(username: str):
    if not username:
        return None
    u = username.lower()
    for k, v in CHANNELS.items():
        if k.lower() == u:
            return v
    return None

# ==================== MESSAGES ====================
MSGS = {
    'welcome': """🎬 **Welcome to CINEFLIX Premium!**

Hello **{name}**! 👋

**How to Watch:**
1. Click content link from Mini App
2. Join required channels
3. Enjoy premium content!

🍿 Happy Streaming!""",

    'force_join': """🔒 **Content Locked!**

**Join all channels to unlock:**

1. Click "Join Channel" below
2. Join ALL channels
3. Click "✅ I Joined"

⚡ Instant unlock after joining!""",

    'unlocked': """✅ **Unlocked!**

Sending content... 👇""",

    'not_found': """❌ **Content Not Found!**

Link expired or invalid.
Browse new content from Mini App!"""
}

SETTINGS = {
    'mini_app_url': MINI_APP_URL,
    'protection': True,
    'cleanup': True
}

# ==================== DB HELPERS ====================
def get_setting(key: str, default=None):
    try:
        s = settings.find_one({'key': key})
        return s['value'] if s else default
    except:
        return default

def get_msg(key: str) -> str:
    try:
        m = messages.find_one({'key': key})
        return m['text'] if m else MSGS.get(key, '')
    except:
        return MSGS.get(key, '')

def init_db():
    for k, v in SETTINGS.items():
        if not settings.find_one({'key': k}):
            settings.insert_one({'key': k, 'value': v})
    for k, v in MSGS.items():
        if not messages.find_one({'key': k}):
            messages.insert_one({'key': k, 'text': v})

# ==================== CLEANUP ====================
async def track(uid: int, mid: int):
    try:
        user_msgs.insert_one({'user_id': uid, 'message_id': mid, 'time': datetime.utcnow()})
    except:
        pass

async def cleanup(context, uid: int, cid: int, keep=None):
    if not get_setting('cleanup', True):
        return
    try:
        msgs = user_msgs.find({'user_id': uid})
        keep = keep or []
        for m in msgs:
            if m['message_id'] not in keep:
                try:
                    await context.bot.delete_message(cid, m['message_id'])
                except:
                    pass
                user_msgs.delete_one({'_id': m['_id']})
    except:
        pass

# ==================== USER ====================
def register(uid, uname=None, fname=None):
    try:
        users.update_one(
            {'user_id': uid},
            {
                '$set': {'user_id': uid, 'username': uname, 'name': fname, 'active': datetime.utcnow()},
                '$setOnInsert': {'joined': datetime.utcnow(), 'requests': 0}
            },
            upsert=True
        )
    except:
        pass

def inc_req(uid):
    try:
        users.update_one({'user_id': uid}, {'$inc': {'requests': 1}})
    except:
        pass

# ==================== FORCE JOIN ====================
def get_channels():
    try:
        return list(channels.find())
    except:
        return []

def add_channel(cid: int, uname: str):
    try:
        channels.insert_one({'channel_id': cid, 'username': uname})
        return True
    except:
        return False

def del_channel(cid: int):
    try:
        r = channels.delete_one({'channel_id': cid})
        return r.deleted_count > 0
    except:
        return False

async def check_join(context, uid: int):
    chs = get_channels()
    not_joined = []
    for ch in chs:
        try:
            m = await context.bot.get_chat_member(ch['channel_id'], uid)
            if m.status in ['left', 'kicked']:
                not_joined.append(ch)
        except:
            not_joined.append(ch)
    return (len(not_joined) == 0, not_joined)

# ==================== CONTENT ====================
def gen_id(username: str) -> str:
    cfg = get_config(username)
    prefix = cfg['prefix'] if cfg else 'CNT'
    
    last = contents.find_one(
        {'content_id': {'$regex': f'^{prefix}'}},
        sort=[('created', DESCENDING)]
    )
    
    num = 1
    if last:
        try:
            num = int(last['content_id'][len(prefix):]) + 1
        except:
            num = 1
    
    return f"{prefix}{num:03d}"

def save_content(data: Dict) -> Optional[str]:
    try:
        cid = gen_id(data['channel'])
        
        doc = {
            'content_id': cid,
            'channel_id': data['ch_id'],
            'channel': data['channel'],
            'msg_id': data['msg_id'],
            'type': data['type'],
            'file_id': data.get('file_id'),
            'file_uid': data.get('file_uid'),
            'name': data.get('name'),
            'caption': data.get('caption'),
            'size': data.get('size'),
            'created': datetime.utcnow(),
            'views': 0
        }
        
        contents.insert_one(doc)
        logger.info(f"✅ Saved: {cid}")
        return cid
    except:
        return None

def get_content(cid: str) -> Optional[Dict]:
    try:
        c = contents.find_one({'content_id': cid})
        if c:
            contents.update_one(
                {'content_id': cid},
                {'$inc': {'views': 1}, '$set': {'accessed': datetime.utcnow()}}
            )
        return c
    except:
        return None

# ==================== KEYBOARDS ====================
def mini_kb():
    url = get_setting('mini_app_url', MINI_APP_URL)
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("🎬 Browse Content", web_app=WebAppInfo(url=url))
    ]])

def join_kb(chs, cid):
    kb = []
    for ch in chs:
        kb.append([InlineKeyboardButton(
            f"📢 Join @{ch['username']}", 
            url=f"https://t.me/{ch['username']}"
        )])
    kb.append([InlineKeyboardButton("✅ I Joined - Unlock", callback_data=f"v_{cid}")])
    return InlineKeyboardMarkup(kb)

# ==================== CHANNEL POST ====================
async def ch_post(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        msg = update.channel_post
        if not msg:
            return
        
        chat = msg.chat
        uname = chat.username
        
        if not uname or not get_config(uname):
            return
        
        data = {
            'ch_id': chat.id,
            'channel': uname,
            'msg_id': msg.message_id,
            'caption': msg.caption or msg.text
        }
        
        if msg.video:
            data.update({
                'type': 'video',
                'file_id': msg.video.file_id,
                'file_uid': msg.video.file_unique_id,
                'name': msg.video.file_name or 'video.mp4',
                'size': msg.video.file_size
            })
        elif msg.document:
            data.update({
                'type': 'document',
                'file_id': msg.document.file_id,
                'file_uid': msg.document.file_unique_id,
                'name': msg.document.file_name or 'file',
                'size': msg.document.file_size
            })
        elif msg.photo:
            p = msg.photo[-1]
            data.update({
                'type': 'photo',
                'file_id': p.file_id,
                'file_uid': p.file_unique_id,
                'name': 'photo.jpg',
                'size': p.file_size
            })
        elif msg.animation:
            data.update({
                'type': 'animation',
                'file_id': msg.animation.file_id,
                'file_uid': msg.animation.file_unique_id,
                'name': msg.animation.file_name or 'animation.gif',
                'size': msg.animation.file_size
            })
        else:
            return
        
        cid = save_content(data)
        if cid:
            cfg = get_config(uname)
            logger.info(f"{cfg['emoji']} {cfg['name']}: {cid}")
            
            # Send to admin
            try:
                bot_username = (await context.bot.get_me()).username
                deep_link = f"https://t.me/{bot_username}?start={cid}"
                
                size_mb = f"{data.get('size', 0) / (1024*1024):.2f} MB" if data.get('size') else "N/A"
                
                type_emoji = {
                    'video': '🎬',
                    'document': '📄',
                    'photo': '🖼️',
                    'animation': '🎞️'
                }
                
                admin_msg = f"""{type_emoji.get(data['type'], '📦')} **Content Saved!**

**{cfg['name']} uploaded**
📝 File: `{data.get('name', 'Unknown')}`
💾 Size: {size_mb}
📢 Channel: @{uname}

**🔗 Deep Link (Copy for Google Sheet):**
```
{deep_link}
```

**📋 Shortcode (Copy):**
```
{cid}
```

**📊 How to use:**
1. Copy deep link above
2. Add to Google Sheet
3. Users click from Mini App
4. Force join → Video unlock!

**Test link:** /start {cid}"""
                
                await context.bot.send_message(
                    ADMIN_ID,
                    admin_msg,
                    parse_mode=ParseMode.MARKDOWN
                )
            except Exception as e:
                logger.error(f"Admin notify error: {e}")
    except Exception as e:
        logger.error(f"Channel post error: {e}")

# ==================== START ====================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        user = update.effective_user
        register(user.id, user.username, user.first_name)
        
        chat_id = update.effective_chat.id
        
        # Cleanup old messages
        await cleanup(context, user.id, chat_id)
        
        if context.args:
            cid = context.args[0].strip().upper()
            await handle(update, context, cid)
        else:
            welcome = get_msg('welcome').format(name=user.first_name or "User")
            sent = await update.message.reply_text(
                welcome,
                reply_markup=mini_kb(),
                parse_mode=ParseMode.MARKDOWN
            )
            await track(user.id, sent.message_id)
    except Exception as e:
        logger.error(f"Start error: {e}")

# ==================== HANDLE REQUEST ====================
async def handle(update: Update, context: ContextTypes.DEFAULT_TYPE, cid: str):
    try:
        user = update.effective_user
        chat_id = update.effective_chat.id
        
        # Cleanup first
        await cleanup(context, user.id, chat_id)
        
        inc_req(user.id)
        
        # Get content
        content = get_content(cid)
        
        if not content:
            msg = get_msg('not_found')
            sent = await update.message.reply_text(
                msg,
                reply_markup=mini_kb(),
                parse_mode=ParseMode.MARKDOWN
            )
            await track(user.id, sent.message_id)
            return
        
        # Check join
        joined, not_joined = await check_join(context, user.id)
        
        if not joined:
            msg = get_msg('force_join')
            sent = await update.message.reply_text(
                msg,
                reply_markup=join_kb(not_joined, cid),
                parse_mode=ParseMode.MARKDOWN
            )
            await track(user.id, sent.message_id)
            return
        
        # Send content
        await send(update, context, content)
    except Exception as e:
        logger.error(f"Handle error: {e}")

# ==================== SEND CONTENT ====================
async def send(update: Update, context: ContextTypes.DEFAULT_TYPE, content: Dict):
    try:
        user = update.effective_user
        chat_id = update.effective_chat.id
        
        # Unlock message
        unlock = await update.message.reply_text(
            get_msg('unlocked'),
            parse_mode=ParseMode.MARKDOWN
        )
        
        caption = content.get('caption', '')
        protect = get_setting('protection', True)
        
        # Send content
        sent = None
        if content['type'] == 'video':
            sent = await context.bot.send_video(
                chat_id, content['file_id'],
                caption=caption,
                parse_mode=ParseMode.MARKDOWN,
                protect_content=protect
            )
        elif content['type'] == 'document':
            sent = await context.bot.send_document(
                chat_id, content['file_id'],
                caption=caption,
                parse_mode=ParseMode.MARKDOWN,
                protect_content=protect
            )
        elif content['type'] == 'photo':
            sent = await context.bot.send_photo(
                chat_id, content['file_id'],
                caption=caption,
                parse_mode=ParseMode.MARKDOWN,
                protect_content=protect
            )
        elif content['type'] == 'animation':
            sent = await context.bot.send_animation(
                chat_id, content['file_id'],
                caption=caption,
                parse_mode=ParseMode.MARKDOWN,
                protect_content=protect
            )
        
        if sent:
            await track(user.id, sent.message_id)
        
        # Mini app button
        after = await context.bot.send_message(
            chat_id,
            "🎬 **More content?**\n\nBrowse from Mini App! 🔥",
            reply_markup=mini_kb(),
            parse_mode=ParseMode.MARKDOWN
        )
        await track(user.id, after.message_id)
        
        # Delete unlock message
        try:
            await context.bot.delete_message(chat_id, unlock.message_id)
        except:
            pass
        
        logger.info(f"✅ Sent {content['content_id']} to {user.id}")
    except Exception as e:
        logger.error(f"Send error: {e}")

# ==================== CALLBACK ====================
async def callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        q = update.callback_query
        await q.answer()
        
        if q.data.startswith('v_'):
            cid = q.data[2:]
            user = update.effective_user
            
            # Check join
            joined, not_joined = await check_join(context, user.id)
            
            if not joined:
                await q.answer("❌ Join all channels first!", show_alert=True)
                return
            
            # Delete join message
            try:
                await q.message.delete()
                user_msgs.delete_one({'message_id': q.message.message_id})
            except:
                pass
            
            # Get and send content
            content = get_content(cid)
            if content:
                class Pseudo:
                    def __init__(self, u, c, m):
                        self.effective_user = u
                        self.effective_chat = type('obj', (object,), {'id': c})
                        self.message = m
                
                await send(Pseudo(user, q.message.chat_id, q.message), context, content)
    except Exception as e:
        logger.error(f"Callback error: {e}")

# ==================== ADMIN ====================
async def admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        if update.effective_user.id != ADMIN_ID:
            return
        
        total_users = users.count_documents({})
        total_content = contents.count_documents({})
        total_channels = channels.count_documents({})
        
        text = f"""🔧 **Admin Panel**

📊 **Stats:**
👥 Users: {total_users}
📦 Content: {total_content}
🔒 Channels: {total_channels}

**Commands:**
/admin - This panel
/addch <id> <username> - Add channel
/delch <id> - Remove channel
/stat - Detailed stats"""
        
        await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)
    except Exception as e:
        logger.error(f"Admin error: {e}")

# ==================== MAIN ====================
def main():
    try:
        logger.info("🚀 Starting CINEFLIX Premium...")
        
        init_db()
        
        app = Application.builder().token(BOT_TOKEN).build()
        
        app.add_handler(CommandHandler("start", start))
        app.add_handler(CommandHandler("admin", admin))
        app.add_handler(CallbackQueryHandler(callback))
        
        app.add_handler(MessageHandler(
            filters.ChatType.CHANNEL & (
                filters.VIDEO | 
                filters.Document.ALL | 
                filters.PHOTO |
                filters.ANIMATION
            ),
            ch_post
        ))
        
        logger.info("✅ CINEFLIX Premium Ready!")
        logger.info(f"👑 Admin: {ADMIN_ID}")
        
        app.run_polling(
            allowed_updates=[
                Update.MESSAGE,
                Update.CALLBACK_QUERY,
                Update.CHANNEL_POST
            ],
            drop_pending_updates=True
        )
    except Exception as e:
        logger.critical(f"Failed: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()
