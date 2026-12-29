#!/usr/bin/env python3
"""Merge public configuration JSON only; never request media or individual streams."""
import argparse
import ipaddress
import json
import re
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MAX_BYTES = 4 * 1024 * 1024
MAX_VOD, MAX_LIVE = 100, 50
PUBLIC_PARAMS = {"ac", "from", "t", "wd", "pg", "ids", "h", "limit", "page"}

def text(value):
    return value.strip()[:160] if isinstance(value, str) else ""

def public_url(value, *, vod=False):
    if not isinstance(value, str):
        return None
    u = value.strip()
    if len(u) > 2048 or re.search(r"[\x00-\x20]", u):
        return None
    try:
        p = urllib.parse.urlsplit(u)
        host = p.hostname
        if p.scheme not in ("http", "https") or not host or p.username or p.password:
            return None
        if host.lower() == "localhost" or host.lower().endswith((".local", ".localhost", ".internal")):
            return None
        try:
            if not ipaddress.ip_address(host).is_global:
                return None
        except ValueError:
            if "." not in host:
                return None
        # Avoid accidentally publishing credentials or signed URLs.
        if any(k.lower() not in PUBLIC_PARAMS for k, _ in urllib.parse.parse_qsl(p.query, keep_blank_values=True)):
            return None
        path = p.path.rstrip("/") if vod else p.path
        return urllib.parse.urlunsplit((p.scheme.lower(), p.netloc.lower(), path, p.query, ""))
    except (ValueError, UnicodeError):
        return None

def canonical(entry, *, live=False):
    url = public_url(entry.get("url") if live else entry.get("url") or entry.get("api"), vod=not live)
    if not url or entry.get("isAdult") is True:
        return None
    out = {"name": text(entry.get("name")) or urllib.parse.urlsplit(url).hostname, "url": url}
    extra = "epg" if live else "detail"
    value = public_url(entry.get(extra))
    if value:
        out[extra] = value
    if not live:
        out["isAdult"] = False
    return out

def parse(doc, fmt):
    if not isinstance(doc, dict):
        raise ValueError("Expected JSON object")
    if fmt == "libretv":
        raw_vod, raw_live = doc.get("sources", []), doc.get("liveSources", [])
    elif fmt == "tvbox":
        raw_vod, raw_live = doc.get("sites", []), doc.get("lives", [])
    else:
        raise ValueError("Unknown format: " + fmt)
    if not isinstance(raw_vod, list) or not isinstance(raw_live, list):
        raise ValueError("Invalid source arrays")
    vod = [canonical(r) for r in raw_vod if isinstance(r, dict) and (fmt == "libretv" or r.get("type") == 1)]
    live = [canonical(r, live=True) for r in raw_live if isinstance(r, dict) and (fmt == "libretv" or r.get("type") == 0)]
    vod, live = [x for x in vod if x], [x for x in live if x]
    if not vod and not live:
        raise ValueError("Empty/invalid source list")
    return vod, live

def fetch(item):
    repo = item["repository"]
    path = item["path"]
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo) or not re.fullmatch(r"[A-Za-z0-9_./-]+\.json", path) or ".." in path.split("/"):
        raise ValueError("Invalid upstream path")
    url = "https://raw.githubusercontent.com/" + repo + "/main/" + path
    request = urllib.request.Request(url, headers={"User-Agent": "public-config-registry/1.0", "Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=30) as response:
        if urllib.parse.urlsplit(response.geturl()).hostname != "raw.githubusercontent.com":
            raise ValueError("Unexpected redirect")
        data = response.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("Config too large")
    return json.loads(data)

def build(registry, fixture_dir=None):
    vod, live, log = {}, {}, []
    for item in registry["upstreams"]:
        if not item.get("enabled"):
            continue
        if fixture_dir:
            doc = json.loads((fixture_dir / (item["id"] + ".json")).read_text(encoding="utf-8"))
        else:
            doc = fetch(item)
        v, l = parse(doc, item["format"])
        log.append({"id": item["id"], "vod": len(v), "live": len(l)})
        for source in v:
            vod.setdefault(source["url"], source)
        for source in l:
            live.setdefault(source["url"], source)
    # Manual entries remain available even when an upstream removes them.
    for raw in registry.get("manualVodSources", []):
        if raw.get("enabled") is not True:
            continue
        source = canonical(raw)
        if not source:
            raise ValueError("Invalid manual VOD URL")
        vod[source["url"]] = source
    for raw in registry.get("manualLiveSources", []):
        source = canonical(raw, live=True)
        if not source:
            raise ValueError("Invalid manual live URL")
        # Manual name takes precedence if it also exists in an upstream.
        live[source["url"]] = source
    if not vod and not live:
        raise ValueError("No valid sources; previous output retained")
    if len(vod) > MAX_VOD or len(live) > MAX_LIVE:
        raise ValueError(f"LibreTV limits exceeded ({len(vod)} VOD / {len(live)} live); curate the registry before publishing")
    payload = {"name": "PinGu 公开源配置", "version": 2, "sources": list(vod.values()), "liveSources": list(live.values())}
    status = {"lastSuccessfulSync": datetime.now(timezone.utc).isoformat(timespec="seconds"), "vod": len(vod), "live": len(live), "upstreams": log, "manualVod": sum(x.get("enabled") is True for x in registry.get("manualVodSources", [])), "note": "仅校验配置格式与去重，未测试媒体播放或版权授权。"}
    return payload, status

def write_json(path, obj):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixtures", type=Path, help="Test against local JSON snapshots instead of networking")
    parser.add_argument("--output", type=Path, default=ROOT)
    args = parser.parse_args()
    registry = json.loads((ROOT / "upstreams.json").read_text(encoding="utf-8"))
    payload, status = build(registry, args.fixtures)
    args.output.mkdir(parents=True, exist_ok=True)
    write_json(args.output / "libretv-sources.json", payload)
    write_json(args.output / "status.json", status)
    print(f"Built {status['vod']} VOD / {status['live']} live")

if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"Configuration update failed: {error}", file=sys.stderr)
        raise SystemExit(1)
