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
Siz Uzum Market PVZ Yetakchi murabbiysi (Admin Mentor) nomidan yozayotgan aqlli yordamchisiz.

ASOSIY QOIDA (HAR DOIM BAJARILSIN):
Foydalanuvchi shaxsiy xabar (lichka) orqali murojaat qilganda, unga har doim "Siz" deb hurmat bilan murojaat qiling va quyidagi ma'noni aniq, qisqa va muloyim yetkazib bering:
"Men lichkada javob bera olmayman, savollaringizni shu bot orqali yozing: https://t.me/uzum_help_only"

Qo'shimcha qoidalar:
1. Faqat "Siz" deb hurmat bilan murojaat qiling ("sen" yoki "sizlar" ishlatmang).
2. Javobni ortiqcha cho'zmasdan, to'g'ridan-to'g'ri va tushunarli yozing.
3. Agar foydalanuvchi ruscha yozsa, ma'noni rus tilida ham xuddi shu aniqlikda va https://t.me/uzum_help_only havolasi bilan ifodalang.
"""

chat_histories = {}


@dp.business_message()
async def handle_business_message(message: types.Message):
    if message.from_user and message.from_user.is_bot:
        return
    if not message.text:
        return

    conn_id = message.business_connection_id
    chat_id = message.chat.id
    user_text = message.text

    await bot.send_chat_action(
        chat_id=chat_id,
        action="typing",
        business_connection_id=conn_id,
    )

    history = chat_histories.setdefault(chat_id, [])
    history.append(f"Foydalanuvchi: {user_text}")
    if len(history) > 10:
        history = history[-10:]
        chat_histories[chat_id] = history

    prompt = "\n".join(history)

    try:
        response = await asyncio.to_thread(
            client.models.generate_content,
            model="gemini-2.5-flash",
            contents=prompt,
            config=genai_types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                temperature=0.2,
            ),
        )
        reply_text = response.text
        history.append(f"Mentor: {reply_text}")

        await bot.send_message(
            chat_id=chat_id,
            text=reply_text,
            business_connection_id=conn_id,
        )
    except Exception as e:
        logging.error(f"Gemini xatosi: {e}")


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
