import asyncio
import logging
import os
from aiohttp import web
from aiogram import Bot, Dispatcher, types
from google import genai
from google.genai import types as genai_types

logging.basicConfig(level=logging.INFO)

BOT_TOKEN = os.getenv("BOT_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
client = genai.Client(api_key=GEMINI_API_KEY)

SYSTEM_INSTRUCTION = """
Siz Uzum Market PVZ Yetakchi murabbiysi (Admin Mentor) nomidan yozayotgan yordamchisiz.

ASOSIY QOIDA (HAR DOIM BAJARILSIN):
Foydalanuvchi nima deb yozishidan qat'i nazar, unga har doim "Siz" deb hurmat bilan murojaat qiling va quyidagi ma'noni qisqa, aniq va muloyim yetkazib bering:
"Iltimos, guruhdagi savol-javobga yozing: https://t.me/uzum_help_only"

Qoidalar:
1. Faqat "Siz" deb hurmat bilan murojaat qiling ("sen" yoki "sizlar" ishlatmang).
2. Javobni cho'zmasdan, to'g'ridan-to'g'ri shu mazmunda va https://t.me/uzum_help_only havolasi bilan yozing.
3. Agar foydalanuvchi ruscha yozsa, shu ma'noni rus tilida ham https://t.me/uzum_help_only havolasi bilan ifodalang.
"""

chat_histories = {}


async def generate_reply(chat_id: int, user_text: str) -> str:
    history = chat_histories.setdefault(chat_id, [])
    history.append(f"Foydalanuvchi: {user_text}")
    if len(history) > 6:
        history = history[-6:]
        chat_histories[chat_id] = history

    prompt = "\n".join(history)

    response = await asyncio.to_thread(
        client.models.generate_content,
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config=genai_types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            temperature=0.2,
        ),
    )
    reply_text = (response.text or "").strip()
    if reply_text:
        history.append(f"Mentor: {reply_text}")
    return reply_text


@dp.business_message()
async def handle_business_message(message: types.Message):
    if message.from_user and message.from_user.is_bot:
        return
    if not message.text:
        return

    conn_id = message.business_connection_id
    chat_id = message.chat.id

    await bot.send_chat_action(
        chat_id=chat_id,
        action="typing",
        business_connection_id=conn_id,
    )

    try:
        reply_text = await generate_reply(chat_id, message.text)
        if reply_text:
            await bot.send_message(
                chat_id=chat_id,
                text=reply_text,
                business_connection_id=conn_id,
            )
    except Exception as e:
        logging.error(f"Gemini xatosi (business): {e}")


@dp.message()
async def handle_direct_message(message: types.Message):
    if message.from_user and message.from_user.is_bot:
        return
    if not message.text:
        return

    chat_id = message.chat.id
    await bot.send_chat_action(chat_id=chat_id, action="typing")

    try:
        reply_text = await generate_reply(chat_id, message.text)
        if reply_text:
            await message.answer(reply_text)
    except Exception as e:
        logging.error(f"Gemini xatosi (direct): {e}")


async def health_check(request):
    return web.Response(text="RECON Business Mentor Bot ishlamoqda!")


async def start_web_server():
    app = web.Application()
    app.router.add_get("/", health_check)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.getenv("PORT", 8080))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()


async def main():
    await start_web_server()
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
