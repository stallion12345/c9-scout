"""Shared helpers used by the exploratory data-analysis scripts."""

import json
import math
import re
from datetime import datetime

try:
    from compression import zstd
except ImportError:
    import zstandard as zstd


CLASS = {}
for w in ("vandal", "phantom", "bulldog", "guardian"):
    CLASS[w] = "rifle"
for w in ("operator", "marshal", "outlaw"):
    CLASS[w] = "sniper"
for w in ("ares", "odin"):
    CLASS[w] = "mg"
for w in ("spectre", "stinger"):
    CLASS[w] = "smg"
for w in ("bucky", "judge"):
    CLASS[w] = "shotgun"
for w in ("classic", "shorty", "frenzy", "ghost", "sheriff", "bandit"):
    CLASS[w] = "pistol"

# Roles come from general game knowledge, NOT from the data. Verify against Riot's agent page.
ROLE = {}
for a in ("jett", "raze", "reyna", "phoenix", "yoru", "neon", "iso", "waylay"):
    ROLE[a] = "duelist"
for a in ("sova", "breach", "skye", "kayo", "fade", "gekko", "tejo"):
    ROLE[a] = "initiator"
for a in ("brimstone", "omen", "viper", "astra", "harbor", "clove"):
    ROLE[a] = "controller"
for a in ("sage", "cypher", "killjoy", "chamber", "deadlock", "vyse", "veto"):
    ROLE[a] = "sentinel"


def norm(s):
    return re.sub("[^a-z]", "", str(s).lower())


def parse_ts(value):
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    except Exception:
        return None


def read(p):
    with zstd.open(p, "rt", encoding="utf-8") as f:
        for line in f:
            yield json.loads(line)


def wilson(x, n, z=1.96):
    ph = x / n
    d = 1 + z * z / n
    c = ph + z * z / (2 * n)
    m = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n))
    return (c - m) / d, (c + m) / d