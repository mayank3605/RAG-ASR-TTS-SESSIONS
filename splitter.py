# backend/splitter.py
# from langchain_text_splitters import RecursiveCharacterTextSplitter

# def chunk_text(text: str, chunk_size: int = 700, chunk_overlap: int = 150):
#     splitter = RecursiveCharacterTextSplitter(
#         chunk_size=chunk_size,
#         chunk_overlap=chunk_overlap,
#         separators=["\n\n", "\n", ".", " ", ""]
#     )
#     return splitter.split_text(text)

from typing import List

def chunk_text(text: str, max_chars: int = 1200, overlap: int = 150) -> List[str]:
    """
    Simple text chunker: splits on paragraphs, then merges to ~max_chars with overlap.
    """
    if not text:
        return []

    paras = [p.strip() for p in text.split("\n") if p.strip()]
    chunks: List[str] = []
    buf = []

    def flush():
        if buf:
            chunks.append("\n".join(buf).strip())

    cur_len = 0
    for p in paras:
        if cur_len + len(p) + 1 > max_chars:
            flush()
            if overlap > 0 and chunks:
                # add tail overlap
                tail = chunks[-1][-overlap:]
                buf[:] = [tail, p]
                cur_len = len(tail) + len(p) + 1
            else:
                buf[:] = [p]
                cur_len = len(p) + 1
        else:
            buf.append(p)
            cur_len += len(p) + 1

    flush()
    return chunks or [text[:max_chars]]
