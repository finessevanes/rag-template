
# Adding PDF Support

## Import PYPDF

PYPDF is a library to parse and chunk PDFs.

```bash
pip install pypdf
```

## load_docs

Open `rag_simple.py`

Add the PYDFY import

```pythong
from pypdf import PdfReader
```

Replace `load_docs`
```python
def load_docs(folder):
    texts = []
    for path in glob.glob(f"{folder}/**/*", recursive=True):
        # add `.pdf` to the extension array
        if any(path.endswith(ext) for ext in [".txt",".md",".mdx",".pdf"]):
            if path.endswith(".pdf"):
                # Extract text from PDF
                reader = PdfReader(path)
                pdf_text = ""
                for page in reader.pages:
                    pdf_text += page.extract_text()
                texts.append((path, pdf_text))
            else:
                with open(path, "r", encoding="utf-8", errors="ignore") as f:
                    texts.append((path, f.read()))
    return texts
```
