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


ARABIC_SUMMARY_PROMPT = """أنت خبير في تلخيص المحتوى الأكاديمي. قم بتلخيص النص التالي بشكل كامل وشامل ومنسق.

تعليمات مهمة جداً:
- اقرأ النص بالكامل من آخر سطر إلى أول سطر
- لا تتجاهل أي معلومة مهما كانت
- تجاهل فقط سطر اسم الدكتور ورقم المحاضرة (سطر أو سطرين بس في البداية)
- اكتب ملخص لكل باقي المحتوى العلمي والشرح الموجود في النص

تنسيق انفوجرافيك:
1. ابدأ بـ "ملخص سريع" - أهم النقاط
2. كل موضوع بعنوان فرعي ونقاط متسلسلة
3. استخدم جداول إذا لزم الأمر
4. اختم بـ "نقاط سريعة للمراجعة" - أكثر من 10 نقاط

النص:"""

ENGLISH_SUMMARY_PROMPT = """Summarize the following text COMPLETELY. This is academic content.

CRITICAL INSTRUCTIONS:
- Read EVERY line of the text carefully
- Summarize ALL the actual teaching content, formulas, examples, and explanations
- Only skip the first 1-2 lines if they are just the professor name and course title
- DO NOT say there is no content - there IS content, find it and summarize it
- Every concept, method, formula, and example must appear in your summary

Format:
1. "Quick Overview" - main points
2. Sections with subheadings and bullet points
3. Tables for comparing concepts
4. "Quick Review Points" - 10+ concise bullets

The text:"""

MCQ_PROMPT_TEMPLATE = """Create exactly {count} Multiple Choice Questions (MCQ) based on the following text.

CRITICAL: The text CONTAINS academic content about chemistry/science. Find the content and create questions from it. DO NOT say there is no content.

Rules:
- Create exactly {count} questions
- Each question has 4 options (A, B, C, D)
- One correct answer per question
- Cover ALL different parts of the content
- Vary difficulty levels
- Format: Q1: [Question] A) [Option] B) [Option] C) [Option] D) [Option] Answer: [Correct Letter]
The text:"""


def _batch_images(image_paths, batch_size=10):
    for i in range(0, len(image_paths), batch_size):
        yield image_paths[i:i + batch_size]


def _summarize_images_batched(prompt_base, image_paths):
    batches = list(_batch_images(image_paths))
    if len(batches) == 1:
        return _generate_with_images(prompt_base, image_paths)

    results = []
    for i, batch in enumerate(batches):
        prompt = f"{prompt_base}\n\n(Batch {i + 1}/{len(batches)} - slides {i * 10 + 1} to {min((i + 1) * 10, len(image_paths))})"
        r = _generate_with_images(prompt, batch)
        results.append(r)

    return _generate(f"Combine these partial summaries into ONE complete summary in the same format:\n\n" + "\n\n---\n\n".join(results))


def summarize_arabic(text, image_paths=None):
    if image_paths:
        prompt = ARABIC_SUMMARY_PROMPT + "\n\nهذه صور من عرض محاضرة. اقرأ النص من كل صورة وقم بتلخيصه."
        return _summarize_images_batched(prompt, image_paths)
    chunks = _chunk_text(text)
    if len(chunks) == 1:
        return _generate(f"{ARABIC_SUMMARY_PROMPT}\n\n{text}")
    return _combine_chunks(chunks, ARABIC_SUMMARY_PROMPT)


def summarize_english(text, image_paths=None):
    if image_paths:
        prompt = ENGLISH_SUMMARY_PROMPT + "\n\nThese are slide images from a lecture. Read the text from each image and summarize it."
        return _summarize_images_batched(prompt, image_paths)
    chunks = _chunk_text(text)
    if len(chunks) == 1:
        return _generate(f"{ENGLISH_SUMMARY_PROMPT}\n\n{text}")
    return _combine_chunks(chunks, ENGLISH_SUMMARY_PROMPT)


def generate_mcq(text, image_paths=None):
    count = _estimate_mcq_count(len(text))
    if image_paths:
        prompt = MCQ_PROMPT_TEMPLATE.format(count=count) + "\n\nThese are slide images from a lecture. Read the text from each image and create questions."
        return _summarize_images_batched(prompt, image_paths)
    prompt = MCQ_PROMPT_TEMPLATE.format(count=count)
    chunks = _chunk_text(text)
    if len(chunks) == 1:
        return _generate(f"{prompt}\n\n{text}")
    return _combine_chunks(chunks, prompt)
