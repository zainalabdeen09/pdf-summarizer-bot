import time
from openai import OpenAI
from config import OPENROUTER_API_KEY

client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=OPENROUTER_API_KEY,
)
MODEL = "tencent/hy3:free"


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
                model=MODEL,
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


def _combine_chunks(chunks, instruction):
    return "\n\n".join(_generate(f"{instruction}\n\n---\n\n{c}") for c in chunks)


def _estimate_mcq_count(text_length):
    w = text_length // 5
    if w < 1000: return 5
    if w < 5000: return 10
    if w < 15000: return 15
    return 20


ARABIC_SUMMARY_PROMPT = """أنت خبير في تلخيص المحتوى الأكاديمي بصيغة انفوجرافيك. قم بتلخيص النص التالي بشكل كامل وشامل ومنسق وواضح يسهل الحفظ والفهم.

تعليمات صارمة:
- تأكد أنك تغطي كامل محتوى النص من البداية للنهاية - لا تترك أي قسم أو نقطة مهمة
- اذكر كل النقاط الرئيسية والمفاهيم الأساسية مع التفاصيل
- تجاهل معلومات العنوان مثل اسم الدكتور واسم المادّة ورقم المحاضرة

تنسيق انفوجرافيك - اتبع هذه القواعد بالضبط:
1. ابدأ بـ "ملخص سريع" - أهم 3-5 نقاط بجمل مختصرة جداً جداً
2. كل قسم يبدأ بعنوان فرعي ويحتوي نقاط متسلسلة - لا فقرات طويلة
3. استخدم جداول مقارنة لمفاهيم متقاربة
4. اختم بـ "نقاط سريعة للمراجعة" - أكثر من 10 نقاط مختصرة في bullet list
5. كل نقطة سطر أو سطرين بحد أقصى - لا فقرات نصية طويلة أبداً

النص المراد تلخيصه:"""

ENGLISH_SUMMARY_PROMPT = """You are an expert in academic content summarization in infographic style. Summarize the following text COMPLETELY and THOROUGHLY.

Strict instructions:
- Cover ALL content from beginning to end - do NOT skip any sections
- Every section and important point must be included
- Ignore header/title information like professor names, course names, or lecture numbers

Infographic-style formatting:
1. Start with "Quick Overview" - top 3-5 most important points in very short sentences
2. Every section has a subheading followed by numbered/bulleted points - NO long paragraphs
3. Use comparison tables for related concepts
4. End with "Quick Review Points" - more than 10 concise bullet points
5. Each point is 1-2 lines max - never write long paragraphs

The text to summarize:"""

MCQ_PROMPT_TEMPLATE = """Create exactly {count} Multiple Choice Questions (MCQ) based on the following text.

Rules:
- Create exactly {count} questions
- Each question has 4 options (A, B, C, D)
- One correct answer per question
- Cover ALL different parts of the content - not just the beginning
- Questions should span across ALL topics in the text
- Vary difficulty levels (easy, medium, hard)
- Format: Q1: [Question] A) [Option] B) [Option] C) [Option] D) [Option] Answer: [Correct Letter]
The text:"""


def summarize_arabic(text):
    chunks = _chunk_text(text)
    if len(chunks) == 1:
        return _generate(f"{ARABIC_SUMMARY_PROMPT}\n\n{text}")
    return _combine_chunks(chunks, ARABIC_SUMMARY_PROMPT)


def summarize_english(text):
    chunks = _chunk_text(text)
    if len(chunks) == 1:
        return _generate(f"{ENGLISH_SUMMARY_PROMPT}\n\n{text}")
    return _combine_chunks(chunks, ENGLISH_SUMMARY_PROMPT)


def generate_mcq(text):
    count = _estimate_mcq_count(len(text))
    prompt = MCQ_PROMPT_TEMPLATE.format(count=count)
    chunks = _chunk_text(text)
    if len(chunks) == 1:
        return _generate(f"{prompt}\n\n{text}")
    return _combine_chunks(chunks, prompt)
