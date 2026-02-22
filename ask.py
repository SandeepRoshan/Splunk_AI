from fastapi import FastAPI
from pydantic import BaseModel
import re

from langchain_chroma import Chroma
from langchain_ollama import ChatOllama, OllamaEmbeddings
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

from splunk_fetcher import fetch_context

app = FastAPI()

DB_PATH = "vectordb"

# Embedding (must match ingest)
embedding = OllamaEmbeddings(model="nomic-embed-text")

# Vector DB
vectordb = Chroma(
    persist_directory=DB_PATH,
    embedding_function=embedding
)

# Retriever
retriever = vectordb.as_retriever(
    search_type="mmr",
    search_kwargs={"k": 10, "fetch_k": 30}
)

# Deterministic LLM
llm = ChatOllama(model="mistral", temperature=0)

# STRICT PROMPT
prompt = ChatPromptTemplate.from_template("""
You are a Splunk configuration forensic analyzer.

You DO NOT explain Splunk concepts.
You ONLY interpret provided configuration lines.

If the answer requires knowledge outside the shown lines → reply exactly:
Not found in current Splunk configuration.

RULES:
1) First copy exact matching lines from CONFIG BLOCKS
2) Then explain ONLY those copied lines
3) No assumptions
4) No defaults
5) No documentation knowledge

OUTPUT FORMAT:

[CONFIG EVIDENCE]
<exact lines only>

[MEANING]
<literal effect>

[VERIFY]
<btool command>

[FIX]
<only if visible misconfiguration — otherwise say "No change required">

CONFIG BLOCKS:
----------------
{context}
----------------

QUESTION:
{question}
""")

parser = StrOutputParser()


# -------- Request Model --------
class Question(BaseModel):
    host: str
    username: str
    password: str
    query: str


# -------- Extract REAL config stanzas --------
def extract_real_conf_blocks(text: str):

    blocks = []
    current = []

    for line in text.splitlines():

        # new stanza
        if re.match(r"\[.*\]", line):
            if current:
                blocks.append("\n".join(current))
                current = []
            current.append(line)
            continue

        if current:
            current.append(line)

    if current:
        blocks.append("\n".join(current))

    # keep only meaningful stanzas
    real_blocks = []
    for b in blocks:
        if re.search(r"\[monitor://|\[tcp://|\[udp://|\[batch://|\[script://|\[fschange://", b, re.I):
            real_blocks.append(b)

    return real_blocks


# -------- Build final context --------
def build_context(live_blocks, rag_docs):

    knowledge_blocks = []
    for i, d in enumerate(rag_docs[:4], 1):
        knowledge_blocks.append(f"\n### KNOWLEDGE BLOCK {i}\n{d.page_content}")

    return f"""
========= LIVE SPLUNK CONFIG =========
{chr(10).join(live_blocks)}

========= SPLUNK KNOWLEDGE =========
{chr(10).join(knowledge_blocks)}
"""


# -------- Main Endpoint --------
@app.post("/ask")
def ask_question(q: Question):

    try:
        # 1️⃣ Pull LIVE Splunk config
        live_context = fetch_context(q.host, q.username, q.password, q.query)

        if "SPLUNK_FETCH_ERROR" in live_context:
            return {"answer": live_context}

        # 2️⃣ HARD FILTER (CRITICAL)
        real_blocks = extract_real_conf_blocks(live_context)

        # If no config evidence → DO NOT CALL LLM
        if len(real_blocks) == 0:
            return {"answer": "Not found in current Splunk configuration."}

        # 3️⃣ Retrieve RAG knowledge (support only)
        docs = retriever.invoke(q.query)

        # 4️⃣ Build grounded context
        context = build_context(real_blocks, docs)

        # 5️⃣ Call model ONLY after evidence exists
        chain = prompt | llm | parser
        answer = chain.invoke({
            "context": context,
            "question": q.query
        })

        return {"answer": answer}

    except Exception as e:
        return {"answer": f"Internal AI error: {str(e)}"}