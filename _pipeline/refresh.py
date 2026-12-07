"""每周定价巡检：抓官方页、算指纹、发现变化就报告。

机器不替人改价格数字。站点的全部信誉建立在「页面上的每个数字都能回到
厂商官方定价页」这一条上，所以这里只做三件事：抓、比、报。真正改
_pipeline/data/plans.json 的动作留给人——一次误报的价格，比晚一周更新
的伤害大得多。

抓取走 r.jina.ai 文本渲染代理：kartra 有 Cloudflare 拦截、getresponse
是前端渲染，直连拿不到价格。代理返回的是渲染后的正文，按日期/时间把
易变字段归一化后再算指纹，避免每次都因为页脚年份变化而误报。

两类噪音单独处理，不让它们变成假警报：
- 反爬拦截：返回的是 Cloudflare 挑战页，标记为「需人工核对」；
- 渲染不稳：同一页面这次比上次短/长三成以上，判为抓取不完整，不报告变更。
"""
import hashlib
import json
import os
import re
import sys
import time
import urllib.request
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATE = os.path.join(BASE, "_pipeline", "state")
DATA = os.path.join(BASE, "_pipeline", "data", "plans.json")

PROXY = "https://r.jina.ai/"
UA = "Mozilla/5.0 (compatible; FunnelCompareBot/1.0; +https://funnelcompare.com/)"

# 反爬页面常见的字样，命中即视为没抓到正文
BLOCK_MARKERS = (
    "just a moment",
    "attention required",
    "enable javascript and cookies",
    "verify you are human",
    "access denied",
)


class Blocked(Exception):
    """抓回来的不是正文。"""


def _get(url, timeout=75):
    req = urllib.request.Request(
        PROXY + url,
        headers={"User-Agent": UA, "Accept": "text/plain"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def fetch(url, tries=2, wait=20):
    last = None
    for i in range(tries):
        try:
            body = _get(url)
            head = body[:2000].lower()
            if len(body) < 500:
                raise Blocked("正文只有 %d 字节" % len(body))
            if any(m in head for m in BLOCK_MARKERS):
                raise Blocked("返回的是反爬挑战页")
            return body
        except Exception as exc:  # noqa: BLE001
            last = exc
            if i + 1 < tries:
                time.sleep(wait)
    raise last if last else RuntimeError("unknown")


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
    current, changed, cosmetic, broken, blocked, unstable = {}, [], [], [], [], []
    lines = ["# 定价巡检 · %s" % stamp, ""]

    for slug, url in sources.items():
        try:
            body = normalise(fetch(url))
        except Blocked as exc:
            blocked.append(slug)
            lines.append("- %s — 被反爬拦截（%s），需人工打开页面看一眼" % (slug, exc))
            print("BLOCKED %s: %s" % (slug, exc), file=sys.stderr)
            if slug in previous:
                current[slug] = previous[slug]
            continue
        except Exception as exc:  # noqa: BLE001
            broken.append(slug)
            lines.append("- %s — **抓取失败**：%s" % (slug, exc))
            print("FAIL %s: %s" % (slug, exc), file=sys.stderr)
            if slug in previous:
                current[slug] = previous[slug]
            continue

        digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
        prices = money(body)
        size = len(body)
        old = previous.get(slug)
        entry = {
            "sha": digest,
            "size": size,
            "prices": prices,
            "checked": stamp,
            "source": url,
        }
        current[slug] = entry

        if old is None:
            lines.append("- %s — 首次建档，%d 个价格点" % (slug, len(prices)))
        elif old.get("sha") == digest:
            lines.append("- %s — 无变化" % slug)
        else:
            prev_size = old.get("size") or 0
            ratio = size / prev_size if prev_size else 1.0
            if not 0.7 <= ratio <= 1.4:
                unstable.append(slug)
                lines.append(
                    "- %s — 指纹变了但正文长度从 %d 变到 %d，判为本次渲染不完整，不计变更"
                    % (slug, prev_size, size)
                )
            else:
                added = [p for p in prices if p not in set(old.get("prices", []))]
                removed = [p for p in old.get("prices", []) if p not in set(prices)]
                if not added and not removed:
                    # 页面结构/文案/广告位变了但价格点一个没动——不值得开 issue
                    cosmetic.append(slug)
                    lines.append(
                        "- %s — 页面内容有细微变动，价格点未变，不计变更" % slug
                    )
                else:
                    changed.append(slug)
                    lines.append(
                        "- %s — **价格点有变化**；新增价格 %s；消失价格 %s"
                        % (slug, ", ".join(added) or "无", ", ".join(removed) or "无")
                    )

    with open(hash_path, "w", encoding="utf-8") as f:
        json.dump(current, f, ensure_ascii=False, indent=2)

    if changed:
        lines += ["", "## 需要人工确认", ""]
        lines.append(
            "以下厂商的定价页里价格点真的变了。核对官方页面后，手工改 "
            "`_pipeline/data/plans.json`，再让流水线重跑一次即可。"
        )
        for slug in changed:
            lines.append("- %s → %s" % (slug, sources[slug]))

    if cosmetic:
        lines += ["", "## 页面有变动但价格点没变（不用处理）", ""]
        for slug in cosmetic:
            lines.append("- %s → %s" % (slug, sources[slug]))

    if blocked or broken or unstable:
        lines += ["", "## 本次没拿干净的", ""]
        for slug in blocked:
            lines.append("- %s — 反爬拦截，值得手点一次；连续多周如此就换来源" % slug)
        for slug in broken:
            lines.append("- %s — 网络或代理出错" % slug)
        for slug in unstable:
            lines.append("- %s — 渲染不完整，下周再看" % slug)

    with open(os.path.join(STATE, "report.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    with open(os.path.join(STATE, "changed.json"), "w", encoding="utf-8") as f:
        json.dump(
            {
                "changed": changed,
                "cosmetic": cosmetic,
                "blocked": blocked,
                "broken": broken,
                "unstable": unstable,
                "checked": stamp,
            },
            f,
        )

    print(
        "changed=%d cosmetic=%d blocked=%d broken=%d unstable=%d total=%d"
        % (len(changed), len(cosmetic), len(blocked), len(broken), len(unstable), len(sources))
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
