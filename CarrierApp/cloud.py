"""Only send bounded guidance context to the fixed free-model relay."""
import hashlib
import json
import os
import re
from datetime import date

import requests
from django.core.cache import cache


def explain(messages, owner, report):
    token = os.getenv("PATHWAYS_AI_TOKEN")
    if not token:
        return ""
    clean = []
    for item in messages:
        text = re.sub(r"\S+@\S+|\+?\d[\d ()-]{8,}\d", "[removed]", item["content"])
        clean.append({"role": item["role"], "content": text[:2100]})
    payload = {"messages": clean, "report": report}
    key = "hosted-ai:" + hashlib.sha256(json.dumps([owner, payload]).encode()).hexdigest()
    saved = cache.get(key)
    if saved:
        return saved
    # Separate budgets so anonymous chat cannot exhaust the report allocation.
    budget = f"ai:{date.today()}:{report}"
    cache.add(budget, 0, 86400)
    try:
        if cache.incr(budget) > (10 if report else 20):
            return ""
        response = requests.post(
            "https://future-pathways-kerala.netlify.app/api/guide",
            headers={"X-Guide-Key": token}, json=payload, timeout=(3, 19),
            allow_redirects=False,
        )
        if response.status_code != 200:
            return ""
        result = response.json().get("text")
        if isinstance(result, str) and result.strip():
            cache.set(key, result.strip(), 86400 if report else 600)
            return result.strip()
    except (requests.RequestException, ValueError, AttributeError):
        pass
    return ""
