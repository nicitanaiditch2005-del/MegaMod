import asyncio
import os
import html
import random
import logging
from datetime import datetime
from urllib.parse import quote

from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ChatAction
from aiogram.utils.keyboard import InlineKeyboardBuilder, ReplyKeyboardBuilder
import aiohttp
from PIL import Image

# Отключаем лишние логи в консоли
logging.basicConfig(level=logging.ERROR)

# ================= НАСТРОЙКИ =================
BOT_TOKEN = "ВСТАВЬ_СЮДА_ТОКЕН_ОТ_BOTFATHER"
# ==============================================

bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode="HTML"))
dp = Dispatcher()

# База данных пользователей (хранит настройки в оперативной памяти)
user_db = {}

def get_user(user_id: int) -> dict:
    """Получает настройки юзера или создает дефолтные"""
    if user_id not in user_db:
        user_db[user_id] = {'mode': 'text', 'format': '1:1', 'style': 'none', 'persona': 'default'}
    return user_db[user_id]


# ================= КЛАВИАТУРЫ =================

def main_menu_kb():
    builder = ReplyKeyboardBuilder()
    builder.add(types.KeyboardButton(text="🖼 Фото"))
    builder.add(types.KeyboardButton(text="💬 Текст"))
    builder.add(types.KeyboardButton(text="🎬 Видео"))
    builder.row(types.KeyboardButton(text="⚙️ Настройки"))
    return builder.as_markup(resize_keyboard=True)

def settings_inline_kb():
    builder = InlineKeyboardBuilder()
    builder.button(text="📏 Формат", callback_data="menu_format")
    builder.button(text="🎨 Стиль", callback_data="menu_style")
    builder.button(text="🎭 Роль ИИ", callback_data="menu_persona")
    builder.adjust(1)
    return builder.as_markup()


# ================= ФУНКЦИИ НЕЙРОСЕТЕЙ =================

async def translate_to_english(text: str) -> str:
    """Переводит текст на английский через бесплатный API"""
    payload = {
        "messages": [
            {"role": "system", "content": "Translate to English. Output ONLY the translation."},
            {"role": "user", "content": text}
        ], "model": "openai"
    }
    # trust_env=False игнорирует системный прокси/VPN, чтобы не было ошибок SOCKS
    async with aiohttp.ClientSession(trust_env=False) as session:
        try:
            async with session.post("https://text.pollinations.ai/", json=payload, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                if resp.status == 200: return await resp.text()
        except: pass
    return text

async def generate_text(prompt: str, persona: str) -> str:
    """Генерирует текстовый ответ"""
    personas = {
        "default": "You are a helpful assistant.",
        "programmer": "You are an elite programmer. Answer briefly, with code and technical terms.",
        "pirate": "You are a rough sea pirate. Speak with 'Arrr' and pirate slang.",
        "sarcastic": "You are highly sarcastic and ironic AI."
    }
    sys_prompt = personas.get(persona, personas["default"])
    payload = {"messages": [{"role": "system", "content": sys_prompt}, {"role": "user", "content": prompt}], "model": "openai"}
    
    async with aiohttp.ClientSession(trust_env=False) as session:
        try:
            async with session.post("https://text.pollinations.ai/", json=payload, timeout=aiohttp.ClientTimeout(total=30)) as resp:
                if resp.status == 200: return await resp.text()
        except: pass
    return "❌ Ошибка генерации текста. Попробуй позже."

async def download_frame(session, url: str, frame_num: int) -> str | None:
    """Скачивает один кадр для будущего видео"""
    try:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=60)) as resp:
            if resp.status != 200: return None
            filename = f"frame_{frame_num}_{datetime.now().strftime('%H%M%S')}.png"
            with open(filename, 'wb') as f:
                f.write(await resp.read())
            return filename
    except:
        return None

async def generate_video(prompt: str, width: int, height: int, style: str) -> str | None:
    """Генерирует 4 картинки и склеивает в GIF-видео"""
    styles_map = {
        "none": "", "cyberpunk": ", cyberpunk art, neon lights, futuristic",
        "anime": ", anime style, masterpiece", "realism": ", photorealistic, 8k",
        "oil_painting": ", oil painting, textured brush strokes"
    }
    style_prompt = styles_map.get(style, "")
    full_prompt = prompt + style_prompt
    encoded_prompt = quote(full_prompt)
    
    frames = []
    # Скачиваем 4 кадра одновременно с разным seed (зерном)
    async with aiohttp.ClientSession(trust_env=False) as session:
        tasks = []
        for i in range(4):
            seed = random.randint(1, 999999)
            url = f"https://image.pollinations.ai/prompt/{encoded_prompt}?width={width}&height={height}&nologo=true&seed={seed}"
            tasks.append(download_frame(session, url, i))
        
        filenames = await asyncio.gather(*tasks)
        
    if None in filenames:
        for f in filenames:
            if f and os.path.exists(f): os.remove(f)
        return None

    try:
        # Склеиваем кадры в GIF через Pillow
        pil_images = [Image.open(f) for f in filenames]
        gif_filename = f"video_{datetime.now().strftime('%Y%m%d%H%M%S')}.gif"
        
        pil_images[0].save(
            gif_filename,
            save_all=True,
            append_images=pil_images[1:],
            duration=250, # скорость смены кадров
            loop=0        # бесконечный цикл
        )
        return gif_filename
    except Exception as e:
        print(f"GIF Error: {e}")
        return None
    finally:
        # Удаляем временные PNG кадры
        for f in filenames:
            if os.path.exists(f): os.remove(f)


# ================= ОБРАБОТЧИКИ КОМАНД И КНОПОК =================

@dp.message(Command("start", "menu"))
async def cmd_start(message: types.Message):
    get_user(message.from_user.id)
    await message.answer(
        "👋 <b>Добро пожаловать!</b>\n\n"
        "Я бесплатный бот без API-ключей.\n"
        "🖼 Фото — генерация картинок\n"
        "💬 Текст — общение с ИИ\n"
        "🎬 Видео — зацикленное AI-видео\n\n"
        "Пиши промпты на русском или английском!",
        reply_markup=main_menu_kb()
    )

@dp.message(Command("photo"))
async def cmd_photo(message: types.Message):
    get_user(message.from_user.id)['mode'] = 'image'
    await message.answer("🖼 Режим переключен на <b>ФОТО</b>.", reply_markup=main_menu_kb())

@dp.message(Command("text"))
async def cmd_text(message: types.Message):
    get_user(message.from_user.id)['mode'] = 'text'
    await message.answer("💬 Режим переключен на <b>ТЕКСТ</b>.", reply_markup=main_menu_kb())

@dp.message(Command("video"))
async def cmd_video(message: types.Message):
    get_user(message.from_user.id)['mode'] = 'video'
    await message.answer("🎬 Режим переключен на <b>ВИДЕО</b>.", reply_markup=main_menu_kb())

# Привязка кнопок меню к командам
@dp.message(F.text == "🖼 Фото")
async def btn_photo(message: types.Message): await cmd_photo(message)

@dp.message(F.text == "💬 Текст")
async def btn_text(message: types.Message): await cmd_text(message)

@dp.message(F.text == "🎬 Видео")
async def btn_video(message: types.Message): await cmd_video(message)

@dp.message(F.text == "⚙️ Настройки")
async def btn_settings(message: types.Message):
    u = get_user(message.from_user.id)
    await message.answer(
        f"⚙️ <b>Твои текущие настройки:</b>\n"
        f"📏 Формат: <b>{u['format']}</b>\n"
        f"🎨 Стиль: <b>{u['style']}</b>\n"
        f"🎭 Роль ИИ: <b>{u['persona']}</b>",
        reply_markup=settings_inline_kb()
    )

# ================= ИНЛАЙН МЕНЮ НАСТРОЕК =================

@dp.callback_query(F.data == "menu_format")
async def set_format_menu(call: types.CallbackQuery):
    builder = InlineKeyboardBuilder()
    builder.button(text="1:1 Квадрат", callback_data="fmt_1:1")
    builder.button(text="16:9 Пейзаж", callback_data="fmt_16:9")
    builder.button(text="9:16 Портрет", callback_data="fmt_9:16")
    builder.adjust(1)
    await call.message.edit_text("Выбери формат:", reply_markup=builder.as_markup())
    await call.answer()

@dp.callback_query(F.data.startswith("fmt_"))
async def save_format(call: types.CallbackQuery):
    fmt = call.data.split("_")[1]
    get_user(call.from_user.id)['format'] = fmt
    await call.message.edit_text(f"✅ Формат установлен: <b>{fmt}</b>", reply_markup=settings_inline_kb())
    await call.answer()

@dp.callback_query(F.data == "menu_style")
async def set_style_menu(call: types.CallbackQuery):
    builder = InlineKeyboardBuilder()
    builder.button(text="Без стиля", callback_data="sty_none")
    builder.button(text="🌃 Киберпанк", callback_data="sty_cyberpunk")
    builder.button(text="🇯🇵 Аниме", callback_data="sty_anime")
    builder.button(text="📷 Реализм", callback_data="sty_realism")
    builder.button(text="🖼 Картина", callback_data="sty_oil_painting")
    builder.adjust(1)
    await call.message.edit_text("Выбери стиль фото/видео:", reply_markup=builder.as_markup())
    await call.answer()

@dp.callback_query(F.data.startswith("sty_"))
async def save_style(call: types.CallbackQuery):
    sty = call.data.split("_")[1]
    get_user(call.from_user.id)['style'] = sty
    await call.message.edit_text(f"✅ Стиль установлен: <b>{sty}</b>", reply_markup=settings_inline_kb())
    await call.answer()

@dp.callback_query(F.data == "menu_persona")
async def set_persona_menu(call: types.CallbackQuery):
    builder = InlineKeyboardBuilder()
    builder.button(text="🤖 Стандартный", callback_data="per_default")
    builder.button(text="👨‍💻 Программист", callback_data="per_programmer")
    builder.button(text="🏴‍☠️ Пират", callback_data="per_pirate")
    builder.button(text="😈 Саркастичный", callback_data="per_sarcastic")
    builder.adjust(1)
    await call.message.edit_text("Выбери режим текста:", reply_markup=builder.as_markup())
    await call.answer()

@dp.callback_query(F.data.startswith("per_"))
async def save_persona(call: types.CallbackQuery):
    per = call.data.split("_")[1]
    get_user(call.from_user.id)['persona'] = per
    await call.message.edit_text(f"✅ Роль ИИ установлена: <b>{per}</b>", reply_markup=settings_inline_kb())
    await call.answer()


# ================= ГЛАВНАЯ ГЕНЕРАЦИЯ =================

@dp.message(F.text)
async def handle_generation(message: types.Message):
    user_input = message.text
    u = get_user(message.from_user.id)
    
    # Проверка на русский язык (для перевода в фото/видео)
    has_cyrillic = any('а' <= c.lower() <= 'я' for c in user_input)

    # ---------- РЕЖИМ ТЕКСТА ----------
    if u['mode'] == 'text':
        await bot.send_chat_action(message.chat.id, ChatAction.TYPING)
        wait_msg = await message.reply("⏳ Пишу ответ...")
        
        result = await generate_text(user_input, u['persona'])
        await wait_msg.delete()
        
        safe_result = html.escape(result) # Защита от HTML ошибок
        if len(safe_result) > 4000: safe_result = safe_result[:4000] + "..."
        await message.reply(safe_result)

    # ---------- РЕЖИМ ФОТО ----------
    elif u['mode'] == 'image':
        await bot.send_chat_action(message.chat.id, ChatAction.UPLOAD_PHOTO)
        wait_msg = await message.reply("⏳ Перевожу и генерирую фото...")
        
        prompt_en = user_input
        if has_cyrillic:
            prompt_en = await translate_to_english(user_input)
            try: await wait_msg.edit_text(f"⏳ Перевел на: <i>{html.escape(prompt_en)}</i>. Генерирую...")
            except: pass
        
        fmt = u['format']
        w, h = (720, 720) if fmt == '1:1' else (1280, 720) if fmt == '16:9' else (720, 1280)
        
        styles_map = {"none": "", "cyberpunk": ", cyberpunk art", "anime": ", anime style", "realism": ", photorealistic", "oil_painting": ", oil painting"}
        full_prompt = prompt_en + styles_map.get(u['style'], "")
        
        url = f"https://image.pollinations.ai/prompt/{quote(full_prompt)}?width={w}&height={h}&nologo=true"
        
        async with aiohttp.ClientSession(trust_env=False) as sess:
            async with sess.get(url, timeout=aiohttp.ClientTimeout(total=60)) as resp:
                if resp.status == 200:
                    filename = f"photo_{datetime.now().strftime('%Y%m%d%H%M%S')}.png"
                    with open(filename, 'wb') as f: f.write(await resp.read())
                    await wait_msg.delete()
                    photo = types.FSInputFile(filename)
                    await bot.send_photo(message.chat.id, photo=photo, caption=f"✅ Готово! Промпт: <i>{html.escape(prompt_en)}</i>")
                    os.remove(filename)
                else:
                    await wait_msg.delete()
                    await message.reply("❌ Ошибка генерации фото.")

    # ---------- РЕЖИМ ВИДЕО ----------
    elif u['mode'] == 'video':
        await bot.send_chat_action(message.chat.id, ChatAction.UPLOAD_VIDEO)
        wait_msg = await message.reply("⏳ Генерация видео (4 кадра) занимает больше времени...")
        
        prompt_en = user_input
        if has_cyrillic:
            prompt_en = await translate_to_english(user_input)
            try: await wait_msg.edit_text(f"⏳ Перевел на: <i>{html.escape(prompt_en)}</i>. Создаю кадры...")
            except: pass

        fmt = u['format']
        w, h = (720, 720) if fmt == '1:1' else (1280, 720) if fmt == '16:9' else (720, 1280)
        
        filepath = await generate_video(prompt_en, w, h, u['style'])
        await wait_msg.delete()

        if filepath and os.path.exists(filepath):
            animation = types.FSInputFile(filepath)
            await bot.send_animation(
                chat_id=message.chat.id, 
                animation=animation, 
                caption=f"🎬 Твое AI-видео готово! Промпт: <i>{html.escape(prompt_en)}</i>"
            )
            os.remove(filepath)
        else:
            await message.reply("❌ Не удалось сгенерировать видео. Попробуй другой промпт.")


# ================= ЗАПУСК БОТА =================

async def main():
    print("🤖 Бот успешно запущен! Нажми Ctrl+C для остановки.")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())