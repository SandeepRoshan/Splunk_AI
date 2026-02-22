# splunk_fetcher.py

from splunk_api import SplunkConnection
from intent_router import detect_intent
import xml.etree.ElementTree as ET
import time
import re


# -------------------------------------------------------
# Convert Splunk REST XML → readable conf format
# -------------------------------------------------------
def xml_to_conf(xml_text: str) -> str:
    try:
        root = ET.fromstring(xml_text)
        stanzas = []

        for entry in root.findall(".//{http://www.w3.org/2005/Atom}entry"):
            title = entry.find("{http://www.w3.org/2005/Atom}title")
            if title is None:
                continue

            stanza = f"\n[{title.text}]\n"

            for key in entry.findall(".//{http://dev.splunk.com/ns/rest}key"):
                name = key.attrib.get("name")
                value = key.text or ""
                stanza += f"{name} = {value}\n"

            stanzas.append(stanza)

        return "\n".join(stanzas)

    except Exception:
        return xml_text


# -------------------------------------------------------
# Clean noise (huge performance improvement)
# -------------------------------------------------------
def clean_context(text: str) -> str:
    text = re.sub(r"\s+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text[:15000]  # limit context size


# -------------------------------------------------------
# Safe endpoint call
# -------------------------------------------------------
def safe_get(spl, endpoint):
    try:
        raw = spl.get(endpoint)
        return xml_to_conf(raw)
    except Exception as e:
        return f"\n[SPLUNK ENDPOINT ERROR: {endpoint}]\n{str(e)}\n"


# -------------------------------------------------------
# Real Splunk search execution (waits for completion)
# -------------------------------------------------------
def search_internal_logs(spl, query):
    try:
        search_query = f"search index=_internal {query} | head 50"

        job = spl.post("/services/search/jobs", {"search": search_query})
        sid = job.split("<sid>")[1].split("</sid>")[0]

        # wait for job to finish
        for _ in range(10):
            status = spl.get(f"/services/search/jobs/{sid}")
            if "<s:key name=\"isDone\">1</s:key>" in status:
                break
            time.sleep(1)

        results = spl.get(f"/services/search/jobs/{sid}/results?output_mode=csv")

        return "\n\n[INTERNAL LOGS]\n" + results

    except Exception as e:
        return f"\n[INTERNAL SEARCH ERROR]\n{str(e)}\n"


# -------------------------------------------------------
# Main context builder (brain of system)
# -------------------------------------------------------
def fetch_context(host, username, password, query):

    intent = detect_intent(query)
    spl = SplunkConnection(host, username, password)

    context_blocks = []

    try:

        # ---------------- INGESTION ISSUES ----------------
        if intent == "ingestion_issue":

            context_blocks.append("\n### INPUTS CONF")
            context_blocks.append(safe_get(spl, "/services/configs/conf-inputs"))

            context_blocks.append("\n### INDEXES CONF")
            context_blocks.append(safe_get(spl, "/services/data/indexes"))

            context_blocks.append(
                search_internal_logs(spl, "blocked OR ERROR OR TailReader")
            )

        # ---------------- INPUT QUESTIONS ----------------
        elif intent == "inputs":

            context_blocks.append("\n### INPUTS CONF")
            context_blocks.append(safe_get(spl, "/services/configs/conf-inputs"))

        # ---------------- PARSING ----------------
        elif intent == "parsing":

            context_blocks.append("\n### PROPS CONF")
            context_blocks.append(safe_get(spl, "/services/configs/conf-props"))

            context_blocks.append("\n### TRANSFORMS CONF")
            context_blocks.append(safe_get(spl, "/services/configs/conf-transforms"))

            context_blocks.append(
                search_internal_logs(spl, "parsing OR linebreaker OR timestamp")
            )

        # ---------------- INDEX QUESTIONS ----------------
        elif intent == "index":

            context_blocks.append("\n### INDEXES CONF")
            context_blocks.append(safe_get(spl, "/services/data/indexes"))

        # ---------------- FORWARDER ----------------
        elif intent == "forwarder":

            context_blocks.append("\n### OUTPUTS CONF")
            context_blocks.append(safe_get(spl, "/services/configs/conf-outputs"))

            context_blocks.append(
                search_internal_logs(spl, "TcpOutputProc OR connection")
            )

        # ---------------- FALLBACK ----------------
        else:
            context_blocks.append("\n### SERVER INFO")
            context_blocks.append(safe_get(spl, "/services/server/info"))

    except Exception as e:
        return f"SPLUNK_FETCH_ERROR: {str(e)}"

    return clean_context("\n\n".join(context_blocks))