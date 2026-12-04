"""每周定价巡检：抓官方页、算指纹、发现变化就报告。

机器不替人改价格数字。站点的全部信誉建立在「页面上的每个数字都能回到
厂商官方定价页」这一条上，所以这里只做三件事：抓、比、报。真正改
_pipeline/data/plans.json 的动作留给人——一次误报的价格，比晚一周更新
的伤害大得多。

抓取走 r.jina.ai 文本渲染代理：kartra 有 Cloudflare 拦截、getresponse
是前端渲染，直连拿不到价格。代理返回的是渲染后的正文，按日期/时间把
易变字段归一化后再算指纹，避免每次都因为页脚年份变化而误报。
"""
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATE = os.path.join(BASE, "_pipeline", "state")
DATA = os.path.join(BASE, "_pipeline", "data", "plans.json")

PROXY = "https://r.jina.ai/"
UA = "Mozilla/5.0 (compatible; FunnelCompareBot/1.0; +https://funnelcompare.com/)"


def fetch(url, tries=2):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(
                PROXY + url,
                headers={"User-Agent": UA, "Accept": "text/plain"},
            )
            with urllib.request.urlopen(req, timeout=90) as r:
                body = r.read().decode("utf-8", "replace")
            if len(body) < 500:
                raise ValueError("payload too short: %d bytes" % len(body))
            return body
        except Exception as exc:  # noqa: BLE001
            last = exc
            if i + 1 < tries:
                time.sleep(8)
    raise RuntimeError(str(last))


def normalise(text):
    """去掉每次抓取都会变的部分，只留下有意义的内容差异。"""
    t = text
    t = re.sub(r"\d{4}-\d{2}-\d{2}(?:T[\d:.+\-Z]+)?", "<date>", t)
    t = re.sub(r"\b\d{1,2}:\d{2}(?::\d{2})?\b", "<time>", t)
    t = re.sub(r"\b\d+\s+(?:minutes?|hours?|days?)\s+ago\b", "<ago>", t, flags=re.I)
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def money(text):
    found = re.findall(r"\$\s?\d[\d,]*(?:\.\d{1,2})?", text)
    cleaned = {re.sub(r"\s", "", f) for f in found}
    return sorted(cleaned, key=lambda s: float(s[1:].replace(",", "")))


def main():
    with open(DATA, encoding="utf-8") as f:
        sources = json.load(f)["meta"]["sources"]

    os.makedirs(STATE, exist_ok=True)
    hash_path = os.path.join(STATE, "hashes.json")
    previous = {}
    if os.path.exists(hash_path):
        with open(hash_path, encoding="utf-8") as f:
            previous = json.load(f)

    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    current, changed, broken = {}, [], []
    lines = ["# 定价巡检 · %s" % stamp, ""]

    for slug, url in sources.items():
        try:
            body = normalise(fetch(url))
        except Exception as exc:  # noqa: BLE001
            broken.append(slug)
            lines.append("- %s — **抓取失败**：%s" % (slug, exc))
            print("FAIL %s: %s" % (slug, exc), file=sys.stderr)
            if slug in previous:
                current[slug] = previous[slug]
            continue

        digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
        prices = money(body)
        old = previous.get(slug)
        entry = {"sha": digest, "prices": prices, "checked": stamp, "source": url}
        current[slug] = entry

        if old is None:
            lines.append("- %s — 首次建档，%d 个价格点" % (slug, len(prices)))
        elif old.get("sha") != digest:
            changed.append(slug)
            added = [p for p in prices if p not in set(old.get("prices", []))]
            removed = [p for p in old.get("prices", []) if p not in set(prices)]
            lines.append(
                "- %s — **页面有变更**；新增价格 %s；消失价格 %s"
                % (slug, ", ".join(added) or "无", ", ".join(removed) or "无")
            )
        else:
            lines.append("- %s — 无变化" % slug)

    with open(hash_path, "w", encoding="utf-8") as f:
        json.dump(current, f, ensure_ascii=False, indent=2)

    if changed:
        lines += ["", "## 需要人工确认", ""]
        lines.append(
            "以下厂商定价页与上次存档不同。核对官方页面后，手工改 "
            "`_pipeline/data/plans.json`，再让流水线重跑一次即可。"
        )
        for slug in changed:
            lines.append("- %s → %s" % (slug, sources[slug]))

    with open(os.path.join(STATE, "report.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    with open(os.path.join(STATE, "changed.json"), "w", encoding="utf-8") as f:
        json.dump({"changed": changed, "broken": broken, "checked": stamp}, f)

    print("changed=%d broken=%d total=%d" % (len(changed), len(broken), len(sources)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
