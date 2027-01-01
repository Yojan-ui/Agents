#!/usr/bin/env python3
"""Check a finished video before it is posted: format, sound, black or frozen parts, pace, and a contact sheet to look at.

python3 video_check.py final.mp4 [--for reels|shorts|tiktok|wide] [--sheet sheet.jpg]

Needs ffmpeg and ffprobe. Exit 1 when a PROBLEM is found. NOTE lines are advice, not platform rules.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys

VERTICAL = {"reels": 180, "shorts": 180, "tiktok": 600}


def run(cmd, timeout=600):
    r = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=timeout)
    return r.returncode, r.stdout, r.stderr


def probe(path):
    code, out, err = run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path])
    if code:
        raise ValueError(err.strip()[:200] or "not a readable video")
    data = json.loads(out)
    video = next((s for s in data["streams"] if s["codec_type"] == "video" and not s.get("disposition", {}).get("attached_pic")), None)
    if not video:
        raise ValueError("there is no picture in this file")
    w, h = int(video["width"]), int(video["height"])
    turn = next((abs(int(d["rotation"])) for d in video.get("side_data_list", []) if "rotation" in d), 0)
    if turn in (90, 270):
        w, h = h, w
    num, den = (video.get("avg_frame_rate") or "0/1").split("/")
    return {"w": w, "h": h, "fps": float(num) / float(den) if float(den) else 0.0, "codec": video["codec_name"], "pix": video.get("pix_fmt", "?"),
            "seconds": float(data["format"].get("duration") or video.get("duration") or 0), "mb": int(data["format"].get("size", 0)) / 1e6,
            "audio": next((s["codec_name"] for s in data["streams"] if s["codec_type"] == "audio"), None)}


def watch(path, audio):
    """One pass over the whole file for cuts, black and frozen parts, loudness and silence."""
    graph = "[0:v]scale=320:-2,split=3[a][b][c];[a]blackdetect=d=0.3:pix_th=0.10,nullsink;[b]freezedetect=n=0.001:d=1.5,nullsink;" \
            "[c]select='gt(scene,0.3)',showinfo[v]"
    cmd = ["ffmpeg", "-hide_banner", "-nostdin", "-i", path, "-filter_complex"]
    if audio:
        cmd += [graph + ";[0:a:0]silencedetect=n=-45dB:d=0.7,ebur128=peak=true[s]", "-map", "[v]", "-map", "[s]"]
    else:
        cmd += [graph, "-map", "[v]"]
    code, _, err = run(cmd + ["-fps_mode", "passthrough", "-f", "null", "-"])
    if code:
        raise ValueError("ffmpeg could not read it to the end: " + " ".join(err.strip().splitlines()[-1:])[:200])
    loud, peak = re.findall(r"^\s+I:\s+(-?[\d.]+|-inf) LUFS", err, re.M), re.findall(r"^\s+Peak:\s+(-?[\d.]+|-inf) dBFS", err, re.M)
    return {"cuts": [float(x) for x in re.findall(r"showinfo.*pts_time:([\d.]+)", err)],
            "black": [(float(a), float(b)) for a, b in re.findall(r"black_start:([\d.]+).*?black_duration:([\d.]+)", err)],
            "frozen": [float(x) for x in re.findall(r"freeze_start: ([\d.]+)", err)],
            "silence": [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", err)],
            "loud": float(loud[-1]) if loud else None, "peak": float(peak[-1]) if peak else None}


def judge(v, s, target):
    bad, note = [], []
    if v["pix"] != "yuv420p" or v["codec"] not in ("h264", "hevc"):
        bad.append("%s with %s may not play on phones. Export H.264 with yuv420p" % (v["codec"], v["pix"]))
    if target in VERTICAL:
        if v["w"] >= v["h"]:
            bad.append("%dx%d is not vertical" % (v["w"], v["h"]))
        elif abs(v["w"] / v["h"] - 9 / 16) > 0.02:
            note.append("%dx%d is not 9:16, so the app adds bars or crops" % (v["w"], v["h"]))
        if min(v["w"], v["h"]) < 720:
            bad.append("%dx%d is too small. Use 1080x1920" % (v["w"], v["h"]))
        elif min(v["w"], v["h"]) < 1080:
            note.append("%dx%d is below 1080x1920" % (v["w"], v["h"]))
        if v["seconds"] > VERTICAL[target]:
            bad.append("%.0f seconds is over the %d that %s recommends or accepts" % (v["seconds"], VERTICAL[target], target))
    elif target == "wide" and v["w"] <= v["h"]:
        bad.append("%dx%d is not wide" % (v["w"], v["h"]))
    if not v["audio"]:
        note.append("there is no sound track")
    elif s["loud"] is None or s["loud"] < -60:
        bad.append("the sound track is silent")
    else:
        if not -18 <= s["loud"] <= -11:
            note.append("loudness is %.1f LUFS. About -14 is common for social video" % s["loud"])
        if s["peak"] is not None and s["peak"] > -0.5:
            note.append("the sound peaks at %.1f dB and may crackle. Keep it under -1" % s["peak"])
        if any(t < 0.2 for t in s["silence"]):
            note.append("it opens in silence")
    for start, length in s["black"]:
        (bad if start < 0.1 or start + length < v["seconds"] - 0.5 else note).append("black picture at %.1f s for %.1f s" % (start, length))
    for start in s["frozen"]:
        note.append("the picture stands still from %.1f s. Check that this is wanted" % start)
    if target in VERTICAL and v["seconds"] > 6 and (not s["cuts"] or s["cuts"][0] > 4):
        note.append("no cut in the first 4 seconds. Fine only if something keeps moving")
    return bad, note


def sheet(path, seconds, out):
    """Twelve frames: the first three seconds closely, then the rest evenly."""
    times = [0, .5, 1, 2] + [2 + (seconds - 2.2) * i / 8 for i in range(1, 9)] if seconds > 4 else [seconds * i / 12 for i in range(12)]
    inputs = [x for t in times for x in ("-ss", "%.2f" % t, "-i", path)]
    parts = ["[%d:v]trim=end_frame=1,scale=270:480:force_original_aspect_ratio=decrease,pad=270:480:(ow-iw)/2:(oh-ih)/2,setsar=1[f%d]" % (i, i) for i in range(12)]
    layout = "|".join("%d_%d" % (i % 6 * 270, i // 6 * 480) for i in range(12))
    graph = ";".join(parts) + ";" + "".join("[f%d]" % i for i in range(12)) + "xstack=inputs=12:layout=%s" % layout
    code, _, err = run(["ffmpeg", "-hide_banner", "-nostdin", "-y", "-v", "error"] + inputs + ["-filter_complex", graph, "-frames:v", "1", "-update", "1", out])
    if code:
        raise ValueError("no contact sheet: " + err.strip()[:200])
    return times


def main(argv):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("video")
    p.add_argument("--for", dest="target", choices=sorted(VERTICAL) + ["wide"], default="reels")
    p.add_argument("--sheet", help="write a picture with twelve frames here")
    a = p.parse_args(argv)
    for folder in ("~/.local/bin", "/opt/homebrew/bin", "/usr/local/bin"):  # not every shell has these on its path
        os.environ["PATH"] += os.pathsep + os.path.expanduser(folder)
    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        print("NOT CHECKED: ffmpeg is not installed. On a Mac: brew install ffmpeg")
        return 2
    path = os.path.abspath(a.video)
    try:
        v = probe(path)
        s = watch(path, v["audio"])
        bad, note = judge(v, s, a.target)
        shots = len(s["cuts"]) + 1
        print("%dx%d, %.1f s, %.0f fps, %s, %s, %.1f MB" % (v["w"], v["h"], v["seconds"], v["fps"], v["codec"], v["audio"] or "no sound", v["mb"]))
        print("About %d shots, %.1f s each. First cut at %s. Loudness %s" % (
            shots, v["seconds"] / shots, "%.1f s" % s["cuts"][0] if s["cuts"] else "none", "%.1f LUFS" % s["loud"] if s["loud"] is not None else "none"))
        if a.sheet:
            times = sheet(path, v["seconds"], os.path.abspath(a.sheet))
            print("Contact sheet %s, frames at %s s. Open it and look" % (a.sheet, ", ".join("%.1f" % t for t in times)))
    except (ValueError, KeyError, OSError, subprocess.TimeoutExpired) as e:
        print("PROBLEM %s" % e)
        return 1
    for b in bad:
        print("PROBLEM " + b)
    for n in note:
        print("NOTE " + n)
    print("Not checked: whether the words are right, and how it feels. Watch it once.")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
