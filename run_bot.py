import os, sys
from pathlib import Path
from dotenv import load_dotenv

os.chdir(Path(__file__).parent)
load_dotenv(".env")

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
API_ID = int(os.getenv("API_ID"))
API_HASH = os.getenv("API_HASH")
GEMINI_KEY = os.getenv("GEMINI_API_KEY")

from google import genai
client = genai.Client(api_key=GEMINI_KEY)
MODEL = "gemini-2.5-flash"

import pdfplumber, tempfile, json
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.enums import TA_RIGHT, TA_LEFT

def extract_text(pdf_path):
    with pdfplumber.open(pdf_path) as pdf:
        return "\n\n".join([p.extract_text() or "" for p in pdf.pages])

def ask(prompt):
    r = client.models.generate_content(model=MODEL, contents=prompt)
    return r.text

def make_pdf(text, path, title):
    doc = SimpleDocTemplate(path, pagesize=A4)
    s = getSampleStyleSheet()
    elems = [Paragraph(title, s["Title"]), Spacer(1,20)]
    for line in text.split("\n"):
        if line.strip():
            elems.append(Paragraph(line.strip(), s["Normal"]))
    doc.build(elems)

from pyrogram import Client, filters
from pyrogram.enums import ParseMode
from pyrogram.types import Message
import asyncio

app = Client("prime_bot", api_id=API_ID, api_hash=API_HASH, bot_token=TOKEN)

LIVE_DIR = Path(__file__).parent / "live"
LIVE_DIR.mkdir(exist_ok=True)

@app.on_message(filters.command("start"))
async def start(client, message):
    await message.reply_text("أهلاً! أرسل لي PDF وسأرسل لك:\n1- ملخص عربي\n2- ملخص إنجليزي\n3- اسئلة MCQ", parse_mode=ParseMode.MARKDOWN)

@app.on_message(filters.document)
async def handle_doc(client, message):
    doc = message.document
    if doc.mime_type != "application/pdf":
        return
    if doc.file_size > 45 * 1024 * 1024:
        await message.reply("⚠️ الحجم يتجاوز 45MB")
        return
    msg = await message.reply("📥 جاري التحميل...")
    path = str(LIVE_DIR / f"{message.from_user.id}.pdf")
    await client.download_media(message, file_name=path)
    await msg.edit_text("📄 جاري استخراج النص...")
    try:
        text = extract_text(path)
        if not text.strip():
            await msg.edit_text("❌ الملف لا يحتوي نص")
            return
        await msg.edit_text("🤖 جاري التلخيص...")
        ar = await asyncio.to_thread(ask, f"لخص النص التالي بالعربية بشكل منسق يسهل الحفظ والفهم، استخدم جداول وعناوين:\n\n{text[:800000]}")
        ar_ = str(LIVE_DIR / f"{message.from_user.id}_ar.pdf")
        make_pdf(ar, ar_, "ملخص بالعربية")
        await msg.edit_text("🇬🇧 جاري التلخيص بالانكليزي...")
        en = await asyncio.to_thread(ask, f"Summarize in English with tables and clear formatting:\n\n{text[:800000]}")
        en_ = str(LIVE_DIR / f"{message.from_user.id}_en.pdf")
        make_pdf(en, en_, "English Summary")
        await msg.edit_text("📝 جاري إنشاء الاسئلة...")
        w = len(text)//5
        c = 5 if w<1000 else 10 if w<5000 else 15 if w<15000 else 20
        mcq_text = await asyncio.to_thread(ask, f"Create {c} MCQ questions from the text, each with 4 options and answer:\n\n{text[:800000]}")
        mcq_ = str(LIVE_DIR / f"{message.from_user.id}_mcq.pdf")
        make_pdf(mcq_text, mcq_, "MCQ Questions")
        await msg.edit_text("📤 جاري الإرسال...")
        await client.send_document(message.chat.id, ar_, caption="🇸🇦 ملخص بالعربية")
        await client.send_document(message.chat.id, en_, caption="🇬🇧 English Summary")
        await client.send_document(message.chat.id, mcq_, caption="📝 MCQ Questions")
        await msg.edit_text("✅ تم!")
    except Exception as e:
        await msg.edit_text(f"❌ خطأ: {e}")
    finally:
        for f in path, ar_, en_, mcq_:
            try: os.remove(f)
            except: pass

print("⚡ PrimePDF Bot Started!")
app.run()
