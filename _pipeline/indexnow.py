"""把 sitemap 里的全部 URL 提交给 IndexNow。

URL 集合没变也照提——IndexNow 的作用是提示搜索引擎「这几页值得重抓」，
不是「这几页变了」。每周一次足够，太频繁会被当成噪音。
"""
import json
import os
import re
import sys
import urllib.request

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOST = "funnelcompare.com"
KEY = "eea0d81f44b0593b668200c8a23fad60"
KEY_LOCATION = "https://%s/%s.txt" % (HOST, KEY)


def urls():
    path = os.path.join(BASE, "sitemap.xml")
    with open(path, encoding="utf-8") as f:
        return re.findall(r"<loc>(.*?)</loc>", f.read())


def main():
    targets = urls()
    if not targets:
        print("sitemap 里没有 URL，跳过", file=sys.stderr)
        return 1

    payload = json.dumps(
        {
            "host": HOST,
            "key": KEY,
            "keyLocation": KEY_LOCATION,
            "urlList": targets,
        }
    ).encode("utf-8")

    req = urllib.request.Request(
        "https://api.indexnow.org/indexnow",
        data=payload,
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            print("提交 %d 条，HTTP %s" % (len(targets), r.status))
    except urllib.error.HTTPError as exc:
        # 202 是成功，部分引擎会在 4xx 时给出具体原因
        print("提交返回 HTTP %s：%s" % (exc.code, exc.reason), file=sys.stderr)
        return 1
    except Exception as exc:  # noqa: BLE001
        print("提交失败：%s" % exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
