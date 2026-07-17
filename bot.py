import os
import glob
import asyncio
from pyrogram import Client, filters
from pyrogram.types import Message
from pyrogram.enums import ParseMode

from config import TELEGRAM_BOT_TOKEN, ADMIN_USERNAME, MAX_FILE_SIZE_BYTES, TEMP_DIR, API_ID, API_HASH
from pdf_handler import extract_text_from_pdf, extract_page_images, get_pdf_info
from ai_summarizer import summarize_arabic, summarize_english, generate_mcq
from pdf_generator import generate_pdf


app = Client(
    "pdf_summarizer_bot",
    api_id=API_ID,
    api_hash=API_HASH,
    bot_token=TELEGRAM_BOT_TOKEN,
)

user_langs: dict[int, str] = {}


@app.on_message(filters.command("start"))
async def start_handler(client: Client, message: Message):
    await message.reply_text(
        "مرحباً! 👋\n\n"
        "أنا بوت تلخيص ملفات PDF بالذكاء الاصطناعي.\n\n"
        "**طريقة الاستخدام:**\n"
        "1. أرسل لي ملف PDF\n"
        "2. سأحلل الملف وأرسل لك:\n"
        "   - ملخص بالعربية 🇸🇦\n"
        "   - ملخص بالإنجليزية 🇬🇧\n"
        "   - اسئلة MCQ 📝\n\n"
        "**أوامر البوت:**\n"
        "/start - بدء البوت\n"
        "/help - المساعدة\n"
        "/lang - تغيير لغة التلخيص\n\n"
        "💡 للمساعدة أو تطوير البوت تواصل مع المشرف: @za_c10\n",
        parse_mode=ParseMode.MARKDOWN,
    )


@app.on_message(filters.command("help"))
async def help_handler(client: Client, message: Message):
    await message.reply_text(
        "**المساعدة**\n\n"
        "فقط أرسل ملف PDF وسأقوم بتحليله تلقائياً.\n\n"
        "**الملخص يتضمن:**\n"
        "- ملخص بالعربية\n"
        "- ملخص بالإنجليزية\n"
        "- اسئلة MCQ (عدد تلقائي حسب حجم الملف)\n\n"
        "**ملاحظات:**\n"
        f"- الحد الأقصى لحجم الملف: {MAX_FILE_SIZE_BYTES // (1024*1024)}MB\n"
        "- الملفات المدعومة: PDF فقط\n"
        "- يدعم ملفات الشرائح (Slides) والمسح الضوئي\n",
        parse_mode=ParseMode.MARKDOWN,
    )


@app.on_message(filters.command("lang"))
async def lang_handler(client: Client, message: Message):
    await message.reply_text(
        "اختر لغة التلخيص:\n\n"
        "1️⃣ عربي + انجليزي (الافتراضي)\n"
        "2️⃣ عربي فقط\n"
        "3️⃣ انجليزي فقط\n\n"
        "أرسل الرقم المطلوب:",
    )


@app.on_message(filters.command("admin") & filters.user(ADMIN_USERNAME))
async def admin_handler(client: Client, message: Message):
    await message.reply_text(
        "**أوامر المشرف:**\n\n"
        "/stats - إحصائيات البوت\n",
        parse_mode=ParseMode.MARKDOWN,
    )


@app.on_message(filters.command("stats") & filters.user(ADMIN_USERNAME))
async def stats_handler(client: Client, message: Message):
    user_count = len(user_langs)
    await message.reply_text(
        f"**إحصائيات البوت:**\n\n"
        f"- عدد المستخدمين: {user_count}\n",
        parse_mode=ParseMode.MARKDOWN,
    )


@app.on_message(filters.document)
async def pdf_handler(client: Client, message: Message):
    user_id = message.from_user.id
    document = message.document

    if document.mime_type != "application/pdf":
        return

    if document.file_size > MAX_FILE_SIZE_BYTES:
        await message.reply_text(
            f"⚠️ حجم الملف يتجاوز الحد الأقصى ({MAX_FILE_SIZE_BYTES // (1024*1024)}MB).\n"
            f"حجم الملف الحالي: {document.file_size / (1024*1024):.1f}MB"
        )
        return

    status_msg = await message.reply_text("📥 جاري تحميل الملف...")

    image_paths = []
    try:
        file_path = os.path.join(TEMP_DIR, f"{user_id}_{document.file_name}")
        await client.download_media(message, file_name=file_path)

        await status_msg.edit_text("📄 جاري تحليل الملف...")

        pdf_info = get_pdf_info(file_path)
        text = extract_text_from_pdf(file_path)

        use_vision = text.startswith("[PAGE_IMAGE:")
        if use_vision:
            image_paths = [t.split(":")[1].rstrip("]") for t in text.split("\n") if t.startswith("[PAGE_IMAGE:")]
            text_for_count = f"{len(image_paths)} slides"
            await status_msg.edit_text(
                f"✅ تم تحليل الملف!\n"
                f"- عدد الصفحات: {pdf_info['pages']}\n"
                f"- حجم الملف: {pdf_info['size_mb']:.1f}MB\n"
                f"- نوع الملف: شرائح (Slides) 📊\n\n"
                f"🤖 جاري التلخيص بالذكاء الاصطناعي..."
            )
        else:
            word_count = len(text.split())
            if word_count < 50:
                await status_msg.edit_text(
                    "⚠️ النص المستخرج قصير جداً.\n"
                    "جاري تحويل الصفحات إلى صور للتحليل..."
                )
                image_paths = extract_page_images(file_path)
                use_vision = True
                text_for_count = f"{len(image_paths)} slides"
            else:
                text_for_count = f"~{word_count:,} كلمة"
                await status_msg.edit_text(
                    f"✅ تم استخراج النص بنجاح!\n"
                    f"- عدد الصفحات: {pdf_info['pages']}\n"
                    f"- حجم الملف: {pdf_info['size_mb']:.1f}MB\n"
                    f"- عدد الكلمات: {text_for_count}\n\n"
                    f"🤖 جاري التلخيص بالذكاء الاصطناعي..."
                )

        await status_msg.edit_text("🇸🇦 جاري إنشاء الملخص بالعربية...")
        arabic_summary = await asyncio.to_thread(
            summarize_arabic, text if not use_vision else "", image_paths if use_vision else None
        )
        arabic_path = os.path.join(TEMP_DIR, f"{user_id}_summary_ar.pdf")
        generate_pdf(arabic_summary, arabic_path, "ملخص الملف", is_arabic=True)

        await status_msg.edit_text("🇬🇧 جاري إنشاء الملخص بالإنجليزية...")
        english_summary = await asyncio.to_thread(
            summarize_english, text if not use_vision else "", image_paths if use_vision else None
        )
        english_path = os.path.join(TEMP_DIR, f"{user_id}_summary_en.pdf")
        generate_pdf(english_summary, english_path, "File Summary", is_arabic=False)

        await status_msg.edit_text("📝 جاري إنشاء اسئلة MCQ...")
        mcq_text = await asyncio.to_thread(
            generate_mcq, text if not use_vision else "", image_paths if use_vision else None
        )
        mcq_path = os.path.join(TEMP_DIR, f"{user_id}_mcq.pdf")
        generate_pdf(mcq_text, mcq_path, "MCQ Questions", is_arabic=False, is_mcq=True)

        await status_msg.edit_text("📤 جاري إرسال الملفات...")

        await client.send_document(
            chat_id=message.chat.id,
            document=arabic_path,
            caption="🇸🇦 الملخص بالعربية",
        )

        await client.send_document(
            chat_id=message.chat.id,
            document=english_path,
            caption="🇬🇧 Summary in English",
        )

        await client.send_document(
            chat_id=message.chat.id,
            document=mcq_path,
            caption="📝 MCQ Questions",
        )

        await status_msg.edit_text("✅ تم الانتهاء بنجاح!")

    except Exception as e:
        await status_msg.edit_text(f"❌ حدث خطأ: {str(e)}")
    finally:
        for f in glob.glob(os.path.join(TEMP_DIR, f"{user_id}*")):
            try:
                os.remove(f)
            except Exception:
                pass


if __name__ == "__main__":
    print("Bot is starting...")
    app.run()
