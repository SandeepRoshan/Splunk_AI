def detect_intent(query: str) -> str:
    q = query.lower()

    # log collection issues
    if any(x in q for x in [
        "not coming",
        "not ingesting",
        "no logs",
        "missing logs",
        "not collecting",
        "data missing"
    ]):
        return "INGESTION"

    # parsing issues
    if any(x in q for x in [
        "wrong sourcetype",
        "fields missing",
        "fields not extracted",
        "line breaking",
        "timestamp wrong"
    ]):
        return "PARSING"

    # search issues
    if any(x in q for x in [
        "not searchable",
        "not showing in search",
        "index not found"
    ]):
        return "SEARCH"

    return "GENERAL"
