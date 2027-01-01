#!/usr/bin/env python3
"""Relay audio lessons forwarded to the bot into the target channel with titles.

Flow: خالد forwards (title message, then the audio message) from the source
channel to the bot. This script polls the bot, pairs each title with the audio
that follows it, and republishes the audio in TARGET_CHAT with the title as
caption. State (update offset + pending title + counters) lives in
state/relay.json and is committed back by the workflow.
"""
import json, os, sys, time, urllib.parse, urllib.request

def _token():
    t = os.environ.get("TELEGRAM_BOT_TOKEN")
    if t:
        return t.strip()
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".tg_token")
    with open(here, encoding="utf-8") as f:
        return f.read().strip()


TOKEN = _token()
TARGET = os.environ.get("TARGET_CHAT", "@turath_alsalaf")
OWNER = os.environ.get("OWNER_CHAT", "8435987")
BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "state")
STATE_PATH = os.path.join(BASE, "relay.json")
INBOX = os.path.join(BASE, "inbox.jsonl")
API = "https://api.telegram.org/bot%s/" % TOKEN


def call(method, **params):
    data = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None}).encode()
    for attempt in range(3):
        try:
            with urllib.request.urlopen(API + method, data=data, timeout=60) as r:
                return json.load(r)
        except Exception as e:  # network hiccup / 429
            if attempt == 2:
                return {"ok": False, "error": str(e)}
            time.sleep(3 * (attempt + 1))


def load_state():
    try:
        with open(STATE_PATH, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"offset": 0, "pending_title": None, "posted": 0, "failed": 0}


def save_state(s):
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(s, f, ensure_ascii=False, indent=1)


def audio_of(msg):
    for key in ("audio", "voice", "document"):
        if key in msg:
            return key, msg[key]
    return None, None


OUTBOX = os.path.join(BASE, "outbox.json")


def drain_outbox():
    """Post queued messages to TARGET and mark them sent."""
    try:
        with open(OUTBOX, encoding="utf-8") as f:
            items = json.load(f)
    except Exception:
        return 0
    sent = 0
    for it in items:
        if it.get("sent"):
            continue
        r = call("sendMessage", chat_id=TARGET, text=it["text"], disable_web_page_preview="true")
        if r.get("ok"):
            it["sent"] = True
            it["message_id"] = r["result"]["message_id"]
            sent += 1
            print("outbox posted:", it["text"][:50].replace("\n", " "))
        else:
            print("outbox failed:", r)
            break
        time.sleep(1.5)
    if sent:
        with open(OUTBOX, "w", encoding="utf-8") as f:
            json.dump(items, f, ensure_ascii=False, indent=1)
    return sent


def main():
    drain_outbox()
    s = load_state()
    res = call("getUpdates", offset=s["offset"], limit=100, timeout=0)
    if not res.get("ok"):
        print("getUpdates failed:", res)
        return 0
    updates = res.get("result", [])
    print("updates:", len(updates))
    for u in updates:
        s["offset"] = max(s["offset"], u["update_id"] + 1)
        msg = u.get("message") or u.get("channel_post") or {}
        chat_id = str((msg.get("chat") or {}).get("id", ""))
        if chat_id != OWNER:
            # anything else is a report from another user: queue it for the
            # narrator-review wake instead of acting on it here.
            with open(INBOX, "a", encoding="utf-8") as f:
                f.write(json.dumps({
                    "update_id": u["update_id"],
                    "chat_id": chat_id,
                    "from": (msg.get("from") or {}).get("username"),
                    "date": msg.get("date"),
                    "text": msg.get("text") or msg.get("caption") or "",
                    "kind": "audio" if "audio" in msg or "voice" in msg else "text",
                }, ensure_ascii=False) + "\n")
            continue
        kind, obj = audio_of(msg)
        text = (msg.get("text") or msg.get("caption") or "").strip()
        if kind is None:
            if text:
                s["pending_title"] = text
                print("title stored:", text[:60])
            continue
        title = s.get("pending_title") or text or "درس صوتي"
        s["pending_title"] = None
        r = call(
            "sendAudio",
            chat_id=TARGET,
            audio=obj["file_id"],
            caption=title[:1000],
            parse_mode=None,
        )
        if r.get("ok"):
            s["posted"] = s.get("posted", 0) + 1
            print("posted:", title[:60])
        else:
            s["failed"] = s.get("failed", 0) + 1
            print("send failed:", r)
        time.sleep(1.2)
    save_state(s)
    print("state:", {k: s[k] for k in ("offset", "posted", "failed") if k in s})
    return 0


if __name__ == "__main__":
    sys.exit(main())
