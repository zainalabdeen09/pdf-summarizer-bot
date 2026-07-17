import time
import base64
from openai import OpenAI
from config import OPENROUTER_API_KEY

client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=OPENROUTER_API_KEY,
)
TEXT_MODEL = "nvidia/nemotron-3-ultra-550b-a55b:free"
VISION_MODEL = "nvidia/nemotron-nano-12b-v2-vl:free"


def _chunk_text(text, max_chars=180000):
    if len(text) <= max_chars:
        return [text]
    chunks = []
    while text:
        chunks.append(text[:max_chars])
        text = text[max_chars:]
    return chunks


def _generate(prompt, retries=3):
    for attempt in range(retries):
        try:
            r = client.chat.completions.create(
                model=TEXT_MODEL,
                max_tokens=8192,
                messages=[{"role": "user", "content": prompt}],
            )
            return r.choices[0].message.content
        except Exception as e:
            if attempt < retries - 1:
                wait = (attempt + 1) * 5
                print(f"Retry {attempt + 1}/{retries} after {wait}s: {e}", flush=True)
                time.sleep(wait)
            else:
                raise


def _generate_with_images(prompt, image_paths, retries=3):
    content = [{"type": "text", "text": prompt}]
    for img_path in image_paths:
        with open(img_path, "rb") as f:
            img_data = base64.b64encode(f.read()).decode("utf-8")
        content.append({
            "type": "image_url",
            "image_url": {"url": f"data:image/png;base64,{img_data}"},
        })
    for attempt in range(retries):
        try:
            r = client.chat.completions.create(
                model=VISION_MODEL,
                max_tokens=8192,
                messages=[{"role": "user", "content": content}],
            )
            return r.choices[0].message.content
        except Exception as e:
            if attempt < retries - 1:
                wait = (attempt + 1) * 10
                print(f"Vision retry {attempt + 1}/{retries} after {wait}s: {e}", flush=True)
                time.sleep(wait)
            else:
                raise


def _combine_chunks(chunks, instruction):
    return "\n\n".join(_generate(f"{instruction}\n\n---\n\n{c}") for c in chunks)


def _estimate_mcq_count(text_length):
    w = text_length // 5
    if w < 1000: return 5
    if w < 5000: return 10
    if w < 15000: return 15
    return 20


ARABIC_SUMMARY_PROMPT = """أنت خبير في تلخيص المحتوى الأكاديمي بصيغة انفوجرافيك. قم بتلخيص صور الصفحات التالية بشكل كامل وشامل ومنسق وواضح يسهل الحفظ والفهم.

هذه صور من عرض محاضرة (slides). اقرأ النص من كل صورة وقم بتلخيصه.

تعليمات صارمة:
- تأكد أنك تغطي كامل محتوى الصور من البداية للنهاية - لا تترك أي شريحة أو نقطة مهمة
- اذكر كل النقاط الرئيسية والمفاهيم الأساسية والمعادلات والأمثلة
- تجاهل معلومات العنوان مثل اسم الدكتور واسم المادّة ورقم المحاضرة والجامعة

تنسيق انفوجرافيك - اتبع هذه القواعد بالضبط:
1. ابدأ بـ "ملخص سريع" - أهم 3-5 نقاط بجمل مختصرة جداً جداً
2. كل قسم يبدأ بعنوان فرعي ويحتوي نقاط متسلسلة - لا فقرات طويلة
3. استخدم جداول مقارنة لمفاهيم متقاربة
4. اختم بـ "نقاط سريعة للمراجعة" - أكثر من 10 نقاط مختصرة في bullet list
5. كل نقطة سطر أو سطرين بحد أقصى - لا فقرات نصية طويلة أبداً

الصور:"""

ENGLISH_SUMMARY_PROMPT = """You are an expert in academic content summarization in infographic style. Summarize the following slide images COMPLETELY and THOROUGHLY.

These are slides from a lecture. Read the text from each image and summarize it.

Strict instructions:
- Cover ALL content from ALL slides - do NOT skip any slide or point
- Mention ALL key points, formulas, concepts, and examples
- Ignore header/title information like professor names, course names, or lecture numbers

Infographic-style formatting:
1. Start with "Quick Overview" - top 3-5 most important points in very short sentences
2. Every section has a subheading followed by numbered/bulleted points - NO long paragraphs
3. Use comparison tables for related concepts
4. End with "Quick Review Points" - more than 10 concise bullet points
5. Each point is 1-2 lines max - never write long paragraphs

The images:"""

MCQ_PROMPT_TEMPLATE_FROM_IMAGES = """Create exactly {count} Multiple Choice Questions (MCQ) based on the following slide images.

These are slides from a lecture. Read the text from each image and create questions.

Rules:
- Create exactly {count} questions
- Each question has 4 options (A, B, C, D)
- One correct answer per question
- Cover ALL different slides - not just the first ones
- Questions should span across ALL topics in the slides
- Vary difficulty levels (easy, medium, hard)
- Format: Q1: [Question] A) [Option] B) [Option] C) [Option] D) [Option] Answer: [Correct Letter]
The images:"""


def summarize_arabic(text, image_paths=None):
    if image_paths:
        return _generate_with_images(ARABIC_SUMMARY_PROMPT, image_paths)
    chunks = _chunk_text(text)
    if len(chunks) == 1:
        return _generate(f"{ARABIC_SUMMARY_PROMPT}\n\n{text}")
    return _combine_chunks(chunks, ARABIC_SUMMARY_PROMPT)


def summarize_english(text, image_paths=None):
    if image_paths:
        return _generate_with_images(ENGLISH_SUMMARY_PROMPT, image_paths)
    chunks = _chunk_text(text)
    if len(chunks) == 1:
        return _generate(f"{ENGLISH_SUMMARY_PROMPT}\n\n{text}")
    return _combine_chunks(chunks, ENGLISH_SUMMARY_PROMPT)


def generate_mcq(text, image_paths=None):
    count = _estimate_mcq_count(len(text))
    if image_paths:
        prompt = MCQ_PROMPT_TEMPLATE_FROM_IMAGES.format(count=count)
        return _generate_with_images(prompt, image_paths)
    prompt = MCQ_PROMPT_TEMPLATE.format(count=count)
    chunks = _chunk_text(text)
    if len(chunks) == 1:
        return _generate(f"{prompt}\n\n{text}")
    return _combine_chunks(chunks, prompt)
