import json, os, re, sys

# 本脚本就在 site/_pipeline/ 下，上两级即站点根目录。
# 2026-12-22 从 funnelcompare\scripts\check.py 挪进仓库，规则从此有版本记录。
OUT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
fail = []
pages = []
for root, dirs, files in os.walk(OUT):
    if "index.html" in files:
        pages.append(os.path.relpath(root, OUT).replace("\\", "/"))
pages.sort()

for p in pages:
    fp = os.path.join(OUT, p, "index.html")
    h = open(fp, encoding="utf-8").read()
    slug = "" if p == "." else p + "/"
    if h.count('class="answer"') != 1:
        fail.append((slug, f"answer blocks = {h.count('class=\"answer\"')}"))
    lds = re.findall(r'<script type="application/ld\+json">(.*?)</script>', h, re.S)
    if len(lds) < 2:
        fail.append((slug, f"ld+json = {len(lds)}"))
    for i, s in enumerate(lds):
        try:
            json.loads(s)
        except Exception as e:
            fail.append((slug, f"ld+json[{i}] invalid: {e}"))
            break
    # services/ 是唯一一个刻意不放联盟链接的页面：它卖的是委托服务，正文里
    # 明说"没有厂商为这些付费"，塞一个赞助按钮会自相矛盾。
    # editorial-policy/ 与 methodology/ 同理：信任页上挂推广按钮，等于把
    # "排序不受佣金影响"这句话自己拆掉，所以这两页也不要求 sponsored 链接。
    # omnisend-pricing/ 的主 CTA 产品（Omnisend）目前没有联盟账号，
    # 按"只挂已批准渠道"的规则，这页本来就不该出现 sponsored 链接；
    # 2026-12-22 起明确豁免，不为过检查而硬塞一个联盟按钮。
    # csv-cleaner 是免费工具页，不是比价页：它卖的是"自己动手"，页尾只承接
    # 超出工具能力的清洗单。给它挂一个联盟按钮会自相矛盾，因此豁免。
    # store-website-templates/ 卖的是本站自己的模板（$19 一次买断），页面上没有也不该有
    # 厂商联盟链接——和 services/ 同一条理由，因此豁免 sponsored 检查。
    NO_AFF_PAGE = {"services", "editorial-policy", "methodology", "omnisend-pricing", "csv-cleaner",
                   "store-website-templates"}
    if p not in NO_AFF_PAGE and 'rel="sponsored nofollow noopener"' not in h:
        fail.append((slug, "no sponsored link"))
    # 只抓"模板/字段没渲染出来"的形态，不抓英文单词。
    # 历史教训：此前用裸子串 "None" 判断，把正文里的
    # "None of the other tracked tools…" 误报成字面量泄漏（omnisend-pricing）。
    for bad in ("{money(", "{CAPTURED}"):
        if bad in h:
            fail.append((slug, f"literal leak: {bad}"))
    if re.search(r">None<|\$None|None%|>None\b(?=\s*</)", h):
        fail.append((slug, "literal leak: None"))
    # nan 必须按整词判断：联盟链接里的 tenantId 含有 nan 三个字母，子串匹配会误报
    if re.search(r"\bnan\b", h):
        fail.append((slug, "literal leak: nan"))
    if h.count("<h1") != 1:
        fail.append((slug, f"h1 count = {h.count('<h1')}"))

pair_slugs = [p + "/" for p in pages if "-vs-" in p]
for slug in pair_slugs:
    h = open(os.path.join(OUT, slug, "index.html"), encoding="utf-8").read()
    if "Related comparisons" not in h:
        fail.append((slug, "missing related block"))

# sitemap
sm = open(os.path.join(OUT, "sitemap.xml"), encoding="utf-8").read()
locs = re.findall(r"<loc>(.*?)</loc>", sm)
print(f"pages on disk: {len(pages)}  sitemap locs: {len(locs)}")
if len(locs) != len(pages):
    fail.append(("sitemap", f"{len(locs)} vs {len(pages)} pages"))

# llms.txt
ll = open(os.path.join(OUT, "llms.txt"), encoding="utf-8").read()
print(f"llms.txt lines: {ll.count(chr(10))}, bytes: {len(ll.encode())}")
for slug in locs:
    u = slug.replace("https://funnelcompare.com/", "")
    if f"/{u}" not in ll:
        fail.append(("llms.txt", f"missing {u}"))

# data
try:
    d = json.load(open(os.path.join(OUT, "data", "plans.json"), encoding="utf-8"))
    print(f"plans.json products: {len(d.get('products', {}))}")
except Exception as e:
    fail.append(("data/plans.json", str(e)))

# 限时促销守卫：促销标注必须与截止时间一致
from datetime import datetime, timezone

try:
    _d = json.load(open(os.path.join(OUT, "data", "plans.json"), encoding="utf-8"))
    _lp = _d["products"]["leadpages"]
    _raw = (_lp.get("promo_ends_utc") or "").replace("Z", "+00:00")
    _end = datetime.fromisoformat(_raw) if _raw else None
    if _end and _end.tzinfo is None:
        _end = _end.replace(tzinfo=timezone.utc)
    _active = bool(_end) and datetime.now(timezone.utc) < _end
    _h = open(os.path.join(OUT, "leadpages-pricing", "index.html"), encoding="utf-8").read()
    _has = 'class="box promo"' in _h
    print(f"promo: active={_active} rendered={_has} ends={_raw}")
    if _active and not _has:
        fail.append(("leadpages-pricing", "促销仍在有效期，但页面没有限时标注"))
    if (not _active) and _has:
        fail.append(("leadpages-pricing", "促销已过期，页面仍标注限时价 —— 需要重新 render 并上线"))
except Exception as e:
    fail.append(("promo-guard", str(e)))

print("\n== FAIL ==" if fail else "\n== ALL GREEN ==")
for slug, msg in fail:
    print(f"  {slug or '/'}: {msg}")
sys.exit(1 if fail else 0)
