import json
from pathlib import Path
from typing import List, Tuple, Dict
import numpy as np
import faiss
from openai import OpenAI
import tiktoken
from pypdf import PdfReader  # PDF support

class DocumentProcessor:
    """Process documents: chunk, embed, index."""

    def __init__(self):
        self.client = OpenAI()
        self.encoder = tiktoken.encoding_for_model("text-embedding-3-small")
        self.model_emb = "text-embedding-3-small"
        self.chunk_chars = 3000
        self.overlap_chars = 600

    def process_file(self, file_path: str, file_hash: str) -> Tuple[List[Dict], int]:
        """
        Process a single file: read, chunk, count tokens.

        Supports: .txt, .md, .mdx, .pdf

        Args:
            file_path: Path to source file
            file_hash: SHA256 hash of file (for tracking)

        Returns:
            (chunks, total_tokens)
        """
        # Extract text based on file type
        if file_path.endswith('.pdf'):
            text = self._extract_pdf_text(file_path)
        else:
            # Text files (.txt, .md, .mdx)
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                text = f.read()

        # Chunk
        raw_chunks = self._chunk_text(text)

        # Create structured chunks
        chunks = []
        total_tokens = 0

        for i, chunk_text in enumerate(raw_chunks):
            tokens = len(self.encoder.encode(chunk_text))
            total_tokens += tokens

            chunks.append({
                "id": f"{file_path}:::{i}",
                "source": file_path,
                "text": chunk_text,
                "file_hash": file_hash,
                "chunk_index": i,
                "tokens": tokens
            })

        # Append to chunks file
        self._append_chunks(chunks)

        return chunks, total_tokens

    def _extract_pdf_text(self, pdf_path: str) -> str:
        """
        Extract text from PDF file.

        Args:
            pdf_path: Path to PDF file

        Returns:
            Extracted text content

        Raises:
            ValueError: If PDF is encrypted or extraction fails
        """
        try:
            reader = PdfReader(pdf_path)

            # Check if encrypted
            if reader.is_encrypted:
                try:
                    reader.decrypt('')  # Try empty password
                except:
                    raise ValueError(f"PDF is password-protected: {pdf_path}")

            # Extract text from all pages with page markers
            text_parts = []
            for i, page in enumerate(reader.pages):
                page_text = page.extract_text()
                # Add page marker for better citations
                text_parts.append(f"[Page {i+1}]\n{page_text}")

            full_text = "\n\n".join(text_parts)

            if not full_text.strip():
                raise ValueError(f"No text extracted from PDF: {pdf_path}")

            return full_text

        except Exception as e:
            raise ValueError(f"Failed to extract PDF text from {pdf_path}: {str(e)}")

    def _chunk_text(self, text: str) -> List[str]:
        """Split text into overlapping chunks."""
        chunks = []
        i = 0
        step = max(1, self.chunk_chars - self.overlap_chars)

        while i < len(text):
            chunks.append(text[i:i+self.chunk_chars])
            i += step

        return chunks

    def _append_chunks(self, chunks: List[Dict]):
        """Append chunks to JSONL file."""
        Path("data/processed").mkdir(parents=True, exist_ok=True)

        with open("data/processed/chunks.jsonl", 'a', encoding='utf-8') as f:
            for chunk in chunks:
                f.write(json.dumps(chunk) + "\n")

    def remove_deleted_files(self, deleted_paths: List[str], chunks_path: str):
        """
        Remove chunks from deleted files.

        Strategy: Read all chunks, filter out deleted, rewrite file.
        """
        if not Path(chunks_path).exists():
            return

        # Load all chunks
        kept_chunks = []
        with open(chunks_path, 'r', encoding='utf-8') as f:
            for line in f:
                chunk = json.loads(line)
                if chunk["source"] not in deleted_paths:
                    kept_chunks.append(chunk)

        # Rewrite file
        with open(chunks_path, 'w', encoding='utf-8') as f:
            for chunk in kept_chunks:
                f.write(json.dumps(chunk) + "\n")

        print(f"   Removed {len(deleted_paths)} file(s) from chunks")

    def build_index(self, chunks_path: str, index_path: str):
        """
        Build FAISS index from chunks.

        Args:
            chunks_path: Path to chunks.jsonl
            index_path: Where to save FAISS index
        """
        # Load chunks
        chunks = []
        with open(chunks_path, 'r', encoding='utf-8') as f:
            for line in f:
                chunks.append(json.loads(line))

        if not chunks:
            print("   ⚠️  No chunks to index")
            return

        # Embed in batches
        vectors = []
        batch_size = 64

        for i in range(0, len(chunks), batch_size):
            batch = [c["text"] for c in chunks[i:i+batch_size]]
            batch_vecs = self._embed_texts(batch)
            vectors.extend(batch_vecs)

        # Build FAISS index
        mat = np.vstack(vectors)
        faiss.normalize_L2(mat)

        index = faiss.IndexFlatIP(mat.shape[1])
        index.add(mat)

        # Save
        faiss.write_index(index, index_path)
        print(f"   Indexed {index.ntotal} vectors")

    def _embed_texts(self, texts: List[str]) -> List[np.ndarray]:
        """Get embeddings from OpenAI."""
        response = self.client.embeddings.create(
            model=self.model_emb,
            input=texts
        )
        return [np.array(d.embedding, dtype='float32') for d in response.data]