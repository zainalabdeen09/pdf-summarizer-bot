import sys, os
sys.stdout.reconfigure(encoding='utf-8')
os.chdir(r'C:\pdf-summarizer-bot')

from pdf_handler import extract_text_from_pdf, extract_page_images, get_pdf_info

# Find the actual PDF
pdf_files = [f for f in os.listdir('temp_files') if f.endswith('.pdf') and not f.startswith('test')]
print(f"PDFs found: {pdf_files}")

if not pdf_files:
    print("No PDF found - upload one first")
else:
    path = os.path.join('temp_files', pdf_files[0])
    info = get_pdf_info(path)
    print(f"Info: {info}")
    
    text = extract_text_from_pdf(path)
    is_img = text.startswith("[PAGE_IMAGE:")
    print(f"Uses vision: {is_img}")
    print(f"Text length: {len(text)}")
    if is_img:
        imgs = [t.split(':')[1].rstrip(']') for t in text.split('\n') if t.startswith('[PAGE_IMAGE:')]
        print(f"Page images: {len(imgs)}")
    else:
        print(f"Text preview: {text[:300]}")
