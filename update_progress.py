#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""يغيّر نسبة مشروع (أو حالته/ملاحظته) في progress.json ويزامن النسخة المضمّنة في progress.html.

أمثلة:
  python3 update_progress.py --list
  python3 update_progress.py --project "ربط رجال البخاري بكتب الرجال" --percent 52
  python3 update_progress.py --project "قائمة الرواة وتوحيد الصيغ" --percent 82 --move "٠٤:١٠ — خلصت مراجعة الأسماء المفردة"
  python3 update_progress.py --project "مصادر كتب الرجال" --percent 71 --note "٥ من ٧ كتب" --push

الرفع (--push) محتاج واحد من اتنين:
  - متغيّر بيئة GITHUB_TOKEN (fine-grained عليه Contents: Read and write للمستودع)
  - أو الملف جوه نسخة git على الجهاز والفرع متظبّط

بلا --push بيعدّل الملفين محليًا بس. الصفحة الحيّة بتقرأ progress.json كل ٣٠ ثانية،
فبمجرد الرفع الأرقام بتتغيّر لوحدها من غير refresh.
"""
import argparse
import base64
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime

try:
    from zoneinfo import ZoneInfo
    CAIRO = ZoneInfo("Africa/Cairo")
except Exception:
    CAIRO = None

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_REPO = "Khaled112690/mirfad"
DEFAULT_BRANCH = "main"


def now_iso():
    if CAIRO is not None:
        return datetime.now(CAIRO).replace(microsecond=0).isoformat()
    return datetime.now().astimezone().replace(microsecond=0).isoformat()


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


def find(items, name):
    for it in items:
        if it.get("name") == name:
            return it
    hits = [it for it in items if str(it.get("name", "")).startswith(name)]
    if len(hits) == 1:
        return hits[0]
    if len(hits) > 1:
        sys.exit("الاسم بيطابق أكتر من مشروع: " + " · ".join(h["name"] for h in hits))
    return None


def sync_html(html_path, data):
    with open(html_path, encoding="utf-8") as f:
        html = f.read()
    payload = json.dumps(data, ensure_ascii=False, indent=1).replace("</", "<\\/")
    pattern = re.compile(r"(<!--fallback-start-->.*?<script id=\"fallback\" type=\"application/json\">)(.*?)(</script>.*?<!--fallback-end-->)", re.S)
    if not pattern.search(html):
        print("! ملقيتش بلوك البيانات المضمّنة في %s" % html_path)
        return False
    html = pattern.sub(lambda m: m.group(1) + payload + m.group(3), html, count=1)
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html)
    return True


def gh_request(url, token, method="GET", body=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", "Bearer " + token)
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("X-GitHub-Api-Version", "2022-11-28")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


def push_api(repo, branch, files, message, token):
    done = []
    for path in files:
        with open(path, "rb") as f:
            raw = f.read()
        api = "https://api.github.com/repos/%s/contents/%s" % (repo, os.path.basename(path))
        sha = None
        try:
            sha = gh_request(api + "?ref=" + branch, token).get("sha")
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
        body = {"message": message, "content": base64.b64encode(raw).decode("ascii"), "branch": branch}
        if sha:
            body["sha"] = sha
        res = gh_request(api, token, method="PUT", body=body)
        done.append("%s (%s)" % (os.path.basename(path), (res.get("commit") or {}).get("sha", "")[:7]))
    return done


def push_git(files, message):
    folder = os.path.dirname(os.path.abspath(files[0]))
    subprocess.run(["git", "add", "--"] + [os.path.basename(f) for f in files], cwd=folder, check=True)
    subprocess.run(["git", "commit", "-m", message], cwd=folder, check=True)
    subprocess.run(["git", "push"], cwd=folder, check=True)
    return ["git push ok"]


def main():
    ap = argparse.ArgumentParser(description="تحديث نسب progress.json")
    ap.add_argument("--file", default=os.path.join(HERE, "progress.json"))
    ap.add_argument("--html", default=os.path.join(HERE, "progress.html"))
    ap.add_argument("--project", help="اسم المشروع (أو بدايته)")
    ap.add_argument("--percent", type=int)
    ap.add_argument("--status")
    ap.add_argument("--move", help="آخر حركة، مثال: «٠٤:١٠ — اتنشر»")
    ap.add_argument("--note")
    ap.add_argument("--list", action="store_true", help="اعرض المشاريع ونسبها واخرج")
    ap.add_argument("--message", default="تحديث صفحة التقدّم")
    ap.add_argument("--repo", default=DEFAULT_REPO)
    ap.add_argument("--branch", default=DEFAULT_BRANCH)
    ap.add_argument("--no-html", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--push", action="store_true")
    a = ap.parse_args()

    data = load(a.file)

    if a.list:
        for p in data.get("projects", []):
            print("%3d٪  %-42s %s" % (p.get("percent", 0), p.get("name", ""), p.get("status", "")))
        print("آخر تحديث: %s" % data.get("updated_at", ""))
        return

    if not a.project:
        ap.error("محتاج --project (أو --list)")

    pr = find(data.setdefault("projects", []), a.project)
    if pr is None:
        sys.exit("مفيش مشروع بالاسم ده: %s" % a.project)

    log = []
    if a.percent is not None:
        new = max(0, min(100, int(a.percent)))
        log.append("نسبة «%s»: %s ← %s" % (pr["name"], pr.get("percent"), new))
        pr["percent"] = new
    if a.status is not None:
        pr["status"] = a.status
        log.append("حالة «%s»: %s" % (pr["name"], a.status))
    if a.move is not None:
        pr["last_move"] = a.move
        log.append("آخر حركة: %s" % a.move)
    if a.note is not None:
        pr["note"] = a.note
        log.append("ملاحظة: %s" % a.note)

    if not log:
        sys.exit("مفيش حاجة اتغيّرت — زوّد --percent أو --status أو --move أو --note")

    data["updated_at"] = now_iso()
    print("\n".join("- " + x for x in log))
    print("- آخر تحديث: %s" % data["updated_at"])

    if a.dry_run:
        print("(dry-run: مفيش كتابة ولا رفع)")
        return

    save(a.file, data)
    files = [a.file]
    if not a.no_html and os.path.exists(a.html):
        if sync_html(a.html, data):
            files.append(a.html)
    print("اتكتب: " + ", ".join(os.path.basename(f) for f in files))

    if not a.push:
        print("بلا --push: الملفات اتعدّلت محليًا بس.")
        return

    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    try:
        if token:
            done = push_api(a.repo, a.branch, files, a.message, token)
            print("اترفع على %s (%s): %s" % (a.repo, a.branch, ", ".join(done)))
            print("الصفحة: https://%s.github.io/%s/progress.html" % (a.repo.split("/")[0].lower(), a.repo.split("/")[1]))
        elif os.path.isdir(os.path.join(os.path.dirname(os.path.abspath(a.file)), ".git")):
            print("\n".join(push_git(files, a.message)))
        else:
            sys.exit("مش قادر أرفع: مفيش GITHUB_TOKEN، والمجلد مش نسخة git. الملفات اتعدّلت محليًا.")
    except urllib.error.HTTPError as e:
        sys.exit("الرفع فشل (HTTP %s): %s" % (e.code, e.read().decode("utf-8", "replace")[:400]))


if __name__ == "__main__":
    main()
