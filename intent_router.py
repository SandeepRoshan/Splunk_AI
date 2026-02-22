# intent_router.py

def detect_intent(query: str) -> str:
    q = query.lower()

    if "not indexing" in q or "no data" in q:
        return "ingestion_issue"

    if "monitor" in q or "input" in q:
        return "inputs"

    if "sourcetype" in q or "parsing" in q:
        return "parsing"

    if "index" in q:
        return "index"

    if "forwarder" in q:
        return "forwarder"

    return "general"
