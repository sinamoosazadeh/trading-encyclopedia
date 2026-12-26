"""Deprecated RePEc connector (shim, kept for backward compatibility).

The previous implementation called ``https://api.repec.org/call.cgi``
with guessed parameters and silently returned [] -- RePEc contributed
0 items to the 2026-10-15 corpus. Per RePEc's own documentation
(ideas.repec.org/getdata.html), the official RePEc API is available
only on written application for specific slices.

Phase-1 replacement: delegate to the EconStor connector (ZBW, one of
the largest RePEc archives, open DSpace REST + OAI-PMH). Prefer
``--api econstor`` in new runs; ``--api repec`` still works via this shim.
"""
from utils import log
from api_econstor import search as _econstor_search


def search(query, limit=50):
    log.warning(
        "RePEc: official API requires a written application; "
        "delegating %r to EconStor connector", query[:40],
    )
    return _econstor_search(query, limit=limit)
