"""Unit tests for server.dedupe_conflicting_routes.

Two custom nodes registering conflicting routes on the same path would raise
RuntimeError inside aiohttp and abort server startup. dedupe_conflicting_routes
drops the later conflicting registration (keeping the first) so the server
still boots. These tests pin its behavior to aiohttp's actual accept/reject
semantics: the deduped list must always be one aiohttp accepts.
"""

import pytest
from aiohttp import web

from server import dedupe_conflicting_routes


async def _h(request):  # pragma: no cover - never called
    return web.Response()


def _boots(routes):
    """True iff aiohttp accepts this route list without raising."""
    try:
        web.Application().add_routes(routes)
        return True
    except RuntimeError:
        return False


# (name, routes, expected number kept). Expected values match what aiohttp
# itself accepts: a bare GET implicitly claims HEAD, '*' is a wildcard, and a
# wildcard AFTER concrete methods coexists with them (concrete resolves first).
CASES = [
    ("two GETs", [web.get("/x", _h), web.get("/x", _h)], 1),
    ("GET then explicit HEAD", [web.get("/x", _h), web.head("/x", _h)], 1),
    ("GET(allow_head=False) + HEAD",
     [web.get("/x", _h, allow_head=False), web.head("/x", _h)], 2),
    ("GET then POST (distinct methods)",
     [web.get("/x", _h), web.post("/x", _h)], 2),
    ("distinct paths", [web.get("/x", _h), web.get("/y", _h)], 2),
    ("POST then wildcard (coexist)",
     [web.post("/x", _h), web.route("*", "/x", _h)], 2),
    ("wildcard then POST (conflict)",
     [web.route("*", "/x", _h), web.post("/x", _h)], 1),
    ("GET then wildcard (coexist)",
     [web.get("/x", _h), web.route("*", "/x", _h)], 2),
    ("wildcard then GET (conflict)",
     [web.route("*", "/x", _h), web.get("/x", _h)], 1),
]


@pytest.mark.parametrize("name,routes,expected_kept", CASES,
                         ids=[c[0] for c in CASES])
def test_dedupe_matches_aiohttp(name, routes, expected_kept):
    kept = dedupe_conflicting_routes(routes)
    assert len(kept) == expected_kept
    # The whole point: the survivors must be registrable.
    assert _boots(kept), f"deduped routes still crash aiohttp for: {name}"


def test_first_registration_wins():
    a = web.get("/x", _h)
    b = web.get("/x", _h)
    assert dedupe_conflicting_routes([a, b]) == [a]


def test_static_routes_pass_through():
    static = web.static("/s", ".")
    dyn = web.get("/x", _h)
    assert dedupe_conflicting_routes([static, dyn]) == [static, dyn]


def test_no_conflict_is_identity():
    routes = [web.get("/a", _h), web.post("/b", _h), web.delete("/c", _h)]
    assert dedupe_conflicting_routes(routes) == routes
