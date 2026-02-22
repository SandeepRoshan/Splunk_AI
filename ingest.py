import os
import re
from langchain_core.documents import Document
from langchain_ollama import OllamaEmbeddings
from langchain_chroma import Chroma

# embedding model
embedding = OllamaEmbeddings(model="nomic-embed-text")

# =========================
# Load files
# =========================
def load_folder(folder):
    docs = []
    if not os.path.exists(folder):
        return docs

    for root, _, files in os.walk(folder):
        for f in files:
            if not f.endswith((".conf", ".log", ".txt", ".md")):
                continue

            path = os.path.join(root, f)

            try:
                with open(path, "r", errors="ignore") as file:
                    text = file.read()

                    if len(text.strip()) < 20:
                        continue

                    docs.append(Document(page_content=text, metadata={"source": path}))
            except:
                pass

    return docs


# =========================
# Splunk stanza splitting
# =========================
MAX_CHARS = 4000
MAX_LINE = 800
FINAL_CAP = 3500  # HARD SAFETY LIMIT


def safe_chunk(text):
    """Final protection against embedding overflow"""
    if len(text) <= FINAL_CAP:
        return [text]

    parts = []
    start = 0
    while start < len(text):
        parts.append(text[start:start + FINAL_CAP])
        start += FINAL_CAP
    return parts


def split_splunk_conf(text):
    stanzas = re.split(r'\n(?=\[)', text)
    final_chunks = []

    for stanza in stanzas:
        stanza = stanza.strip()
        if len(stanza) < 20:
            continue

        # small stanza
        if len(stanza) <= MAX_CHARS:
            final_chunks.extend(safe_chunk(stanza))
            continue

        # large stanza -> break lines
        lines = stanza.split("\n")
        buffer = ""

        for line in lines:

            # break extremely long lines (certs/regex)
            while len(line) > MAX_LINE:
                final_chunks.extend(safe_chunk(line[:MAX_LINE]))
                line = line[MAX_LINE:]

            if len(buffer) + len(line) < MAX_CHARS:
                buffer += line + "\n"
            else:
                final_chunks.extend(safe_chunk(buffer.strip()))
                buffer = line + "\n"

        if buffer:
            final_chunks.extend(safe_chunk(buffer.strip()))

    return final_chunks


# =========================
# Main ingestion
# =========================
if __name__ == "__main__":

    print("\nLoading Splunk knowledge...")

    all_docs = []
    all_docs += load_folder("knowledge/conf")
    all_docs += load_folder("knowledge/docs")

    print("Total files loaded:", len(all_docs))

    # Build chunks
    chunks = []
    for doc in all_docs:
        parts = split_splunk_conf(doc.page_content)
        for p in parts:
            chunks.append(Document(page_content=p, metadata=doc.metadata))

    print("Total chunks created:", len(chunks))

    print("\nCreating vector database...")

    vectordb = Chroma(
        persist_directory="vectordb",
        embedding_function=embedding
    )

    # Manual batching (critical)
    BATCH_SIZE = 50

    for i in range(0, len(chunks), BATCH_SIZE):
        batch = chunks[i:i+BATCH_SIZE]
        vectordb.add_documents(batch)
        print(f"Embedded {i+len(batch)}/{len(chunks)}")


    print("\n✅ Splunk AI knowledge base ready!")