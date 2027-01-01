"""Recognise calls that spend credits or money, or that publish, from the names of connector tools and commands.

Connectors add and rename tools often, and the desktop app names a connector by an id, so this reads the words in the tool's own
name instead of keeping a list for each service. A name that only looks, prices or cancels is free.
"""
import re

import common as c

FREE = {"get", "list", "show", "search", "find", "read", "describe", "explore", "estimate", "quote", "cost", "price", "prices", "status",
        "balance", "cancel", "delete", "stop", "logs", "jobs", "job_display", "wait", "query", "python", "prepare", "preview", "guide", "schema",
        "download", "count", "check", "instructions"}
MAKE = {"generate", "regenerate", "edit", "extend", "animate", "design", "execute", "run", "invoke", "render", "train", "start", "build",
        "change", "control", "separate", "clone", "rent", "rental", "predictor", "refine", "sync"}
MEDIA = {"image", "images", "video", "videos", "speech", "music", "audio", "sound", "voice", "preset", "model", "avatar", "app", "apps", "flow",
         "3d", "gpu", "canvas", "moodboard", "timeline", "influencer", "ads", "soul", "stems", "motion", "background", "illustration", "photo",
         "clip", "clips", "asset", "virality", "thumbnail", "character", "scene", "voiceover", "media", "subtitle", "film"}
MADE = {"image", "images", "video", "videos", "speech", "music", "audio", "voice", "avatar"}  # with "create", which also makes empty folders
ALONE = {"upscale", "outpaint", "inpaint", "reframe", "lipsync", "dub", "dubbing", "compose", "graphics"}
LARGE = {"batch", "rent", "rental", "train"}  # one call can cost many times a single image
KEPT = {"project", "projects", "folder", "assets", "elements", "database", "databases", "branch", "account", "workspace", "website"}
MONEY = {"buy", "purchase", "renew", "subscribe", "checkout"}
COMMAND = re.compile(r"\b(higgsfield|higgs|hf)\s+generate\s+create\b|@higgsfield/cli\S*\s+generate\s+create\b")
EVERY = 10  # approved generations before asking again


def split(tool):
    parts = tool.split("__")
    if parts[0] != "mcp" or len(parts) < 3:
        return None, "", set()
    name = parts[-1].replace("-", "_").lower()
    return parts[1], name, set(name.split("_"))


def paid(tool, inp):
    """(service, large) when this call spends credits on generated media, else None."""
    if tool in c.SHELLS:
        return ("Higgsfield", False) if COMMAND.search(str(inp.get("command", ""))) else None
    service, name, words = split(tool)
    if not service or words & FREE or any(inp.get(k) is True for k in ("estimate_only", "get_cost", "dry_run")):
        return None
    if words & ALONE or words & MAKE and words & MEDIA or "create" in words and words & MADE or name in ("export_editing_room", "remove_background"):
        return service, name == "gpu_job_start" or bool(words & LARGE) and "exec" not in words
    return None


def outward(tool):
    """What a connector tool does to the world outside, if that needs the user's approval every time."""
    service, name, words = split(tool)
    if not service or service == "claude-artifacts":  # new artifacts are private
        return None
    if words & {"delete", "remove"} and words & KEPT and not words & {"get", "list", "show"}:
        return "deletes or removes something that may not come back"
    if words & FREE - {"prepare"}:
        return None
    if "call" in words and words & {"outbound", "batch"}:
        return "phones people"
    if "invite" in words and words & {"member", "members"}:
        return "invites people to an account"
    if "comment" in words and words & {"reply", "remove", "delete"} and "permission" not in words or "update" in words and words & {"video", "thumbnail"}:
        return "changes something that the public can see"
    if words & {"share", "sharing"}:
        return "changes who can see something"
    if words & {"publish", "deploy"} or name == "create_deployment" or "confirm" in words and "publication" in words:
        return "publishes or deploys something"
    if words & MONEY or name.endswith("ads_write") or "limit" in words and words & {"credit", "increase"}:
        return "can spend money or raise a spending limit"
    return None


def label(service, tool):
    return "a connected service (%s)" % tool.split("__")[-1] if re.fullmatch(r"[0-9a-f-]{32,36}", service) else service


def counts_file(data):
    return c.state_file(data.get("session_id"), ".paid")


def check(data):
    """Ask before the first paid generation at a service and after every tenth, and always before large or outward calls."""
    tool, inp = data.get("tool_name", ""), data.get("tool_input") or {}
    effect = outward(tool)
    if effect:
        return "ask", "This %s (%s). It needs your approval." % (effect, tool.split("__")[-1])
    found = paid(tool, inp)
    if not found:
        return None
    service, large = found
    done = c.read_json(counts_file(data), {}).get(service, 0)
    if large:
        return "ask", "This can spend many credits at once at %s (%s). Approve only if you agreed to the cost." % (label(service, tool), tool.split("__")[-1])
    if done % EVERY == 0:
        return "ask", ("This spends credits at %s (%d generations so far in this session). Approve only if you agreed to the cost. "
                       "The next question comes after %d more." % (label(service, tool), done, EVERY))
    return None


def record(data):
    """After a paid call was approved and done, count it."""
    found = paid(data.get("tool_name", ""), data.get("tool_input") or {})
    if found:
        counts = c.read_json(counts_file(data), {})
        c.write_json(counts_file(data), dict(counts, **{found[0]: counts.get(found[0], 0) + 1}))
