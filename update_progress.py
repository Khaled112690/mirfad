#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""يحدّث progress.json ونسخته المضمّنة في progress.html، ويقدر يبعتها للمستودع.

أمثلة:
  python3 update_progress.py --project "قائمة الرواة الموحّدة" --percent 75
  python3 update_progress.py --project "المِرفَد — تطبيق الحديث" --next "تجربة التصميم على الموبايل"
  python3 update_progress.py --decision "مفتاح Claude: شحن ولا مجاني" --state "اتقرر: شحن"
  python3 update_progress.py --project "قائمة الرواة الموحّدة" --percent 75 --push

الـpush محتاج واحد من اتنين:
  - متغيّر بيئة GITHUB_TOKEN (توكن fine-grained عليه Contents: Read and write للمستودع)
  - أو يكون الملف جوه نسخة git عندك على الجهاز، والفرع متظبّط للـpush

بلا --push بيعدّل الملفات محليًا وخلاص.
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
except Exception:  # pragma: no cover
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


def find(items, key, name):
    for it in items:
        if it.get(key) == name:
            return it
    for it in items:
        if str(it.get(key, "")).startswith(name):
            return it
    return None


def apply(data, a, log):
    if a.project:
        pr = find(data.setdefault("projects", []), "name", a.project)
        if pr is None:
            sys.exit("مفيش مشروع بالاسم ده: %s" % a.project)
        if a.percent is not None:
            old = pr.get("percent")
            pr["percent"] = max(0, min(100, int(a.percent)))
            log.append("نسبة «%s»: %s ← %s" % (pr["name"], old, pr["percent"]))
        if a.status is not None:
            pr["status"] = a.status
            log.append("حالة «%s»: %s" % (pr["name"], a.status))
        if a.next is not None:
            pr["next"] = a.next
            log.append("الخطوة الجاية لـ«%s»: %s" % (pr["name"], a.next))
        if a.fact:
            pr["facts"] = list(a.fact)
            log.append("حقائق «%s»: %d" % (pr["name"], len(a.fact)))
        for extra in a.add_fact or []:
            pr.setdefault("facts", []).append(extra)
            log.append("حقيقة جديدة لـ«%s»: %s" % (pr["name"], extra))

    if a.tool:
        tl = find(data.setdefault("tools", []), "name", a.tool)
        if tl is None:
            tl = {"name": a.tool, "note": a.note or ""}
            data["tools"].append(tl)
            log.append("أداة جديدة: %s" % a.tool)
        elif a.note is not None:
            tl["note"] = a.note
            log.append("ملاحظة «%s»: %s" % (a.tool, a.note))

    if a.decision:
        dc = find(data.setdefault("decisions", []), "text", a.decision)
        if dc is None:
            sys.exit("مفيش قرار بالنص ده: %s" % a.decision)
        dc["state"] = a.state or dc.get("state", "")
        log.append("قرار «%s»: %s" % (dc["text"], dc["state"]))


def sync_html(html_path, data):
    """يستبدل نسخة البيانات المضمّنة جوه progress.html بين العلامتين."""
    with open(html_path, encoding="utf-8") as f:
        html = f.read()
    payload = json.dumps(data, ensure_ascii=False, indent=1).replace("</", "<\\/")
    pattern = re.compile(r"(<!--fallback-start-->.*?<script id=\"fallback\" type=\"application/json\">)(.*?)(</script>.*?<!--fallback-end-->)", re.S)
    if not pattern.search(html):
        print("! ملقيتش بلوك البيانات المضمّنة في %s — سيبت الملف زي ما هو" % html_path)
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
    ok = []
    for path in files:
        with open(path, "rb") as f:
            raw = f.read()
        api = "https://api.github.com/repos/%s/contents/%s" % (repo, os.path.basename(path))
        sha = None
        try:
            cur = gh_request(api + "?ref=" + branch, token)
            sha = cur.get("sha")
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
        body = {
            "message": message,
            "content": base64.b64encode(raw).decode("ascii"),
            "branch": branch,
        }
        if sha:
            body["sha"] = sha
        res = gh_request(api, token, method="PUT", body=body)
        ok.append("%s (%s)" % (os.path.basename(path), (res.get("commit") or {}).get("sha", "")[:7]))
    return ok


def push_git(files, message):
    folder = os.path.dirname(os.path.abspath(files[0]))
    subprocess.run(["git", "add", "--"] + [os.path.basename(f) for f in files], cwd=folder, check=True)
    subprocess.run(["git", "commit", "-m", message], cwd=folder, check=True)
    subprocess.run(["git", "push"], cwd=folder, check=True)
    return ["git push ok"]


def main():
    ap = argparse.ArgumentParser(description="تحديث progress.json ورفعه")
    ap.add_argument("--file", default=os.path.join(HERE, "progress.json"))
    ap.add_argument("--html", default=os.path.join(HERE, "progress.html"))
    ap.add_argument("--project", help="اسم المشروع (أو بدايته)")
    ap.add_argument("--percent", type=int)
    ap.add_argument("--status")
    ap.add_argument("--next")
    ap.add_argument("--fact", action="append", help="حقيقة كاملة؛ تكرارها يستبدل القائمة")
    ap.add_argument("--add-fact", action="append")
    ap.add_argument("--tool")
    ap.add_argument("--note")
    ap.add_argument("--decision")
    ap.add_argument("--state")
    ap.add_argument("--message", default="تحديث لوحة التقدّم")
    ap.add_argument("--repo", default=DEFAULT_REPO)
    ap.add_argument("--branch", default=DEFAULT_BRANCH)
    ap.add_argument("--no-html", action="store_true", help="ما تلمسش progress.html")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--push", action="store_true")
    a = ap.parse_args()

    if not any([a.project, a.tool, a.decision]):
        ap.error("محتاج --project أو --tool أو --decision")

    data = load(a.file)
    log = []
    apply(data, a, log)
    if not log:
        sys.exit("مفيش حاجة اتغيّرت — زوّد قيمة زي --percent")
    data["updated_at"] = now_iso()

    print("\n".join("- " + x for x in log))
    print("- آخر تحديث: %s" % data["updated_at"])

    if a.dry_run:
        print("\n(dry-run: مفيش كتابة ولا رفع)")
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
