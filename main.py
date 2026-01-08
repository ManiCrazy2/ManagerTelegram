from pytgcalls import PyTgCalls
from pytgcalls.types import MediaStream
from telethon import TelegramClient, events
import asyncio
import os
import json
from datetime import datetime

CONFIG_FILE = 'config.json'
DOWNLOAD_FOLDER = 'downloads'
CACHE_FILE = 'music_cache.json'
TARGET_GROUP = 'LASBEGAS'

# ذخیره وضعیت
active_call = None
target_chat_id = None
current_playing = None
playlist = []
is_playing = False
music_cache = {}  # کش آهنگ‌ها

def load_config():
    """بارگذاری تنظیمات"""
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return None

def save_config(api_id, api_hash, phone):
    """ذخیره تنظیمات"""
    config = {
        'api_id': api_id,
        'api_hash': api_hash,
        'phone': phone
    }
    with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
        json.dump(config, f, indent=2)

def load_cache():
    """بارگذاری کش آهنگ‌ها"""
    global music_cache
    if os.path.exists(CACHE_FILE):
        try:
            with open(CACHE_FILE, 'r', encoding='utf-8') as f:
                music_cache = json.load(f)
                log_action(f"📦 {len(music_cache)} آهنگ در کش")
        except:
            music_cache = {}
    else:
        music_cache = {}

def save_cache():
    """ذخیره کش"""
    try:
        with open(CACHE_FILE, 'w', encoding='utf-8') as f:
            json.dump(music_cache, f, indent=2, ensure_ascii=False)
    except Exception as e:
        log_action(f"⚠️ خطا در ذخیره کش: {e}")

def get_file_hash(message):
    """دریافت hash یکتا برای فایل"""
    if message.audio:
        return f"audio_{message.audio.id}_{message.audio.size}"
    elif message.voice:
        return f"voice_{message.voice.id}_{message.voice.size}"
    elif message.document:
        return f"doc_{message.document.id}_{message.document.size}"
    return None

def ensure_download_folder():
    """اطمینان از وجود پوشه دانلود"""
    if not os.path.exists(DOWNLOAD_FOLDER):
        os.makedirs(DOWNLOAD_FOLDER)

def log_action(message):
    """لاگ با زمان"""
    timestamp = datetime.now().strftime("%H:%M:%S")
    print(f"[{timestamp}] {message}")

def format_duration(seconds):
    """فرمت زمان"""
    mins, secs = divmod(int(seconds), 60)
    return f"{mins}:{secs:02d}"

async def play_audio(app, chat_id, file_path, title):
    """پخش فایل صوتی"""
    global is_playing, current_playing
    
    try:
        log_action(f"🎵 در حال پخش: {title}")
        
        current_playing = {
            'title': title,
            'file': file_path
        }
        is_playing = True
        
        await app.play(
            chat_id,
            MediaStream(file_path)
        )
        
        log_action(f"✅ پخش شروع شد: {title}")
        
    except Exception as e:
        log_action(f"❌ خطا در پخش: {e}")
        is_playing = False
        current_playing = None

async def stop_audio(app, chat_id):
    """متوقف کردن پخش"""
    global is_playing, current_playing
    
    try:
        await app.leave_call(chat_id)
        log_action("⏹️ پخش متوقف شد")
        is_playing = False
        current_playing = None
    except Exception as e:
        log_action(f"❌ خطا در توقف: {e}")

async def download_audio(client, message):
    """دانلود فایل صوتی (با کش)"""
    try:
        ensure_download_folder()
        
        # چک کردن کش
        file_hash = get_file_hash(message)
        if file_hash and file_hash in music_cache:
            cached_path = music_cache[file_hash]['path']
            cached_name = music_cache[file_hash]['name']
            
            # چک کردن وجود فایل
            if os.path.exists(cached_path):
                log_action(f"♻️ از کش: {cached_name}")
                return cached_path, cached_name
            else:
                # فایل پاک شده، حذف از کش
                del music_cache[file_hash]
                save_cache()
        
        # دریافت نام فایل
        if message.audio:
            file_name = None
            for attr in message.audio.attributes:
                if hasattr(attr, 'file_name') and attr.file_name:
                    file_name = attr.file_name
                    break
                elif hasattr(attr, 'title') and attr.title:
                    file_name = f"{attr.title}.mp3"
                    break
            
            if not file_name:
                file_name = f"audio_{message.id}.mp3"
            
            file_size_mb = message.audio.size / (1024 * 1024)
            
        elif message.voice:
            file_name = f"voice_{message.id}.ogg"
            file_size_mb = message.voice.size / (1024 * 1024)
            
        elif message.document:
            file_name = None
            for attr in message.document.attributes:
                if hasattr(attr, 'file_name') and attr.file_name:
                    file_name = attr.file_name
                    break
            
            if not file_name:
                file_name = f"file_{message.id}.mp3"
            
            file_size_mb = message.document.size / (1024 * 1024)
        else:
            return None, None
        
        file_path = os.path.join(DOWNLOAD_FOLDER, file_name)
        
        log_action(f"⬇️ دانلود: {file_name} ({file_size_mb:.1f} MB)")
        
        # دانلود فایل
        await client.download_media(message, file_path)
        
        log_action(f"✅ دانلود شد: {file_name}")
        
        # ذخیره در کش
        if file_hash:
            music_cache[file_hash] = {
                'path': file_path,
                'name': file_name,
                'size': file_size_mb
            }
            save_cache()
        
        return file_path, file_name
        
    except Exception as e:
        log_action(f"❌ خطا در دانلود: {e}")
        import traceback
        traceback.print_exc()
        return None, None

async def main():
    global active_call, target_chat_id, is_playing, current_playing
    
    print("="*60)
    print("🎵 سلف بات موزیک پلیر - ویس چت")
    print("="*60)
    
    config = load_config()
    
    if config:
        print("✅ تنظیمات موجود")
        api_id = config['api_id']
        api_hash = config['api_hash']
        phone = config['phone']
        print(f"📱 شماره: {phone}\n")
    else:
        print("🔐 تنظیمات:")
        api_id = int(input("API ID: ").strip())
        api_hash = input("API Hash: ").strip()
        phone = input("شماره: ").strip()
        save_config(api_id, api_hash, phone)
        print("\n✅ ذخیره شد\n")
    
    ensure_download_folder()
    load_cache()  # بارگذاری کش
    
    client = TelegramClient('session', api_id, api_hash)
    app = PyTgCalls(client)
    
    try:
        await client.start(phone)
        print("✅ ورود")
        
        me = await client.get_me()
        my_id = me.id
        
        await app.start()
        print("✅ PyTgCalls آماده")
        
        # پیدا کردن گروه هدف
        dialogs = await client.get_dialogs()
        target_group = None
        
        for dialog in dialogs:
            if dialog.is_group or dialog.is_channel:
                if TARGET_GROUP.lower() in dialog.name.lower():
                    target_group = dialog
                    break
        
        if not target_group:
            print(f"\n❌ '{TARGET_GROUP}' پیدا نشد")
            groups = [d for d in dialogs if d.is_group or d.is_channel]
            for i, g in enumerate(groups, 1):
                print(f"{i}. {g.name}")
            num = int(input("\nشماره گروه: ")) - 1
            target_group = groups[num] if 0 <= num < len(groups) else None
            if not target_group:
                return
        
        target_chat_id = target_group.id
        print(f"✅ گروه هدف: {target_group.name}")
        
        # Handler برای پیام‌های پی‌وی (از همه)
        @client.on(events.NewMessage(incoming=True, func=lambda e: e.is_private))
        async def music_handler(event):
            global is_playing, current_playing
            
            # چک کردن فایل صوتی
            if not (event.audio or event.voice or (event.document and 
                   event.document.mime_type and 'audio' in event.document.mime_type)):
                return
            
            sender = await event.get_sender()
            sender_name = sender.first_name or f"User_{sender.id}"
            
            log_action(f"📨 فایل از {sender_name}")
            
            # دانلود فایل
            file_path, file_name = await download_audio(client, event.message)
            
            if not file_path:
                await event.reply("❌ خطا در دانلود")
                return
            
            await event.reply(f"✅ دانلود شد: {file_name}\n🎵 در حال پخش...")
            
            # اگر چیزی در حال پخش است، متوقفش کن
            if is_playing:
                await stop_audio(app, target_chat_id)
                await asyncio.sleep(1)
            
            # پخش فایل جدید
            await play_audio(app, target_chat_id, file_path, file_name)
            
            await event.reply(f"🎵 در حال پخش در {target_group.name}")
        
        # Handler برای دستورات (فقط از خودتون)
        @client.on(events.NewMessage(chats=my_id, pattern=r'^/'))
        async def command_handler(event):
            text = event.text.strip().lower()
            
            if text == '/stop':
                if is_playing:
                    await stop_audio(app, target_chat_id)
                    await event.reply("⏹️ پخش متوقف شد")
                else:
                    await event.reply("❌ چیزی در حال پخش نیست")
            
            elif text == '/playing' or text == '/np':
                if is_playing and current_playing:
                    await event.reply(f"🎵 در حال پخش:\n{current_playing['title']}")
                else:
                    await event.reply("❌ چیزی در حال پخش نیست")
            
            elif text == '/help':
                help_text = """
🎵 دستورات موزیک پلیر:

🎧 فایل صوتی بفرست → دانلود و پخش
/stop - متوقف کردن
/playing یا /np - آهنگ فعلی
/help - راهنما

📍 گروه هدف: {0}
                """.format(target_group.name)
                await event.reply(help_text)
        
        print(f"\n{'='*60}")
        print(f"✅ سلف بات آماده!")
        print(f"📱 اکانت: {me.first_name}")
        print(f"🎙️ گروه: {target_group.name}")
        print(f"\n📋 نحوه استفاده:")
        print(f"   1. هرکس پی‌وی اکانت آهنگ بفرسته")
        print(f"   2. ربات دانلود و پخش می‌کنه")
        print(f"   3. /stop برای متوقف کردن")
        print(f"   4. /playing برای دیدن آهنگ فعلی")
        print(f"{'='*60}\n")
        
        log_action("🎧 منتظر آهنگ از پی‌وی‌ها...")
        
        try:
            while True:
                await asyncio.sleep(1)
        except KeyboardInterrupt:
            print("\n\n🔄 خروج...")
            if is_playing:
                await stop_audio(app, target_chat_id)
            print("👋 خارج شدید")
            
    except Exception as e:
        print(f"\n❌ خطا: {e}")
        import traceback
        traceback.print_exc()
    finally:
        await client.disconnect()

if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n👋 بسته شد")
