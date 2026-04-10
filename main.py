import logging
import asyncio
import sqlite3
import os
from datetime import datetime, timedelta
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove, ChatPermissions
from aiogram.filters import CommandStart, Command
from aiogram.enums.chat_member_status import ChatMemberStatus
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
import json

TOKEN = "8474946115:AAGmMuQ7tZcOVPZs6Wk8V95TNK2L83FyWaE"
CHANNEL_USERNAME = 'arcanum_cheat'
CHANNEL_LINK = 'https://t.me/arcanum_cheat'
GROUP_ID = -1003808274695
OWNER_ID = 5045639023
ADMIN_IDS = [OWNER_ID]
APK_FILE_ID = 'ВАШ_РЕАЛЬНЫЙ_FILE_ID'
APK_VERSION = "16.39.0"
INFO_TEXT = """
📱 *Arcanum APK Info*

Версия: {apk_version}
Размер: 50+ MB
Требуемая Android: 64 Bit

📋 *Инструкция по установке:*
1. Скачайте APK файл
2. Разрешите установку из неизвестных источников
3. Установите приложение
4. Наслаждайтесь!
"""
SUPPORT_TEXT = """
📞 *Техническая поддержка*

• Если у вас возникли проблемы:
• Скачиванием файла
• Установкой приложения

"""
BANNED_FILE = 'banned.js'
MUTE_FILE = 'mute.js'
muted_users = set()

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('bot.log'),
        logging.StreamHandler()
    ]
)

bot = Bot(token=TOKEN)
dp = Dispatcher()

class BroadcastState(StatesGroup):
    waiting_for_message = State()
    confirm_broadcast = State()

class UserSearchState(StatesGroup):
    waiting_for_query = State()

class SettingsState(StatesGroup):
    waiting_for_version = State()

class AdminAddState(StatesGroup):
    waiting_for_admin_id = State()

class EditInfoState(StatesGroup):
    waiting_for_info = State()

class EditSupportState(StatesGroup):
    waiting_for_support = State()

def init_db():
    conn = sqlite3.connect('bot.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER UNIQUE,
            username TEXT,
            full_name TEXT,
            apk_downloaded INTEGER DEFAULT 0,
            welcome_shown INTEGER DEFAULT 0,
            subscribed INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    try:
        cursor.execute('SELECT welcome_shown FROM users LIMIT 1')
    except sqlite3.OperationalError:
        cursor.execute('ALTER TABLE users ADD COLUMN welcome_shown INTEGER DEFAULT 0')
    try:
        cursor.execute('SELECT apk_downloaded FROM users LIMIT 1')
    except sqlite3.OperationalError:
        cursor.execute('ALTER TABLE users ADD COLUMN apk_downloaded INTEGER DEFAULT 0')
    try:
        cursor.execute('SELECT subscribed FROM users LIMIT 1')
    except sqlite3.OperationalError:
        cursor.execute('ALTER TABLE users ADD COLUMN subscribed INTEGER DEFAULT 0')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS downloads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            downloaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (user_id)
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS banned_users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER UNIQUE,
            banned_by INTEGER,
            reason TEXT,
            banned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS admins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER UNIQUE,
            username TEXT,
            full_name TEXT,
            added_by INTEGER,
            added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS bot_settings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            setting_key TEXT UNIQUE,
            setting_value TEXT,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()
    conn = sqlite3.connect('bot.db')
    cursor = conn.cursor()
    cursor.execute('INSERT OR IGNORE INTO admins (user_id, username, full_name, added_by) VALUES (?, ?, ?, ?)',
                  (OWNER_ID, 'owner', 'Владелец бота', OWNER_ID))
    cursor.execute('INSERT OR IGNORE INTO bot_settings (setting_key, setting_value) VALUES (?, ?)',
                  ('info_text', INFO_TEXT))
    cursor.execute('INSERT OR IGNORE INTO bot_settings (setting_key, setting_value) VALUES (?, ?)',
                  ('support_text', SUPPORT_TEXT))
    cursor.execute('INSERT OR IGNORE INTO bot_settings (setting_key, setting_value) VALUES (?, ?)',
                  ('apk_version', APK_VERSION))
    conn.commit()
    conn.close()
    load_admins_from_db()
    load_settings()

def load_admins_from_db():
    global ADMIN_IDS
    conn = sqlite3.connect('bot.db')
    cursor = conn.cursor()
    cursor.execute('SELECT user_id FROM admins')
    admins = cursor.fetchall()
    ADMIN_IDS = [admin[0] for admin in admins]
    conn.close()

def load_settings():
    global INFO_TEXT, SUPPORT_TEXT, APK_VERSION
    conn = sqlite3.connect('bot.db')
    cursor = conn.cursor()
    cursor.execute('SELECT setting_value FROM bot_settings WHERE setting_key = ?', ('info_text',))
    result = cursor.fetchone()
    if result:
        INFO_TEXT = result[0]
    cursor.execute('SELECT setting_value FROM bot_settings WHERE setting_key = ?', ('support_text',))
    result = cursor.fetchone()
    if result:
        SUPPORT_TEXT = result[0]
    cursor.execute('SELECT setting_value FROM bot_settings WHERE setting_key = ?', ('apk_version',))
    result = cursor.fetchone()
    if result:
        APK_VERSION = result[0]
    conn.close()

def update_info_text(new_text):
    global INFO_TEXT
    conn = sqlite3.connect('bot.db')
    cursor = conn.cursor()
    cursor.execute('INSERT OR REPLACE INTO bot_settings (setting_key, setting_value) VALUES (?, ?)',
                  ('info_text', new_text))
    conn.commit()
    conn.close()
    INFO_TEXT = new_text

def update_support_text(new_text):
    global SUPPORT_TEXT
    conn = sqlite3.connect('bot.db')
    cursor = conn.cursor()
    cursor.execute('INSERT OR REPLACE INTO bot_settings (setting_key, setting_value) VALUES (?, ?)',
                  ('support_text', new_text))
    conn.commit()
    conn.close()
    SUPPORT_TEXT = new_text

def update_apk_version(new_version):
    global APK_VERSION
    conn = sqlite3.connect('bot.db')
    cursor = conn.cursor()
    cursor.execute('INSERT OR REPLACE INTO bot_settings (setting_key, setting_value) VALUES (?, ?)',
                  ('apk_version', new_version))
    conn.commit()
    conn.close()
    APK_VERSION = new_version

def add_user(user_id: int, username: str, full_name: str):
    conn = sqlite3.connect('bot.db')
    cursor = conn.cursor()
    try:
        cursor.execute(
            'INSERT OR IGNORE INTO users (user_id, username, full_name) VALUES (?, ?, ?)',
            (user_id, username, full_name)
        )
        conn.commit()
        return cursor.rowcount > 0
    except Exception as e:
        return False
    finally:
        conn.close()

def has_seen_welcome(user_id: int) -> bool:
    conn = sqlite3.connect('bot.db')
    cursor = conn.cursor()
    try:
        cursor.execute('SELECT welcome_shown FROM users WHERE user_id = ?', (user_id,))
        result = cursor.fetchone()
        return result and result[0] > 0
    except Exception as e:
        return False
    finally:
        conn.close()

def is_subscribed_in_db(user_id: int) -> bool:
    conn = sqlite3.connect('bot.db')
    cursor = conn.cursor()
    try:
        cursor.execute('SELECT subscribed FROM users WHERE user_id = ?', (user_id,))
        result = cursor.fetchone()
        return result and result[0] > 0
    except Exception as e:
        return False
    finally:
        conn.close()

def mark_welcome_shown(user_id: int):
    conn = sqlite3.connect('bot.db')
    cursor = conn.cursor()
    try:
        cursor.execute('UPDATE users SET welcome_shown = 1 WHERE user_id = ?', (user_id,))
        conn.commit()
    except Exception as e:
        pass
    finally:
        conn.close()

def update_subscription_status(user_id: int, is_subscribed: bool):
    conn = sqlite3.connect('bot.db')
    cursor = conn.cursor()
    try:
        cursor.execute('UPDATE users SET subscribed = ? WHERE user_id = ?', (1 if is_subscribed else 0, user_id))
        conn.commit()
    except Exception as e:
        pass
    finally:
        conn.close()

def add_download(user_id: int):
    conn = sqlite3.connect('bot.db')
    cursor = conn.cursor()
    try:
        cursor.execute('INSERT INTO downloads (user_id) VALUES (?)', (user_id,))
        cursor.execute('UPDATE users SET apk_downloaded = apk_downloaded + 1 WHERE user_id = ?', (user_id,))
        conn.commit()
    except Exception as e:
        pass
    finally:
        conn.close()

def get_stats():
    conn = sqlite3.connect('bot.db')
    cursor = conn.cursor()
    try:
        cursor.execute('SELECT COUNT(*) FROM users')
        total_users = cursor.fetchone()[0]
        cursor.execute('SELECT COUNT(*) FROM downloads')
        total_downloads = cursor.fetchone()[0]
        cursor.execute('SELECT COUNT(*) FROM users WHERE created_at >= datetime("now", "-1 day")')
        new_users_24h = cursor.fetchone()[0]
        cursor.execute('SELECT COUNT(*) FROM downloads WHERE downloaded_at >= datetime("now", "-1 day")')
        downloads_24h = cursor.fetchone()[0]
        cursor.execute('SELECT COUNT(*) FROM banned_users')
        banned_users = cursor.fetchone()[0]
        cursor.execute('SELECT COUNT(*) FROM admins')
        total_admins = cursor.fetchone()[0]
        return total_users, total_downloads, new_users_24h, downloads_24h, banned_users, total_admins
    except Exception as e:
        return 0, 0, 0, 0, 0, 0
    finally:
        conn.close()

def is_banned(user_id: int) -> bool:
    conn = sqlite3.connect('bot.db')
    cursor = conn.cursor()
    try:
        cursor.execute('SELECT 1 FROM banned_users WHERE user_id = ?', (user_id,))
        return cursor.fetchone() is not None
    except Exception as e:
        return False
    finally:
        conn.close()

def ban_user(user_id: int, banned_by: int, reason: str = "Не указана"):
    conn = sqlite3.connect('bot.db')
    cursor = conn.cursor()
    try:
        cursor.execute(
            'INSERT OR REPLACE INTO banned_users (user_id, banned_by, reason) VALUES (?, ?, ?)',
            (user_id, banned_by, reason)
        )
        conn.commit()
        return True
    except Exception as e:
        return False
    finally:
        conn.close()

def unban_user(user_id: int) -> bool:
    conn = sqlite3.connect('bot.db')
    cursor = conn.cursor()
    try:
        cursor.execute('DELETE FROM banned_users WHERE user_id = ?', (user_id,))
        conn.commit()
        return cursor.rowcount > 0
    except Exception as e:
        return False
    finally:
        conn.close()

def add_admin(user_id: int, username: str, full_name: str, added_by: int) -> bool:
    conn = sqlite3.connect('bot.db')
    cursor = conn.cursor()
    try:
        cursor.execute(
            'INSERT OR IGNORE INTO admins (user_id, username, full_name, added_by) VALUES (?, ?, ?, ?)',
            (user_id, username, full_name, added_by)
        )
        conn.commit()
        if cursor.rowcount > 0:
            load_admins_from_db()
            return True
        return False
    except Exception as e:
        return False
    finally:
        conn.close()

def remove_admin(user_id: int) -> bool:
    conn = sqlite3.connect('bot.db')
    cursor = conn.cursor()
    try:
        cursor.execute('DELETE FROM admins WHERE user_id = ? AND user_id != ?', (user_id, OWNER_ID))
        conn.commit()
        if cursor.rowcount > 0:
            load_admins_from_db()
            return True
        return False
    except Exception as e:
        return False
    finally:
        conn.close()

def get_admins_list():
    conn = sqlite3.connect('bot.db')
    cursor = conn.cursor()
    try:
        cursor.execute('SELECT user_id, username, full_name, added_at FROM admins ORDER BY added_at DESC')
        return cursor.fetchall()
    except Exception as e:
        return []
    finally:
        conn.close()

async def notify_admins_new_user(user):
    conn = sqlite3.connect('bot.db')
    cursor = conn.cursor()
    cursor.execute('SELECT created_at FROM users WHERE user_id = ?', (user.id,))
    result = cursor.fetchone()
    reg_date = result[0] if result else "Неизвестно"
    conn.close()
    for admin_id in ADMIN_IDS:
        try:
            text = f"""👤 *Новый пользователь начал пользоваться ботом!*

🆔 ID: `{user.id}`
👤 Имя: {user.full_name}
📧 Username: @{user.username or 'нет'}
📅 Дата регистрации в боте: `{reg_date}`"""
            await bot.send_message(admin_id, text, parse_mode="Markdown")
        except Exception as e:
            pass

async def notify_user_admin_added(user_id: int):
    try:
        text = "🎉 *Поздравляем!*\n\nВам были выданы права администратора в боте! Теперь у вас есть доступ к панели администратора через команду /admin"
        await bot.send_message(user_id, text, parse_mode="Markdown")
    except Exception as e:
        pass

async def check_subscription(user_id: int) -> bool:
    try:
        member = await bot.get_chat_member(chat_id=f"@{CHANNEL_USERNAME}", user_id=user_id)
        is_subscribed = member.status in [
            ChatMemberStatus.MEMBER,
            ChatMemberStatus.ADMINISTRATOR,
            ChatMemberStatus.CREATOR
        ]
        update_subscription_status(user_id, is_subscribed)
        return is_subscribed
    except Exception as e:
        return False

def main_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📦 Получить APK файл", callback_data="get_apk")],
        [InlineKeyboardButton(text="", callback_data="info")],
        [InlineKeyboardButton(text="🆘 Техническая поддержка", callback_data="support")]
    ])

def subscribe_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📢 Подписаться на канал", url=CHANNEL_LINK)],
        [InlineKeyboardButton(text="✅ Я подписался на канал", callback_data="check_subscription")]
    ])

def admin_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📊 Статистика"), KeyboardButton(text="📢 Рассылка")],
            [KeyboardButton(text="👥 Пользователи"), KeyboardButton(text="⚙️ Настройки")],
            [KeyboardButton(text="👑 Администраторы"), KeyboardButton(text="🔍 Поиск")],
            [KeyboardButton(text="❌ Скрыть панель")]
        ],
        resize_keyboard=True
    )

def broadcast_confirm_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Отправить рассылку", callback_data="broadcast_confirm")],
        [InlineKeyboardButton(text="❌ Отменить рассылку", callback_data="broadcast_cancel")]
    ])

def settings_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔄 Обновить статистику", callback_data="refresh_stats")],
        [InlineKeyboardButton(text="📝 Изменить версию APK", callback_data="edit_apk_version")],
        [InlineKeyboardButton(text="ℹ️ Редактировать информацию", callback_data="edit_info")],
        [InlineKeyboardButton(text="💬 Редактировать поддержку", callback_data="edit_support")],
        [InlineKeyboardButton(text="📦 Обновить APK файл", callback_data="update_apk_file")]
    ])

def support_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💬 Написать в поддержку", url="https://t.me/Ajjakqpe")],
        [InlineKeyboardButton(text="🔙 Вернуться в меню", callback_data="back_to_main")]
    ])

def back_to_main_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔙 Вернуться в меню", callback_data="back_to_main")]
    ])

def save_banned_to_js():
    conn = sqlite3.connect('bot.db')
    cursor = conn.cursor()
    cursor.execute('SELECT user_id FROM banned_users')
    banned = [row[0] for row in cursor.fetchall()]
    conn.close()
    with open(BANNED_FILE, 'w', encoding='utf-8') as f:
        f.write(f"const bannedUsers = {json.dumps(banned, ensure_ascii=False)};")

def save_muted_to_js():
    with open(MUTE_FILE, 'w', encoding='utf-8') as f:
        f.write(f"const mutedUsers = {json.dumps(list(muted_users), ensure_ascii=False)};")

@dp.message(CommandStart())
async def start(message: Message):
    if message.chat.id == GROUP_ID:
        return
    if is_banned(message.from_user.id):
        await message.answer("❌ Вы заблокированы в этом боте.")
        return
    add_user(message.from_user.id, message.from_user.username, message.from_user.full_name)
    asyncio.create_task(notify_admins_new_user(message.from_user))
    is_subscribed_now = await check_subscription(message.from_user.id)
    if is_subscribed_now:
        await show_main_menu(message)
    else:
        await message.answer(
            "✨ *Добро пожаловать в Arcanum!*\n\n"
            "📢 Для доступа к боту необходимо подписаться на наш канал\n\n"
            "После подписки нажмите кнопку «Я подписался на канал» ✅",
            reply_markup=subscribe_keyboard(),
            parse_mode="Markdown"
        )

async def show_main_menu(message: Message):
    welcome_shown = has_seen_welcome(message.from_user.id)
    if not welcome_shown:
        await message.answer(
            "🎉 *Добро пожаловать в Arcanum!*\n\n"
            "🚀 Получите последнюю версию APK файла и наслаждайтесь улучшенным геймплеем!\n\n"
            "👇 Выберите действие:",
            reply_markup=main_keyboard(),
            parse_mode="Markdown"
        )
        mark_welcome_shown(message.from_user.id)
    else:
        await message.answer(
            "🎮 *Главное меню Arcanum*\n\n"
            "Выберите нужный раздел:",
            reply_markup=main_keyboard(),
            parse_mode="Markdown"
        )

@dp.message(Command("help"))
async def help_command(message: Message):
    if message.chat.id == GROUP_ID:
        return
    help_text = """
🤖 *Помощь по боту*

• Нажмите «Получить APK файл» для скачивания
• Подпишитесь на канал для доступа
• Если возникли проблемы - обратитесь в поддержку

*Частые вопросы:*
❓ Как установить APK?
❗ Разрешите установку из неизвестных источников

❓ Файл не скачивается?
❗ Проверьте интернет-соединение

❓ Не работает после установки?
❗ Перезагрузите устройство
"""
    await message.answer(help_text, parse_mode="Markdown", reply_markup=back_to_main_keyboard())

@dp.message(Command("admin"))
async def admin_panel(message: Message):
    if message.from_user.id not in ADMIN_IDS:
        return
    await message.answer(
        "🛠️ *Панель администратора*\n\n"
        "Выберите действие из меню ниже:",
        reply_markup=admin_keyboard(),
        parse_mode="Markdown"
    )

@dp.message(F.text == "📊 Статистика")
async def admin_stats(message: Message):
    if message.from_user.id not in ADMIN_IDS:
        return
    total_users, total_downloads, new_users_24h, downloads_24h, banned_users, total_admins = get_stats()
    stats_text = "📊 *Детальная статистика:*\n\n"
    stats_text += f"👥 Всего пользователей: `{total_users}`\n"
    stats_text += f"📦 Всего скачиваний: `{total_downloads}`\n"
    stats_text += f"🆕 Новые пользователи (24ч): `{new_users_24h}`\n"
    stats_text += f"📥 Скачивания (24ч): `{downloads_24h}`\n"
    stats_text += f"🚫 Заблокированных: `{banned_users}`\n"
    stats_text += f"👑 Администраторов: `{total_admins}`\n"
    stats_text += f"📅 Дата: `{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}`"
    await message.answer(stats_text, parse_mode="Markdown")

@dp.message(F.text == "👥 Пользователи")
async def admin_users(message: Message):
    if message.from_user.id not in ADMIN_IDS:
        return
    conn = sqlite3.connect('bot.db')
    cursor = conn.cursor()
    cursor.execute('SELECT user_id, username, full_name, created_at FROM users ORDER BY created_at DESC LIMIT 10')
    recent_users = cursor.fetchall()
    conn.close()
    users_text = "👥 *Последние 10 пользователей:*\n\n"
    for user in recent_users:
        user_id, username, full_name, created_at = user
        users_text += f"• {full_name} (@{username}) - ID: {user_id}\n"
        users_text += f"  📅 {created_at}\n\n"
    await message.answer(users_text, parse_mode="Markdown")

@dp.message(F.text == "👑 Администраторы")
async def admin_admins(message: Message):
    if message.from_user.id not in ADMIN_IDS:
        return
    admins = get_admins_list()
    admins_text = "👑 *Список администраторов:*\n\n"
    for admin in admins:
        user_id, username, full_name, added_at = admin
        admins_text += f"• {full_name} (@{username}) - ID: {user_id}\n"
        admins_text += f"  📅 Добавлен: {added_at}\n\n"
    admins_text += "\n⚡ *Действия:*\n/add_admin - добавить админа\n/remove_admin - удалить админа"
    await message.answer(admins_text, parse_mode="Markdown")

@dp.message(F.text == "🔍 Поиск")
async def admin_search(message: Message):
    if message.from_user.id not in ADMIN_IDS:
        return
    await message.answer(
        "🔍 *Поиск пользователя*\n\n"
        "Отправьте ID пользователя или username:",
        parse_mode="Markdown"
    )

@dp.message(F.text == "❌ Скрыть панель")
async def hide_admin_panel(message: Message):
    if message.from_user.id not in ADMIN_IDS:
        return
    await message.answer(
        "✅ Панель администратора скрыта",
        reply_markup=ReplyKeyboardRemove()
    )

@dp.message(Command("add_admin"))
async def add_admin_command(message: Message, state: FSMContext):
    if message.from_user.id not in ADMIN_IDS:
        return
    await message.answer(
        "👑 *Добавление администратора*\n\n"
        "Отправьте ID пользователя, которого хотите сделать администратором:",
        parse_mode="Markdown"
    )
    await state.set_state(AdminAddState.waiting_for_admin_id)

@dp.message(AdminAddState.waiting_for_admin_id)
async def process_add_admin(message: Message, state: FSMContext):
    try:
        new_admin_id = int(message.text.strip())
        if new_admin_id in ADMIN_IDS:
            await message.answer("❌ Этот пользователь уже является администратором")
            await state.clear()
            return
        try:
            user = await bot.get_chat(new_admin_id)
            username = user.username or "нет"
            full_name = user.full_name
        except:
            username = "неизвестно"
            full_name = "неизвестно"
        if add_admin(new_admin_id, username, full_name, message.from_user.id):
            await message.answer(f"✅ Пользователь {new_admin_id} теперь администратор!")
            asyncio.create_task(notify_user_admin_added(new_admin_id))
        else:
            await message.answer("❌ Не удалось добавить администратора")
    except ValueError:
        await message.answer("❌ Неверный формат ID. ID должен быть числом.")
    await state.clear()

@dp.message(Command("remove_admin"))
async def remove_admin_command(message: Message):
    if message.from_user.id not in ADMIN_IDS:
        return
    try:
        if len(message.text.split()) < 2:
            await message.answer("❌ Использование: /remove_admin <user_id>")
            return
        admin_id_to_remove = int(message.text.split()[1])
        if admin_id_to_remove == OWNER_ID:
            await message.answer("❌ Нельзя удалить владельца бота")
            return
        if admin_id_to_remove not in ADMIN_IDS:
            await message.answer("❌ Этот пользователь не является администратором")
            return
        if remove_admin(admin_id_to_remove):
            await message.answer(f"✅ Пользователь {admin_id_to_remove} больше не администратор")
        else:
            await message.answer("❌ Не удалось удалить администратора")
    except (ValueError, IndexError):
        await message.answer("❌ Использование: /remove_admin <user_id>")

@dp.message(F.text == "📢 Рассылка")
async def start_broadcast(message: Message, state: FSMContext):
    if message.from_user.id not in ADMIN_IDS:
        return
    await message.answer(
        "📢 *Отправьте сообщение для рассылки:*\n\n"
        "Можно использовать HTML разметку",
        parse_mode="Markdown",
        reply_markup=ReplyKeyboardMarkup(
            keyboard=[[KeyboardButton(text="❌ Отмена рассылки")]],
            resize_keyboard=True
        )
    )
    await state.set_state(BroadcastState.waiting_for_message)

@dp.message(BroadcastState.waiting_for_message)
async def process_broadcast_message(message: Message, state: FSMContext):
    if message.text == "❌ Отмена рассылки":
        await state.clear()
        await message.answer("❌ Рассылка отменена", reply_markup=admin_keyboard())
        return
    await state.update_data(broadcast_message=message.html_text, message_type="text")
    total_users, _, _, _, _, _ = get_stats()
    confirm_text = "✅ *Сообщение для рассылки:*\n\n"
    confirm_text += "Отправить это сообщение всем пользователям?\n\n"
    confirm_text += f"👥 Пользователей: {total_users}"
    await message.answer(
        confirm_text,
        parse_mode="Markdown",
        reply_markup=broadcast_confirm_keyboard()
    )
    await state.set_state(BroadcastState.confirm_broadcast)

@dp.callback_query(BroadcastState.confirm_broadcast)
async def confirm_broadcast(callback: CallbackQuery, state: FSMContext):
    if callback.data == "broadcast_confirm":
        data = await state.get_data()
        broadcast_message = data['broadcast_message']
        await callback.message.edit_text("🔄 Начинаю рассылку...")
        conn = sqlite3.connect('bot.db')
        cursor = conn.cursor()
        cursor.execute('SELECT user_id FROM users')
        users = cursor.fetchall()
        conn.close()
        success = 0
        failed = 0
        for user in users:
            try:
                await bot.send_message(
                    user[0], 
                    broadcast_message, 
                    parse_mode="HTML"
                )
                success += 1
            except Exception as e:
                failed += 1
        await callback.message.edit_text(
            f"✅ *Рассылка завершена!*\n\n"
            f"✅ Успешно: {success}\n"
            f"❌ Не удалось: {failed}\n"
            f"📊 Всего: {success + failed}",
            parse_mode="Markdown"
        )
    else:
        await callback.message.edit_text("❌ Рассылка отменена")
    await state.clear()
    await callback.answer()

@dp.message(Command("find_user"))
async def find_user_command(message: Message, state: FSMContext):
    if message.from_user.id not in ADMIN_IDS:
        return
    await message.answer(
        "🔍 *Поиск пользователя*\n\n"
        "Отправьте ID пользователя или username:",
        parse_mode="Markdown"
    )
    await state.set_state(UserSearchState.waiting_for_query)

@dp.message(UserSearchState.waiting_for_query)
async def process_user_search(message: Message, state: FSMContext):
    query = message.text.strip()
    conn = sqlite3.connect('bot.db')
    cursor = conn.cursor()
    if query.isdigit():
        cursor.execute(
            'SELECT user_id, username, full_name, apk_downloaded, created_at FROM users WHERE user_id = ?',
            (int(query),)
        )
    else:
        if query.startswith('@'):
            query = query[1:]
        cursor.execute(
            'SELECT user_id, username, full_name, apk_downloaded, created_at FROM users WHERE username = ?',
            (query,)
        )
    user = cursor.fetchone()
    conn.close()
    if user:
        user_id, username, full_name, downloads, created_at = user
        user_info = f"👤 *Информация о пользователе:*\n\n"
        user_info += f"🆔 ID: `{user_id}`\n"
        user_info += f"👤 Имя: `{full_name}`\n"
        user_info += f"📧 Username: @{username}\n"
        user_info += f"📦 Скачиваний: `{downloads}`\n"
        user_info += f"📅 Регистрация: `{created_at}`"
        await message.answer(user_info, parse_mode="Markdown")
    else:
        await message.answer("❌ Пользователь не найден")
    await state.clear()

@dp.message(Command("export_db"))
async def export_database(message: Message):
    if message.from_user.id not in ADMIN_IDS:
        return
    try:
        backup_filename = f"backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
        conn = sqlite3.connect('bot.db')
        backup_conn = sqlite3.connect(backup_filename)
        conn.backup(backup_conn)
        backup_conn.close()
        conn.close()
        with open(backup_filename, 'rb') as f:
            await message.answer_document(
                f,
                caption="📦 *Бэкап базы данных*"
            )
        os.remove(backup_filename)
    except Exception as e:
        await message.answer(f"❌ Ошибка при создании бэкапа: {e}")

@dp.message(F.text == "⚙️ Настройки")
async def admin_settings(message: Message):
    if message.from_user.id not in ADMIN_IDS:
        return
    await message.answer(
        "⚙️ *Настройки бота*\n\n"
        "Выберите действие:",
        reply_markup=settings_keyboard(),
        parse_mode="Markdown"
    )

@dp.callback_query(F.data == "refresh_stats")
async def refresh_stats(callback: CallbackQuery):
    if callback.from_user.id not in ADMIN_IDS:
        return
    total_users, total_downloads, new_users_24h, downloads_24h, banned_users, total_admins = get_stats()
    stats_text = "📊 *Обновленная статистика:*\n\n"
    stats_text += f"👥 Всего пользователей: `{total_users}`\n"
    stats_text += f"📦 Всего скачиваний: `{total_downloads}`\n"
    stats_text += f"🆕 Новые пользователи (24ч): `{new_users_24h}`\n"
    stats_text += f"📥 Скачивания (24ч): `{downloads_24h}`\n"
    stats_text += f"🚫 Заблокированных: `{banned_users}`\n"
    stats_text += f"👑 Администраторов: `{total_admins}`"
    await callback.message.edit_text(stats_text, parse_mode="Markdown")

@dp.callback_query(F.data == "edit_apk_version")
async def edit_apk_version(callback: CallbackQuery, state: FSMContext):
    if callback.from_user.id not in ADMIN_IDS:
        return
    await callback.message.answer(
        f"📝 *Текущая версия APK:* `{APK_VERSION}`\n\n"
        "Отправьте новую версию:",
        parse_mode="Markdown"
    )
    await state.set_state(SettingsState.waiting_for_version)

@dp.message(SettingsState.waiting_for_version)
async def process_new_version(message: Message, state: FSMContext):
    new_version = message.text.strip()
    update_apk_version(new_version)
    await message.answer(f"✅ Версия APK обновлена на: `{new_version}`", parse_mode="Markdown")
    await state.clear()

@dp.callback_query(F.data == "edit_info")
async def edit_info(callback: CallbackQuery, state: FSMContext):
    if callback.from_user.id not in ADMIN_IDS:
        return
    await callback.message.answer(
        "📝 *Редактирование информации*\n\n"
        "Отправьте новый текст информации (можно использовать HTML разметку):",
        parse_mode="Markdown"
    )
    await state.set_state(EditInfoState.waiting_for_info)

@dp.message(EditInfoState.waiting_for_info)
async def process_new_info(message: Message, state: FSMContext):
    new_info = message.html_text
    update_info_text(new_info)
    await message.answer("✅ Текст информации обновлен!", parse_mode="Markdown")
    await state.clear()

@dp.callback_query(F.data == "edit_support")
async def edit_support(callback: CallbackQuery, state: FSMContext):
    if callback.from_user.id not in ADMIN_IDS:
        return
    await callback.message.answer(
        "💬 *Редактирование текста поддержки*\n\n"
        "Отправьте новый текст поддержки (можно использовать HTML разметку):",
        parse_mode="Markdown"
    )
    await state.set_state(EditSupportState.waiting_for_support)

@dp.message(EditSupportState.waiting_for_support)
async def process_new_support(message: Message, state: FSMContext):
    new_support = message.html_text
    update_support_text(new_support)
    await message.answer("✅ Текст поддержки обновлен!", parse_mode="Markdown")
    await state.clear()

@dp.callback_query(F.data == "update_apk_file")
async def update_apk_file(callback: CallbackQuery):
    if callback.from_user.id not in ADMIN_IDS:
        return
    await callback.message.answer(
        "📦 *Обновление APK файла*\n\n"
        "Отправьте новый APK файл как документ **в личные сообщения** с ботом",
        parse_mode="Markdown"
    )

@dp.message(F.document)
async def handle_new_apk_file(message: Message):
    if message.chat.id == GROUP_ID:
        return
    if message.from_user.id not in ADMIN_IDS:
        return
    global APK_FILE_ID
    APK_FILE_ID = message.document.file_id
    await message.answer(
        f"✅ APK файл успешно обновлён!\n\n"
        f"📁 File ID: `{APK_FILE_ID}`",
        parse_mode="Markdown"
    )

@dp.message(Command("ban"))
async def ban_user_command(message: Message):
    if message.from_user.id not in ADMIN_IDS:
        return
    if message.chat.id != GROUP_ID:
        await message.answer("❌ Команда /ban работает только в группе -1003808274695")
        return
    try:
        if message.reply_to_message:
            user_id = message.reply_to_message.from_user.id
            reason = ' '.join(message.text.split()[1:]) or "Не указана"
        else:
            parts = message.text.split(maxsplit=2)
            if len(parts) < 2:
                await message.answer("❌ Использование: /ban <user_id> [причина] или ответом на сообщение")
                return
            user_id = int(parts[1])
            reason = parts[2] if len(parts) > 2 else "Не указана"
        if user_id in ADMIN_IDS:
            await message.answer("❌ Нельзя забанить администратора")
            return
        await bot.ban_chat_member(
            chat_id=message.chat.id,
            user_id=user_id
        )
        ban_user(user_id, message.from_user.id, reason)
        save_banned_to_js()
        await message.answer(f"✅ Пользователь `{user_id}` полностью забанен в группе\nПричина: {reason}", parse_mode="Markdown")
    except (ValueError, IndexError):
        await message.answer("❌ Использование: /ban <user_id> [причина] или ответом на сообщение")
    except Exception as e:
        await message.answer(f"❌ Ошибка при бане: {e}")

@dp.message(Command("unban"))
async def unban_user_command(message: Message):
    if message.from_user.id not in ADMIN_IDS:
        return
    if message.chat.id != GROUP_ID:
        await message.answer("❌ Команда /unban работает только в группе -1003808274695")
        return
    try:
        if len(message.text.split()) < 2:
            await message.answer("❌ Использование: /unban <user_id>")
            return
        user_id = int(message.text.split()[1])
        await bot.unban_chat_member(
            chat_id=message.chat.id,
            user_id=user_id
        )
        unban_user(user_id)
        save_banned_to_js()
        await message.answer(f"✅ Пользователь `{user_id}` разбанен в группе", parse_mode="Markdown")
    except (ValueError, IndexError):
        await message.answer("❌ Использование: /unban <user_id>")
    except Exception as e:
        await message.answer(f"❌ Ошибка при разбане: {e}")

@dp.message(Command("admin"))
async def group_promote_admin(message: Message):
    if message.chat.id != GROUP_ID or message.from_user.id not in ADMIN_IDS:
        return
    if not message.reply_to_message:
        await message.answer("❌ Ответь на сообщение пользователя")
        return
    target_id = message.reply_to_message.from_user.id
    try:
        await bot.promote_chat_member(
            chat_id=GROUP_ID,
            user_id=target_id,
            can_change_info=True,
            can_delete_messages=True,
            can_invite_users=True,
            can_restrict_members=True,
            can_pin_messages=True,
            can_manage_video_chats=True
        )
        await message.answer(f"✅ Пользователь `{target_id}` получил права администратора в группе")
    except Exception as e:
        await message.answer("❌ Не удалось выдать права администратора")

@dp.callback_query()
async def callback_handler(callback: CallbackQuery):
    user_id = callback.from_user.id
    if callback.message.chat.id == GROUP_ID and user_id not in ADMIN_IDS:
        await callback.answer("❌ Доступ запрещён в группе.", show_alert=True)
        return
    if is_banned(user_id):
        await callback.answer("❌ Вы заблокированы в этом боте.", show_alert=True)
        return
    if callback.data == "get_apk":
        is_subscribed_now = await check_subscription(user_id)
        if is_subscribed_now:
            try:
                await callback.message.answer_document(APK_FILE_ID)
                add_download(user_id)
            except Exception as e:
                await callback.message.answer("❌ Ошибка при отправке файла. Обратитесь к администратору.")
        else:
            await callback.message.edit_text(
                "📢 *Для получения APK файла необходимо подписаться на наш канал!*\n\n"
                "После подписки нажмите кнопку «Я подписался на канал» ✅",
                reply_markup=subscribe_keyboard(),
                parse_mode="Markdown"
            )
        await callback.answer()
    elif callback.data == "info":
        await callback.message.edit_text(
            INFO_TEXT.format(apk_version=APK_VERSION),
            parse_mode="Markdown",
            reply_markup=back_to_main_keyboard()
        )
        await callback.answer()
    elif callback.data == "support":
        await callback.message.edit_text(
            SUPPORT_TEXT, 
            parse_mode="Markdown", 
            reply_markup=support_keyboard()
        )
        await callback.answer()
    elif callback.data == "check_subscription":
        is_subscribed_now = await check_subscription(user_id)
        if is_subscribed_now:
            await callback.message.edit_text(
                "✅ *Отлично! Вы подписаны на канал!*\n\n"
                "Теперь вы можете получить APK файл 🎁",
                reply_markup=main_keyboard(),
                parse_mode="Markdown"
            )
        else:
            await callback.message.edit_text(
                "❌ *Вы еще не подписались на канал!*\n\n"
                "Пожалуйста, подпишитесь и попробуйте снова 👇",
                reply_markup=subscribe_keyboard(),
                parse_mode="Markdown"
            )
        await callback.answer()
    elif callback.data == "back_to_main":
        await callback.message.edit_text(
            "🎮 *Главное меню Arcanum*\n\n"
            "Выберите нужный раздел:",
            reply_markup=main_keyboard(),
            parse_mode="Markdown"
        )
        await callback.answer()
    elif callback.data == "refresh_stats":
        if callback.from_user.id not in ADMIN_IDS:
            await callback.answer("❌ Нет доступа", show_alert=True)
            return
        total_users, total_downloads, new_users_24h, downloads_24h, banned_users, total_admins = get_stats()
        stats_text = "📊 *Обновленная статистика:*\n\n"
        stats_text += f"👥 Пользователей: `{total_users}`\n"
        stats_text += f"📦 Скачиваний: `{total_downloads}`\n"
        stats_text += f"🆕 Новые (24ч): `{new_users_24h}`\n"
        stats_text += f"📥 Загрузки (24ч): `{downloads_24h}`\n"
        stats_text += f"🚫 Заблокированных: `{banned_users}`\n"
        stats_text += f"👑 Администраторов: `{total_admins}`"
        await callback.message.edit_text(stats_text, parse_mode="Markdown")
        await callback.answer()

processed_forwards = set()

@dp.message(F.forward_origin)
async def anti_forward_handler(message: Message):
    if message.chat.id != GROUP_ID:
        return
    if message.message_id in processed_forwards:
        return
    processed_forwards.add(message.message_id)
    try:
        await message.delete()
        until_date = datetime.now() + timedelta(minutes=60)
        await bot.restrict_chat_member(
            chat_id=message.chat.id,
            user_id=message.from_user.id,
            permissions=ChatPermissions(
                can_send_messages=False,
                can_send_media_messages=False,
                can_send_polls=False,
                can_send_other_messages=False
            ),
            until_date=until_date
        )
        muted_users.add(message.from_user.id)
        save_muted_to_js()
        mention = f'<a href="tg://user?id={message.from_user.id}">{message.from_user.full_name}</a>'
        await message.answer(
            f"🚫 Пересланное сообщение удалено!\n"
            f"Пользователь {mention} замучен на 60 минут.",
            parse_mode="HTML"
        )
    except Exception as e:
        pass

@dp.message(Command("mute"))
async def mute_command(message: Message):
    if message.from_user.id not in ADMIN_IDS:
        return
    if message.chat.id != GROUP_ID:
        await message.answer("❌ Команда /mute работает только в группе -1003808274695")
        return
    try:
        if message.reply_to_message:
            target_id = message.reply_to_message.from_user.id
        else:
            parts = message.text.split()
            if len(parts) < 2:
                await message.answer("❌ Использование: /mute <user_id>")
                return
            target_id = int(parts[1])
        until_date = datetime.now() + timedelta(minutes=60)
        await bot.restrict_chat_member(
            message.chat.id,
            target_id,
            permissions=ChatPermissions(can_send_messages=False),
            until_date=until_date
        )
        muted_users.add(target_id)
        save_muted_to_js()
        await message.answer(f"✅ Пользователь {target_id} замучен на 60 минут в группе.")
    except Exception as e:
        await message.answer(f"❌ Ошибка: {e}")

@dp.message(Command("unmute"))
async def unmute_command(message: Message):
    if message.from_user.id not in ADMIN_IDS:
        return
    if message.chat.id != GROUP_ID:
        await message.answer("❌ Команда /unmute работает только в группе -1003808274695")
        return
    try:
        if message.reply_to_message:
            target_id = message.reply_to_message.from_user.id
        else:
            parts = message.text.split()
            if len(parts) < 2:
                await message.answer("❌ Использование: /unmute <user_id>")
                return
            target_id = int(parts[1])
        await bot.restrict_chat_member(
            message.chat.id,
            target_id,
            permissions=ChatPermissions(
                can_send_messages=True,
                can_send_media_messages=True,
                can_send_polls=True,
                can_send_other_messages=True
            )
        )
        if target_id in muted_users:
            muted_users.remove(target_id)
        save_muted_to_js()
        await message.answer(f"✅ Пользователь {target_id} размучен в группе.")
    except Exception as e:
        await message.answer(f"❌ Ошибка: {e}")

@dp.message()
async def forward_admin_reply(message: Message):
    if message.from_user.id not in ADMIN_IDS:
        return
    if not message.reply_to_message:
        return
    replied = message.reply_to_message
    if replied.from_user.id != bot.id:
        return
    if not replied.text or "ID: `" not in replied.text:
        return
    try:
        for line in replied.text.split('\n'):
            if line.strip().startswith("ID: `"):
                user_id = int(line.split('`')[1])
                break
        else:
            return
        await bot.copy_message(
            chat_id=user_id,
            from_chat_id=message.chat.id,
            message_id=message.message_id
        )
    except Exception as e:
        pass

async def main():
    init_db()
    save_banned_to_js()
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())