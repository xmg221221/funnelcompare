import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://funnelcompare.com"
SITE_URL = BASE + "/"
API = "https://ssl.bing.com/webmaster/api.svc/json/SubmitUrlbatch?apikey="
SITEMAP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "sitemap.xml")

key = os.environ.get("BING_API_KEY", "").strip()
if not key:
    print("BING_API_KEY not set — skipping Bing submission (IndexNow still covers this deploy).")
    sys.exit(0)

with open(SITEMAP, encoding="utf-8") as f:
    urls = re.findall(r"<loc>(.*?)</loc>", f.read())
if not urls:
    print("sitemap.xml has no <loc> entries")
    sys.exit(1)

ok = 0
for i in range(0, len(urls), 500):
    batch = urls[i:i + 500]
    payload = json.dumps({"siteUrl": SITE_URL, "urlList": batch}).encode()
    req = urllib.request.Request(
        API + urllib.parse.quote(key, safe=""),
        data=payload,
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            body = r.read().decode("utf-8", "ignore").strip()
            print(f"batch {i // 500 + 1}: HTTP {r.status} {body[:200]}")
            if r.status != 200:
                sys.exit(1)
            ok += len(batch)
    except urllib.error.HTTPError as e:
        print(f"batch {i // 500 + 1}: HTTP {e.code} {e.read().decode('utf-8', 'ignore')[:300]}")
        sys.exit(1)
    except Exception as e:
        print(f"batch {i // 500 + 1}: {e}")
        sys.exit(1)

print(f"submitted {ok}/{len(urls)} URLs to Bing URL Submission API")
