# -*- coding: utf-8 -*-
"""Checks the generated site: links, anchors, tokens, SMS length."""
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import data as D  # noqa: E402

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
TOKEN_RE = re.compile(r"\{\{(\w+)\}\}")
MARKER_RE = re.compile(r"\n\[([^\]]+)\]\s*$")
fails, warns = [], []


def fill(body):
    return TOKEN_RE.sub(lambda m: D.SAMPLES.get(m.group(1), m.group(1)), body)


def segments(n):
    return 1 if n <= 160 else math.ceil(n / 153)


pages = {f for f in os.listdir(ROOT) if f.endswith(".html")}
anchors = {}
for f in pages:
    html = open(os.path.join(ROOT, f)).read()
    anchors[f] = set(re.findall(r'id="([^"]+)"', html))

# every nav target exists
for href, _ in D.NAV:
    if href not in pages:
        fails.append("nav points at a missing page: %s" % href)

# every internal link resolves, anchors included
for f in sorted(pages):
    html = open(os.path.join(ROOT, f)).read()
    for href in re.findall(r'href="([^"#:]*\.html)(#[^"]*)?"', html):
        target, frag = href[0], href[1]
        if target in pages:
            if frag and frag[1:] not in anchors[target]:
                fails.append("%s links to missing anchor %s%s" % (f, target, frag))
        elif not os.path.isfile(os.path.join(ROOT, target)):
            # Served files that are not generated pages — the email artefacts —
            # are legitimate targets; anything that is on neither list is a typo.
            fails.append("%s links to missing page %s" % (f, target))
    # Every non-page link target — the brief, the plain-text sources, the logos
    # and the kit archive — must exist, or a download link ships dead.
    for href in re.findall(r'href="([^"#:]*\.(?:md|txt|zip|png))"', html):
        if not os.path.isfile(os.path.join(ROOT, href)):
            fails.append("%s links to missing file %s" % (f, href))
    if "assets/comms.css" not in html:
        fails.append("%s does not load the stylesheet" % f)

# touchpoint integrity
ids = set()
for t in D.TOUCHPOINTS:
    if t["id"] in ids:
        fails.append("duplicate touchpoint id %s" % t["id"])
    ids.add(t["id"])
    if t["lane"] not in D.LANE_BY_KEY:
        fails.append("%s has unknown lane %s" % (t["id"], t["lane"]))
    if t["status"] not in D.STATUS_WORD:
        fails.append("%s has unknown status %s" % (t["id"], t["status"]))
    msg_channels = {c for c, _ in t["msgs"]}
    if t["status"] == "retire":
        continue  # a retired touchpoint documents a removal, not a message
    if not msg_channels:
        fails.append("%s has no copy" % t["id"])
    for c in msg_channels:
        if c not in t["channels"]:
            fails.append("%s writes %s copy but does not list the channel" % (t["id"], c))
    for c in t["channels"]:
        if c not in msg_channels:
            warns.append("%s lists %s but has no %s copy" % (t["id"], c, c))
    for c, p in t["msgs"]:
        text = p if isinstance(p, str) else " ".join(p)
        for tok in TOKEN_RE.findall(text):
            if tok not in D.SAMPLES:
                fails.append("%s uses unmeasured token {{%s}}" % (t["id"], tok))
        if c in ("sms", "whatsapp"):
            body = MARKER_RE.sub("", p)
            n = len(fill(body))
            if segments(n) > 2:
                fails.append("%s SMS is %d chars (%d segments)" % (t["id"], n, segments(n)))
        if c == "push":
            if len(fill(p[0])) > 45:
                warns.append("%s push title is %d chars" % (t["id"], len(fill(p[0]))))
            if len(fill(p[1])) > 110:
                warns.append("%s push body is %d chars" % (t["id"], len(fill(p[1]))))

# ── WhatsApp interactive limits, and no path that stops in mid-air ─────────
# Meta rejects an over-length row or button at send time, not at build time,
# so the copy has to be measured here or it is measured by a customer.
def u16(text):
    """What Meta counts: UTF-16 code units, so an emoji is two, not one."""
    return len(text.encode("utf-16-le")) // 2


def wa_lim(where, text, cap, what):
    if u16(text) > cap:
        fails.append("WhatsApp %s %s is %d chars (max %d): %r"
                     % (where, what, u16(text), cap, text))

wa_lim("menu", D.WA_MENU["button"], 20, "button")
for _t, _d in D.WA_MENU["rows"]:
    wa_lim("menu", _t, 24, "row title")
    wa_lim("menu", _d, 72, "row description")


# ── the graph ────────────────────────────────────────────────────────────
# WA_SIM is the single source for the walkthrough AND the spec, so these are
# the checks that keep a screen somebody can reach from drifting out of spec.
_CAP = {"btn": 20, "lbtn": 20, "cta": 20, "row": 24}

for _k, _n in D.WA_SIM.items():
    for _m in _n["msgs"]:
        if _m["t"] == "in":
            wa_lim(_k, _m["x"], 1024, "body")
        if _m["t"] == "sms" and segments(len(_m["x"])) > 2:
            fails.append("WhatsApp %s SMS handoff is %d segments (max 2)"
                         % (_k, segments(len(_m["x"]))))
    if _n["sheet"]:
        wa_lim(_k, _n["sheet"], 24, "sheet title")
    _rows = [o for o in _n["opts"] if o["k"] == "row"]
    _btns = [o for o in _n["opts"] if o["k"] == "btn"]
    if len(_rows) > 10:
        fails.append("WhatsApp %s offers %d list rows (max 10)" % (_k, len(_rows)))
    if len(_btns) > 3:
        fails.append("WhatsApp %s offers %d reply buttons (max 3)" % (_k, len(_btns)))
    for _o in _n["opts"]:
        if _o["k"] in _CAP:
            wa_lim(_k, _o["x"], _CAP[_o["k"]], _o["k"])
        if _o["k"] == "row":
            wa_lim(_k, _o["d"], 72, "row description")
    # A node with nowhere to go and nothing to say about stopping is a hole
    # the walkthrough falls into.
    if not _n["opts"] and not _n["end"]:
        fails.append("WhatsApp %s has no options and no terminal note" % _k)

# A list sheet with nothing above it reads as a skipped beat. The one
# exception is a sheet opened by a list button, where the sheet belongs to
# the message that carried the button and a line above it would be a second
# message nobody sent.
_lbtn_to = {_o["to"] for _n in D.WA_SIM.values() for _o in _n["opts"]
            if _o["k"] == "lbtn"}
for _k, _n in D.WA_SIM.items():
    if _n["sheet"] and not _n["msgs"] and _k not in _lbtn_to:
        fails.append("WhatsApp %s opens a list sheet with no message above it" % _k)

# Unreachable nodes are screens nobody can get to: dead copy that still reads
# as shipped. Walk the graph from the welcome and see what is left over.
_seen, _queue = {"welcome"}, ["welcome"]
while _queue:
    _node = D.WA_SIM[_queue.pop()]
    for _to in [_o["to"] for _o in _node["opts"]] + \
               ([_node["ooh"]] if _node.get("ooh") else []):
        if _to not in _seen:
            _seen.add(_to)
            _queue.append(_to)
for _k in sorted(set(D.WA_SIM) - _seen):
    warns.append("WhatsApp node %r is unreachable from the welcome" % _k)

_terminals = sum(1 for _n in D.WA_SIM.values() if _n["end"])

for w in warns:
    print("  warn  %s" % w)
for f in fails:
    print("  FAIL  %s" % f)
print("lint: %d pages, %d touchpoints, %d WhatsApp nodes / %d endings, "
      "%d warnings, %d failures"
      % (len(pages), len(D.TOUCHPOINTS),
         len(D.WA_SIM), _terminals, len(warns), len(fails)))
sys.exit(1 if fails else 0)
