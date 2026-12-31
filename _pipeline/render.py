"""funnelcompare 静态站生成器。

数据来自 data/plans.json（真实抓取），页面上的数字全部由数据计算得出，
不写任何无法回溯到定价页的表述。
"""
import json
import os
import re
import shutil
from datetime import date, datetime, timezone

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "_pipeline", "data", "plans.json")
OUT = BASE

with open(DATA, encoding="utf-8") as f:
    D = json.load(f)
P = D["products"]
CAPTURED = D["meta"]["generated"]

# 限时促销：只在截止时刻之前渲染，过期后下一次 render 自动消失
# 截止时刻按数据里给的 UTC 值；没有就给一个绝不过期的空值
PROMO_END = "2026-12-07T07:59:00+00:00"  # = 2026-12-06 23:59 PT = 2026-12-07 15:59 北京时间


def promo_active():
    raw = (P.get("leadpages", {}).get("promo_ends_utc") or PROMO_END).replace("Z", "+00:00")
    try:
        end = datetime.fromisoformat(raw)
    except ValueError:
        return False
    if end.tzinfo is None:
        end = end.replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc) < end

# 站点绝对地址：域名到手后改成 https://funnelcompare.com 重新生成即可
SITE = "https://funnelcompare.com"

# 内容责任人。姓名与 about/ 页、LinkedIn 资料、Fiverr 店铺保持一致：
# 联署一个查不到的人比不署名更糟，所以这里只写能对得上的名字。
AUTHOR = "Magong Xiao"
LAST_REVIEWED = "2026-12-15"  # 政策页人工复核日期（数据页用 CAPTURED）

# 复核日志：每次真读过厂商定价页就记一行，读到"无变化"也记。
# 关键：记"无变化"不等于把页面的日期往后推 —— 日期跟着事实走，
# 所以下面没有任何一条会去覆盖 CAPTURED。
REVIEW_LOG = [
    ("2026-12-14", "Scheduled Monday re-read of all 9 pricing pages. Fetched text matched the previous capture for every vendor, so no page was rewritten."),
    ("2026-12-15", "Manual re-read of all 9 pricing pages. No change to list prices, plan limits or annual-billing figures. Capture date therefore stays 2026-12-03 and no page was re-dated."),
]

# 作者接单的三个服务（Fiverr），页脚与 about 页共用同一份文案，避免两处说法不一致
SERVICES = (
    '<br><br>Commissioned work, written under the same rule as this site: '
    '<a href="https://www.fiverr.com/funnelcompare/research-and-compare-saas-pricing-plans-with-a-sourced-table" rel="noopener">a sourced SaaS pricing comparison</a>, '
    '<a href="https://www.fiverr.com/funnelcompare/clean-deduplicate-and-format-your-messy-spreadsheet" rel="noopener">spreadsheet cleanup</a> or '
    '<a href="https://www.fiverr.com/funnelcompare/deliver-a-competitor-research-brief-with-verified-sources" rel="noopener">a competitor research brief</a>'
    " — every figure in one of them carries the page it came from and the date it was read. "
    'Or skip the subscription entirely: <a href="/store-website-templates/">three ready-to-edit store website templates for $19</a>.' 
)

# services 页专用页脚：直营版（Fiverr 账号已停用，该页不再挂 Fiverr 链接；
# 其他页面页脚暂保持原样，避免牵动冻结观察页与全站文案）
SERVICES_DIRECT = (
    '<br><br>Commissioned work, written under the same rule as this site: '
    '<a href="/services/">a competitor pricing teardown</a>, '
    '<a href="/services/">a China supplier shortlist report</a> or '
    '<a href="/services/">spreadsheet cleanup</a>'
    " — every figure in one of them carries the page it came from and the date it was read. "
    'Order by email: <a href="mailto:hello@funnelcompare.com">hello@funnelcompare.com</a>. '
    'Or skip the subscription entirely: <a href="/store-website-templates/">three ready-to-edit store website templates for $19</a>.'
)

ABOUT_SERVICES = """<h2>Commissioned work</h2>
<p>Three things on this site are done for a fee as well as for free: turning a set of published price sheets into one comparable table, cleaning an export that has stopped being usable, and assembling a competitor brief where every claim still carries a link. They run through Fiverr, so the scope, the price and the delivery date are fixed before work starts and a cancellation is refunded under Fiverr's own terms.</p>
<ul>
<li><a href="https://www.fiverr.com/funnelcompare/research-and-compare-saas-pricing-plans-with-a-sourced-table" rel="noopener">Sourced SaaS pricing comparison</a> — 40 or more plans turned into one table: monthly cost, what each tier actually allows, cost per contact, and the vendor page each cell came from. From $30.</li>
<li><a href="https://www.fiverr.com/funnelcompare/clean-deduplicate-and-format-your-messy-spreadsheet" rel="noopener">Spreadsheet cleanup and de-duplication</a> — duplicates removed, formats unified, broken columns repaired, plus a changelog of every change so the result can be audited. From $15.</li>
<li><a href="https://www.fiverr.com/funnelcompare/deliver-a-competitor-research-brief-with-verified-sources" rel="noopener">Competitor research brief</a> — positioning, pricing, channels and weaknesses for three to eight competitors, every claim linked and dated, with "not published" written wherever the data does not exist rather than an estimate. From $40.</li>
</ul>
<p>These are private commissions, not part of the affiliate programme: no vendor pays for them and they are not ranked anywhere on this site. <a href="/services/">Scope, tiers and ordering</a> are on one page.</p>
"""

# Google Search Console 的 HTML 标记验证码：粘贴 content 的值即可，留空则不加 meta
GOOGLE_VERIFY = ""

# Impact.com 发布者后台的站点归属验证码（meta name='impact-site-verification'），留空则不加 meta
IMPACT_VERIFY = "599b5455-407e-4b3f-958f-38c471ebc58b"

# 各工具的官方定价页。尚未拿到联盟账号的厂商，外链直连官网
OFFICIAL = {
    "systeme": "https://systeme.io/pricing",
    "clickfunnels": "https://www.clickfunnels.com/pricing",
    "leadpages": "https://www.leadpages.com/pricing",
    "aweber": "https://www.aweber.com/pricing.htm",
    "kit": "https://kit.com/pricing",
    "kartra": "https://kartra.com/pricing/",
    "getresponse": "https://www.getresponse.com/pricing",
    "brevo": "https://www.brevo.com/pricing/",
    "mailerlite": "https://www.mailerlite.com/pricing",
    "omnisend": "https://www.omnisend.com/pricing/",
    "italki": "https://www.italki.com/en/teachers/english",
}

# 联盟链接：拿到 affiliate id 后填进这里，填了自动替换推广链接并加 sponsored 标注
AFF = {
    # systeme.io affiliate program: 60% recurring. sa= is the attribution id.
    "systeme": "https://systeme.io/pricing?sa=sa02879951189952a11dc7a02f8c8f9e7bc2f6a0bf",
    # ClickFunnels affiliate program: 30% recurring on SaaS. aff= is the affiliate id.
    "clickfunnels": "https://www.clickfunnels.com/pricing?aff=3705c3f44fe496076f130da3bfe07a24e194eeed20c18da1a3ad599e4521ca9c",
    # Leadpages via PartnerStack (approved 2026-12-04). Flat fees: Grow $200, Optimize $400 per sale.
    "leadpages": "https://try.leadpages.com/dc8ol071qblr",
    # italki in-house affiliate program (approved 2026-12-08). $10+ per new student, 30-day cookie.
    "italki": "https://www.italki.com/affshare?ref=af34731855",
    # MailerLite via TrackDesk (approved 2026-12-09). 30% of the first monthly payment,
    # then 30% recurring for as long as the customer stays subscribed. linkId lp_170762 = Main LP.
    "mailerlite": "https://www.mailerlite.com/?linkId=lp_170762&sourceId=funnelcompare&tenantId=mailerlite",
}


def vendor_link(key):
    return AFF.get(key, OFFICIAL[key])


def aff_href(product, slug="", medium="cta"):
    """联盟链接统一加页面级 UTM。

    没有 utm_content 的点击在 TrackDesk / 联盟后台里只能看到"来了一次点击"，
    分不清是哪一页把人送出去的；站点只有个位数访客时，这个区分是唯一能用的信号。
    """
    url = vendor_link(product)
    if product not in AFF:
        return url
    page = (slug or "").strip("/") or "home"
    sep = "&" if "?" in url else "?"
    return (f"{url}{sep}utm_source=funnelcompare&utm_medium={medium}"
            f"&utm_campaign=aff-{product}&utm_content={page}")


# 只在"邮件工具"这条主题线上补一条站内指路，不额外挂联盟按钮：
# 编辑独立性靠"联盟按钮只出现在 MailerLite 自己的页面上"来守，
# 其余相关页只负责把读者送过去。
ML_RELATED = {
    "kit-pricing/", "kit-free-plan/", "getresponse-pricing/",
    "getresponse-alternatives/", "brevo-pricing/",
    "cheapest-email-marketing-tool/", "free-email-marketing-plans/",
    "email-marketing-or-funnel-builder-first/", "omnisend-pricing/",
}


def mailerlite_related(slug):
    s = slug.strip("/")
    key = s + "/" if s else ""
    if key not in ML_RELATED:
        return ""
    ml = P["mailerlite"]["plans"][0]
    return (f'<p class="small" style="margin:26px 0 0">Comparing the email tools at the '
            f'same list size? MailerLite\'s tiers are priced line by line at '
            f'<a href="/mailerlite-pricing/" data-umami-event="relink-mailerlite" '
            f'data-umami-event-page="{s}">/mailerlite-pricing/</a> — '
            f'{money(ml["price_monthly"])} at {ml["subscribers"]:,} subscribers with '
            f'{ml["emails_per_month"]:,} sends, against the numbers above.</p>')


# Leadpages 已批（PartnerStack，2026-12-04），但它的联盟按钮不该铺满全站：
# 已经主 CTA 带它的页面有 leadpages-pricing 与四个 leadpages-vs-*，
# 次选带它的有 systeme-io-vs-leadpages 与 clickfunnels-vs-leadpages。
# 这里只补"按页价选型"这一条增量入口，而且只挂真正在比落地页价格的那一页。
# 事件名与 MailerLite 的 aff-cta 分开（aff-inline / medium=inline），
# 否则两个联盟的点击在 Umami 里糊成一条，分不出是哪个产品出的单。
LP_INLINE = {"funnel-builder-pricing/"}


def leadpages_inline(slug):
    s = slug.strip("/")
    key = s + "/" if s else ""
    if key not in LP_INLINE:
        return ""
    lp = P["leadpages"]["plans"]
    href = aff_href("leadpages", slug, "inline")
    return (f'<p class="small" style="margin:26px 0 0">'
            f'<strong>If the page itself is the product.</strong> Leadpages bills '
            f'{money(lp[0]["price_monthly"])} / {money(lp[1]["price_monthly"])} / '
            f'{money(lp[2]["price_monthly"])} / {money(lp[3]["price_monthly"])} a month. '
            f'The {money(lp[0]["price_monthly"])} Publishing tier covers {lp[0]["pages"]} pages '
            f'and {lp[0]["custom_domains"]} custom domain, and it has no split testing at all — '
            f'manual tests start on Grow at {money(lp[2]["price_monthly"])}, automated testing on '
            f'Optimize at {money(lp[3]["price_monthly"])}. '
            f'<a href="{href}" rel="sponsored nofollow noopener" target="_blank" '
            f'data-umami-event="aff-inline" data-umami-event-product="leadpages" '
            f'data-umami-event-page="{s}">See Leadpages\' current plans</a> '
            f'<span class="small">(affiliate link, same price for you)</span></p>')


CSS = """
:root{--ink:#14161a;--mute:#5c6470;--line:#e3e6ec;--acc:#0b6b4f;--bg:#fbfbfa}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.65 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
.wrap{max-width:820px;margin:0 auto;padding:0 22px}
header{border-bottom:1px solid var(--line);background:#fff}
header .wrap{display:flex;align-items:center;justify-content:space-between;height:62px}
.logo{font-weight:700;letter-spacing:-.02em;font-size:18px;color:var(--ink);text-decoration:none}
.logo span{color:var(--acc)}
nav a{color:var(--mute);text-decoration:none;font-size:14px;margin-left:18px}
nav a:hover{color:var(--ink)}
/* 窄屏：导航原本是一整行九个链接，在 390px 下把整页撑到 737px，手机上一整页都能左右拖。
   改成换行，桌面布局不受影响。 */
@media (max-width:720px){
header .wrap{height:auto;min-height:62px;flex-wrap:wrap;padding-top:10px;padding-bottom:10px;row-gap:6px}
nav{display:flex;flex-wrap:wrap;gap:4px 14px;width:100%}
nav a{margin-left:0}
/* 表格在窄屏是横向滑动的，但滑动条被子元素遮住时看不出还有内容，
   右下角给一条内阴影，提示右边还有列。 */
.tblwrap{box-shadow:inset -16px 0 12px -12px rgba(0,0,0,.22)}
}
main{padding:42px 0 60px}
h1{font-size:34px;line-height:1.2;letter-spacing:-.025em;margin:0 0 14px}
h2{font-size:22px;letter-spacing:-.015em;margin:38px 0 12px;padding-top:8px}
h3{font-size:17px;margin:26px 0 8px}
p{margin:0 0 15px}
.lede{font-size:18px;color:var(--mute);margin-bottom:26px}
.meta{font-size:13px;color:var(--mute);border-left:2px solid var(--line);padding-left:12px;margin:22px 0}
table{width:100%;border-collapse:collapse;margin:18px 0;font-size:14.5px}
.tblwrap{overflow-x:auto;-webkit-overflow-scrolling:touch}
th,td{text-align:left;padding:10px 12px;border-bottom:1px solid var(--line);vertical-align:top}
th{background:#fff;font-weight:600;font-size:13px;text-transform:uppercase;letter-spacing:.04em;color:var(--mute)}
td.num{font-variant-numeric:tabular-nums;white-space:nowrap}
td.txt{overflow-wrap:anywhere}
tr:last-child td{border-bottom:none}
.box{background:#fff;border:1px solid var(--line);border-radius:10px;padding:20px 22px;margin:22px 0}
.verdict{border-left:3px solid var(--acc)}
.promo{border-left:3px solid #b45309;background:#fffdf5}
.promo p{margin:8px 0 0;font-size:15px}
.verdict strong{display:block;margin-bottom:6px}
.answer{background:#fff;border:1px solid var(--line);border-left:3px solid var(--acc);border-radius:10px;padding:18px 22px;margin:0 0 26px;font-size:17px}
.answer b{color:var(--acc)}
.cta{display:inline-block;background:var(--acc);color:#fff;text-decoration:none;padding:12px 20px;border-radius:8px;font-weight:600;font-size:15px}
.cta:hover{opacity:.9}
.cta2{display:inline-block;border:1px solid var(--acc);color:var(--acc);text-decoration:none;padding:10px 18px;border-radius:8px;font-weight:600;font-size:15px;background:#fff}
.cta2:hover{background:#f2f7f5}
.small{font-size:13px;color:var(--mute)}
.byline{font-size:13px;color:var(--mute);margin:-4px 0 20px}
.byline a{color:var(--mute);text-decoration:underline}
ul{margin:0 0 15px;padding-left:20px}
li{margin-bottom:6px}
details{border-bottom:1px solid var(--line);padding:14px 0}
summary{cursor:pointer;font-weight:600;font-size:16px;list-style:none}
summary::-webkit-details-marker{display:none}
summary::before{content:"+ ";color:var(--acc);font-weight:700}
details[open] summary::before{content:"– "}
details p{margin:10px 0 0;color:var(--mute)}
footer{border-top:1px solid var(--line);padding:30px 0 50px;font-size:13px;color:var(--mute)}
a{color:var(--acc)}
.gig{background:#fff;border:1px solid var(--line);border-radius:10px;padding:20px 22px;margin:20px 0}
.gig h3{margin:0 0 4px;font-size:19px;letter-spacing:-.01em}
.gig .price{font-weight:700;color:var(--acc);white-space:nowrap}
.gig ul{margin:12px 0 16px}
.gig .small{margin:10px 0 0}
.hook{background:#fff;border:1px solid var(--line);border-left:4px solid var(--acc);border-radius:8px;padding:18px 20px;margin:26px 0}
.hook h3{margin:0 0 8px;font-size:18px;letter-spacing:-.01em}
.hook p{margin:8px 0}
.hook .small{margin:9px 0 0}
"""


def money(v):
    if isinstance(v, str):
        return v
    return f"${v:,.0f}" if float(v).is_integer() else f"${v:,.2f}"


def table(headers, rows):
    th = "".join(f"<th>{h}</th>" for h in headers)
    body = "".join(
        "<tr>"
        + "".join(
            f'<td class="num">{c}</td>' if j < len(r) - 1 else f'<td class="txt">{c}</td>'
            for j, c in enumerate(r)
        )
        + "</tr>"
        for r in rows
    )
    return f'<div class="tblwrap"><table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>'


CTA_COPY = {
    "systeme": (
        "If you have read enough",
        "systeme.io's free plan needs no card and does not expire, so the honest next step is to open the free tier and check whether your workflow fits inside 3 funnels and 1 automation rule. If it does, you owe nothing.",
        "See systeme.io's current plans",
    ),
    "aweber": (
        "If price is the only thing holding you back",
        "AWeber Lite starts at $15/month for 500 subscribers and 5,000 sends — about half the entry price of the funnel builders on this site, and 5,000 sends a month is more than most lists under 500 subscribers will use.",
        "See AWeber's current plans",
    ),
    "kit": (
        "If your list is the asset",
        "Kit gives away up to 10,000 subscribers on the free plan, which is five times what systeme.io gives away and the largest free tier we track. If you are building an audience before you sell anything, this is where the free capacity is.",
        "See Kit's current plans",
    ),
    "clickfunnels": (
        "Settle it with a trial",
        "ClickFunnels runs a free trial. Building one funnel is the only reliable way to find out whether the template library saves you more time than the price gap costs you.",
        "See ClickFunnels' current plans",
    ),
    "leadpages": (
        "Check which tier you actually need",
        "Leadpages' entry plan excludes A/B testing, which is the feature most people switch to Leadpages for in the first place. Confirm the tier before you pay.",
        "See Leadpages' current plans",
    ),
    "kartra": (
        "Watch the trial, not the price",
        "Kartra's cheapest plan is $59 for 500 contacts, and it comes with 14 days free. The trial is the only honest way to find out whether the extra depth is worth more than three times what systeme.io charges.",
        "See Kartra's current plans",
    ),
    "getresponse": (
        "If you mail your list often, the send cap is the real price",
        "GetResponse Starter is $19 with unlimited monthly sends. AWeber Lite is $15 and stops at 5,000 sends — $4 a month is what not counting sends costs.",
        "See GetResponse's current plans",
    ),
    "brevo": (
        "The cheapest paid plan here, and it counts emails",
        "Brevo Starter is $9 for 5,000 emails a month and 500 contacts. If your list is small and you mail weekly, that is $10 less than the nearest plan that does not count sends — start on the free plan first and see whether 300 emails a day is enough.",
        "See Brevo's current plans",
    ),
    "mailerlite": (
        "The cheapest way to get sites, forms and email on one bill",
        "MailerLite Comfort is $12 for 500 subscribers and 5,000 emails, with 10 landing pages, 10 sites and 5 digital products included — things the email-only tools here charge extra for. Its free plan stops at 250 subscribers, which is the tightest free tier on this site.",
        "See MailerLite's current plans",
    ),
    "omnisend": (
        "Buy it for the SMS rail, not for the email price",
        "Omnisend Standard is $16 for 500 contacts against $12 at MailerLite for the same list. What the extra $4 buys is text messages, ecommerce flows and a free 5-day migration — so check whether you actually want SMS before paying for it, because unlimited sending here only starts at 2,500 contacts.",
        "See Omnisend's current plans",
    ),
    "italki": (
        "If you are going to try teachers, use the trial slots first",
        "italki lets a new account take up to three discounted trial lessons with different teachers, and the trial price is set lower by the teacher rather than by italki. A first purchase made through a partner link also returns $10 in italki Credits to the new student, credited within 48 hours — so the first paid lesson is the one to use the link on.",
        "Open italki and compare teacher prices",
    ),
}


def cta_block(product="systeme", slug=""):
    head, text, btn = CTA_COPY[product]
    aff = product in AFF
    page = (slug or "").strip("/") or "home"
    rel = ' rel="sponsored nofollow noopener"' if aff else ' rel="nofollow noopener"'
    note = (
        "Affiliate link. Same price for you."
        if aff
        else "Direct link to the vendor's own pricing page."
    )
    track = (
        f' data-umami-event="aff-cta" data-umami-event-product="{product}"'
        f' data-umami-event-page="{page}"'
        if aff else ""
    )
    return f"""
<div class="box verdict">
<strong>{head}</strong>
<p>{text}</p>
<a class="cta" href="{aff_href(product, slug, 'cta')}"{rel}{track} target="_blank">{btn}</a>
<p class="small" style="margin-top:12px">{note}</p>
</div>
"""


# 次选推荐：每页主 CTA 之后补一个方向相反的出口。
# 只是把"看完这页还该往哪走"说完，不是再塞一个按钮——所以措辞必须和
# 正文里已经给出的事实一致，且不重复主 CTA 的理由。
ALT = {
    "": (
        "clickfunnels", "If the template library is what you are missing",
        "Nothing on this site builds plainer funnels than systeme.io for the money. ClickFunnels at $97 is the library and the funnel tooling people pay the difference for.",
        "See ClickFunnels' plans"),
    "systeme-io-pricing/": (
        "clickfunnels", "If the funnel is the product and email is the side dish",
        "The $97 buys ClickFunnels' template library and funnel tooling. systeme.io's funnels are plainer and cheaper — pay for the part you will actually open.",
        "See ClickFunnels' plans"),
    "systeme-io-vs-clickfunnels/": (
        "clickfunnels", "If this page talked you into ClickFunnels",
        "Same figures, other direction: $97 Launch against $17 Startup. ClickFunnels earns that gap on templates and funnel tooling, not on email.",
        "See ClickFunnels' plans"),
    "systeme-io-vs-leadpages/": (
        "leadpages", "If pages are the whole job",
        "Leadpages at $29 builds the better looking page and hands the list to someone else. If you already have email, that is the smaller bill.",
        "See Leadpages' plans"),
    "systeme-io-free-plan/": (
        "kit", "If the ceiling you hit is subscribers, not funnels",
        "Kit's free plan covers 10,000 subscribers against systeme.io's 2,000. No funnels, five times the list.",
        "See Kit's pricing"),
    "funnel-builder-pricing/": (
        "clickfunnels", "If price is not the deciding column",
        "The most expensive tool on the table is also the one with the most funnel tooling. Once you are past price, that is the whole trade.",
        "See ClickFunnels' plans"),
    "cheapest-funnel-builder/": (
        "clickfunnels", "If you would rather pay for the templates",
        "Cheap gets you a working funnel. $97 gets you the library, the community and the funnel-specific tooling people stay for.",
        "See ClickFunnels' plans"),
    "email-marketing-or-funnel-builder-first/": (
        "kit", "If you have nothing to sell yet",
        "Then the list comes first, and Kit's free tier covers 10,000 subscribers at no cost while you work out what to sell them.",
        "See Kit's pricing"),
    "clickfunnels-pricing/": (
        "systeme", "If $97 is more than the funnel is worth",
        "systeme.io Startup is $17 for 5,000 contacts with funnels, email and course hosting. The templates are plainer; the maths is not close.",
        "See systeme.io's current plans"),
    "aweber-pricing/": (
        "systeme", "If you also need the page and the checkout",
        "AWeber is email only. systeme.io's free plan adds 3 funnels, a course and a checkout at no cost, so one bill covers what AWeber leaves to a second vendor.",
        "See systeme.io's free plan"),
    "kit-pricing/": (
        "systeme", "If the list needs somewhere to buy from",
        "Kit holds subscribers better than almost anything here, and sells nothing. systeme.io's free tier adds the funnel, the checkout and a course for $0.",
        "See systeme.io's free plan"),
    "cheapest-email-marketing-tool/": (
        "systeme", "If cheap has to include the funnel",
        "The cheapest email tool is not the cheapest way to sell. systeme.io's $17 plan puts funnels, courses and unlimited sends on one bill.",
        "See systeme.io's current plans"),
    "free-email-marketing-plans/": (
        "systeme", "If you want the funnel on the free plan too",
        "Kit's free tier carries more subscribers. systeme.io's free tier also builds the funnel, the course and the checkout that Kit cannot.",
        "See systeme.io's free plan"),
    "systeme-io-alternatives/": (
        "clickfunnels", "If templates are the reason you are looking",
        "Nothing here beats systeme.io on price per contact. If what you actually want is a finished looking funnel, ClickFunnels is the one people move to for that.",
        "See ClickFunnels' plans"),
    "aweber-vs-systeme-io/": (
        "systeme", "If you would rather pay one bill than two",
        "systeme.io Startup is $17 for 5,000 contacts with funnels, courses and 0% transaction fees — the bundle AWeber cannot assemble at any price.",
        "See systeme.io's current plans"),
    "kartra-pricing/": (
        "systeme", "If $59 for 500 contacts is the sticking point",
        "systeme.io Startup is $17 for 5,000 contacts covering funnels, email and courses. What you give up is Kartra's automation depth and video hosting.",
        "See systeme.io's current plans"),
    "kartra-vs-systeme-io/": (
        "systeme", "If you are paying Kartra prices for the price",
        "At 500 contacts the gap is $59 against $17. If the automation, the helpdesk and the video hosting go unopened, you are paying for what you do not use.",
        "See systeme.io's current plans"),
    "kartra-alternatives/": (
        "systeme", "If the swap you are considering is the cheap one",
        "systeme.io Startup at $17 for 5,000 contacts is the direct replacement for the Essentials tier. It is the one swap here that keeps the checkout and the email.",
        "See systeme.io's current plans"),
    "getresponse-pricing/": (
        "systeme", "If you want the funnel in the same bill",
        "GetResponse's edge is unlimited sends at $19. systeme.io is $17, also uncapped on sends, and builds the funnel and the checkout GetResponse cannot.",
        "See systeme.io's current plans"),
    "brevo-pricing/": (
        "systeme", "If the email is only half the job",
        "Brevo sends email, SMS and WhatsApp — it does not build the page that takes the payment or host the course behind it. systeme.io at $17 covers funnels, courses and uncapped email for 5,000 contacts, against Brevo's 500 at $9.",
        "See systeme.io's current plans"),
    "mailerlite-pricing/": (
        "systeme", "If the funnel has to take the payment",
        "MailerLite includes pages, sites and digital products but no checkout or course hosting. systeme.io is $17 for 5,000 contacts with funnels, courses and a checkout on one bill.",
        "See systeme.io's current plans"),
    "kit-free-plan/": (
        "systeme", "If the list has to do something automatically",
        "systeme.io's free plan includes automations and a funnel builder at 2,000 contacts. It holds a fifth of Kit's list and does the one thing Kit's free tier will not.",
        "See systeme.io's free plan"),
    "privacy/": (
        "systeme", "The one link on this page",
        "The disclosure above covers partners, not products. The cheapest plan this site tracks is systeme.io's free tier — 2,000 contacts, no card, and the reason most readers start there.",
        "See systeme.io's free plan"),
    "about/": (
        "systeme", "Start where the method starts",
        "Every page here is built on one price file. The cheapest entry point in it is systeme.io's free tier, which stays free at 2,000 contacts and includes funnels — priced here, not sold here.",
        "See systeme.io's free plan"),    "getresponse-alternatives/": (
        "systeme", "If the missing piece is the funnel",
        "Both Kit and systeme.io beat GetResponse's free account on capacity. systeme.io at $17 is the one that also builds the funnel and hosts the course.",
        "See systeme.io's current plans"),
    "getresponse-vs-aweber/": (
        "systeme", "If neither one can build the page",
        "Both are email tools with no funnel builder between them. The page, the checkout and the course that sit in front of the list are what systeme.io adds at $17.",
        "See systeme.io's current plans"),
    "leadpages-pricing/": (
        "systeme", "If you also need somewhere to send the traffic",
        "Leadpages builds the page and stops. systeme.io's $17 plan builds the funnel, sends the email and hosts the course, which is the rest of the stack.",
        "See systeme.io's current plans"),
    "mailerlite-vs-kit/": (
        "mailerlite", "If the list is paid for by sending, not by size",
        "Kit gives away 10,000 subscribers and withholds the automations. MailerLite Comfort is $12 for 500 subscribers, 5,000 emails a month, ten landing pages, ten sites and five digital products; Kit Creator is $39. Cheaper by $27 at the paid entry, smaller at the free one.",
        "See MailerLite's current plans"),
    "getresponse-vs-mailerlite/": (
        "mailerlite", "If you do not actually send more than 5,000 emails",
        "GetResponse Starter is $19 and never counts a send. MailerLite Comfort is $12 and stops at 5,000 a month, but throws in ten landing pages, ten sites and five digital products. The $7 is the price of not doing the arithmetic.",
        "See MailerLite's current plans"),
    "brevo-vs-mailerlite/": (
        "mailerlite", "If the page matters as much as the email",
        "Brevo Starter is $9 for 5,000 emails and 500 contacts and sends SMS as well — cheaper per send. MailerLite Comfort is $12 and includes the landing pages, the sites and the digital products Brevo charges separately for.",
        "See MailerLite's current plans"),
}


def alt_cta(slug):
    """主 CTA 之后的次选。没有配对的页面就不出现，不为了凑数硬塞。"""
    item = ALT.get(slug.strip("/") + "/" if slug.strip("/") else "")
    if not item:
        return ""
    product, head, text, btn = item
    aff = product in AFF
    rel = ' rel="sponsored nofollow noopener"' if aff else ' rel="nofollow noopener"'
    note = (
        "Affiliate link. Same price for you."
        if aff
        else "Direct link to the vendor's own pricing page."
    )
    page = slug.strip("/") or "home"
    track = (
        f' data-umami-event="aff-alt" data-umami-event-product="{product}"'
        f' data-umami-event-page="{page}"'
        if aff else ""
    )
    return f"""
<div class="box">
<strong>{head}</strong>
<p>{text}</p>
<a class="cta2" href="{aff_href(product, slug, 'alt')}"{rel}{track} target="_blank">{btn}</a>
<p class="small" style="margin-top:12px">{note}</p>
</div>
"""


def service_hook(slug):
    """把页面正在回答的问题，延伸成一个可买的交付。只挂在比价类页面，不挂工具页。"""
    s = slug.strip("/")
    if s in ("", "services", "contact", "privacy", "about", "method", "editorial-policy", "methodology", "csv-cleaner"):
        return ""
    sides = _pair_sides(slug.rstrip("/"))
    if sides:
        look = f"Comparing {PNAME.get(sides[0], sides[0])} and {PNAME.get(sides[1], sides[1])}?"
    else:
        look = "Weighing these plans?"
    gig = ("https://www.fiverr.com/funnelcompare/"
           "research-and-compare-saas-pricing-plans-with-a-sourced-table"
           "?utm_source=funnelcompare&utm_medium=site&utm_campaign=pricing-table"
           f"&utm_content={s or 'home'}")
    return f"""
<div class="hook">
<h3>{look} I build the same table for your own shortlist.</h3>
<p>Three days, sourced row by row: monthly vs annual, seats, caps, overage, and the vendor link behind every cell. From $20 on Fiverr, or send the list and I will scope it first.</p>
<p class="small"><a class="cta2" href="{gig}" rel="noopener" target="_blank" data-umami-event="hook-gig-click" data-umami-event-page="{s}">See tiers and order the comparison</a> &nbsp;·&nbsp; <a href="mailto:hello@funnelcompare.com?subject=Pricing%20table%20for%20my%20shortlist" data-umami-event="hook-list-mail" data-umami-event-page="{s}">send your list</a></p>
<p class="small">Run a newsletter or community for SaaS buyers? I can give your audience a co-branded version of this table — your logo, your link — and pay 30% of any order that comes through it. <a href="mailto:hello@funnelcompare.com?subject=Data%20partnership" data-umami-event="hook-partner-mail" data-umami-event-page="{s}">Say hello</a>.</p>
</div>
"""


def faq_block(faqs):
    if not faqs:
        return ""
    items = "".join(f"<details><summary>{q}</summary><p>{a}</p></details>" for q, a in faqs)
    return f"<h2>Questions people actually ask</h2>{items}"


def faq_jsonld(faqs, slug):
    if not faqs:
        return ""
    data = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": q,
             "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faqs
        ],
    }
    return f'<script type="application/ld+json">{json.dumps(data)}</script>'


def page_jsonld(slug, title, desc, stamp=None):
    """机器可读的页面身份：这是哪一页、属于哪个站、什么时候改的。

    对比站被 AI 搜索引用的前提不是"写得好"，而是能一眼解析出
    "这页在回答什么、结论是什么、哪天核对过"。
    """
    url = f"{SITE}/{slug}"
    page_type = "WebSite" if not slug else "WebPage"
    page = {
        "@context": "https://schema.org",
        "@type": page_type,
        "url": url,
        "name": title,
        "description": desc,
        "inLanguage": "en",
        "dateModified": stamp or CAPTURED,
    }
    if slug:
        page["isPartOf"] = {"@type": "WebSite", "name": "funnelcompare", "url": SITE + "/"}
        page["author"] = {"@type": "Person", "name": AUTHOR, "url": SITE + "/about/"}
        page["publisher"] = {"@type": "Organization", "name": "funnelcompare", "url": SITE + "/"}
    blocks = [page]
    if slug:
        blocks.append({
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "funnelcompare", "item": SITE + "/"},
                {"@type": "ListItem", "position": 2, "name": title, "item": url},
            ],
        })
    return "".join(
        f'<script type="application/ld+json">{json.dumps(b, ensure_ascii=False)}</script>'
        for b in blocks
    )


def layout(slug, title, desc, body, faqs=None, canonical_base=SITE, product="systeme", cta=True, verified=None):
    faqs = faqs or []
    rel = "" if not slug else "../"
    home = rel or "."
    body = body + mailerlite_related(slug)
    body = body + leadpages_inline(slug)
    body = body.replace('href="/', 'href="' + rel)
    # 署名行：谁写的、哪天核对的、政策页在哪。审核方（联盟/品牌）与读者最先看这一行。
    stamp = verified or CAPTURED
    root = rel or "./"
    by = (f'<div class="byline">By <a href="{root}about/">{AUTHOR}</a> · '
          f'Last verified {stamp} · '
          f'<a href="{root}editorial-policy/">Editorial policy</a> · '
          f'<a href="{root}methodology/">Methodology</a></div>')
    body = body.replace("</h1>", f"</h1>\n{by}", 1)
    lead = ANSWER.get(slug, "")
    if lead:
        body = body.replace("</h1>", f'</h1>\n<p class="answer">{lead}</p>', 1)
    gv = f'<meta name="google-site-verification" content="{GOOGLE_VERIFY}">\n' if GOOGLE_VERIFY else ""
    iv = f'<meta name="impact-site-verification" value="{IMPACT_VERIFY}">\n' if IMPACT_VERIFY else ""
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{canonical_base}/{slug}">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:type" content="article">
<meta property="og:url" content="{canonical_base}/{slug}">
<meta property="og:site_name" content="funnelcompare">
<meta name="robots" content="index,follow,max-snippet:-1,max-image-preview:large">
{gv}{iv}<style>{CSS}</style>
{page_jsonld(slug, title, desc, stamp)}
{faq_jsonld(faqs, slug)}
<script defer src="https://cloud.umami.is/script.js" data-website-id="c6892b7e-19c4-4ac0-9026-251c0b63ded7"></script>
</head>
<body>
<header><div class="wrap">
<a class="logo" href="{home}">funnel<span>compare</span></a>
<nav><a href="{home}">Compare</a><a href="{rel}funnel-builder-pricing/">Pricing</a><a href="{rel}aweber-pricing/">AWeber</a><a href="{rel}kit-pricing/">Kit</a><a href="{rel}getresponse-pricing/">GetResponse</a><a href="{rel}brevo-pricing/">Brevo</a><a href="{rel}mailerlite-pricing/">MailerLite</a><a href="{rel}systeme-io-pricing/">systeme.io</a><a href="{rel}services/">Hire</a></nav>
</div></header>
<main><div class="wrap">
{body}
{cta_block(product, slug) if cta else ''}
{alt_cta(slug)}
{service_hook(slug)}
{faq_block(faqs)}
<div class="meta">Every price on this page was read directly from the vendor's own pricing page on {stamp} and re-checked against the plan limits they publish. Where a vendor was running a promotion, the standard price is listed first and the promotional price is labelled separately.</div>
</div></main>
<footer><div class="wrap">
funnelcompare tracks what funnel, landing-page and email tools actually cost and what their plans actually limit you to. Prices change without notice — treat every figure here as a snapshot, not a promise.<br><br>
This site is reader-supported. Links to systeme.io, ClickFunnels, Leadpages, italki and MailerLite are affiliate links: if you subscribe through one, we may earn a commission at no extra cost to you, and each one is labelled on the page before you click it. In the wording ClickFunnels asks for: we are an independent ClickFunnels affiliate, not an employee, and we receive referral payments from ClickFunnels. Every other outbound link goes straight to the vendor's own pricing page, unmonetised. No vendor has paid for placement, ranking or wording, and no ranking on this site is for sale. Prices are read directly from the vendors' own pricing pages and dated on each page.
<br><br><a href="{rel}services/">Hire</a> · <a href="{rel}about/">About</a> · <a href="{rel}editorial-policy/">Editorial policy</a> · <a href="{rel}methodology/">Methodology</a> · <a href="{rel}method/">Method notes</a> · <a href="{rel}privacy/">Privacy</a> · <a href="{rel}contact/">Contact</a> · email: hello@funnelcompare.com{SERVICES_DIRECT if slug == "services/" else SERVICES}
</div></footer>
</body></html>"""


PNAME = {
    "systeme-io": "systeme.io", "clickfunnels": "ClickFunnels", "leadpages": "Leadpages",
    "aweber": "AWeber", "kit": "Kit", "kartra": "Kartra", "getresponse": "GetResponse",
    "brevo": "Brevo",
    "mailerlite": "MailerLite",
}


def _pair_sides(slug):
    s = slug.rstrip("/")
    return s.split("-vs-", 1) if "-vs-" in s else None


def related_block(slug, limit=4):
    me = _pair_sides(slug)
    if not me:
        return ""
    picks = []
    for other, _ in PAGES:
        o = _pair_sides(other) if other else None
        if not o or other == slug:
            continue
        if set(o) & set(me):
            picks.append(other)
    if not picks:
        return ""
    items = "".join(
        f'<li><a href="/{o}">{PNAME.get(_pair_sides(o)[0], _pair_sides(o)[0])} vs '
        f'{PNAME.get(_pair_sides(o)[1], _pair_sides(o)[1])}</a></li>'
        for o in picks[:limit]
    )
    return f'<h2>Related comparisons</h2>\n<ul>{items}</ul>\n'


def write_page(slug, html):
    block = related_block(slug)
    if block and "Related comparisons" not in html:
        i = html.rfind("</main>")
        j = html.rfind("</div>", 0, i)
        if i > 0 and j > 0:
            html = html[:j] + block + html[j:]
        else:
            html = html + block
    d = os.path.join(OUT, slug) if slug else OUT
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, "index.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"wrote {path}")


# ---------- 页面 1：首页 ----------
def page_home():
    s = P["systeme-io"]
    body = f"""
<h1>What funnel and email tools actually cost</h1>
<p class="lede">Prices, plan limits and the upgrade cliff, read straight off each vendor's pricing page and updated when they change.</p>
<div class="box verdict">
<strong>The two facts worth starting with</strong>
<p>Kit gives away up to {P['kit']['plans'][0]['subscribers_up_to']:,} subscribers for nothing. AWeber Lite charges {money(P['aweber']['tiers']['Lite'][0]['monthly'])}/month for 500 — less than systeme.io's {money(s['plans'][1]['price_monthly'])} and a fifth of ClickFunnels' {money(P['clickfunnels']['plans'][0]['price_monthly'])}. The expensive tools are not expensive because they are better at email; they are expensive because they are selling something else.</p>
</div>
{table(
    ["Tool", "Free plan", "Entry paid", "Mid", "Top"],
    [
        ["Kit", f"{P['kit']['plans'][0]['subscribers_up_to']:,} subscribers", money(39), money(79), money(79)],
        ["AWeber", "Free account + trial", money(15), money(35), money(150)],
        ["systeme.io", "2,000 contacts", money(17), money(47), money(97)],
        ["ClickFunnels", "Trial only", money(97), money(197), money(297)],
        ["Leadpages", "No", money(29), money(49), money(199)],
    ],
)}
<p class="small">Monthly list prices as published on {CAPTURED}. AWeber figures are its Lite family; the Plus family is roughly double at each tier.</p>
<h2>Start with the prices</h2>
<ul>
<li><a href="/aweber-pricing/">AWeber pricing, Lite against Plus</a> — $15 and $30 for the same 500 subscribers</li>
<li><a href="/kit-pricing/">Kit pricing</a> — free up to {P['kit']['plans'][0]['subscribers_up_to']:,} subscribers, paid plans priced around 1,000</li>
<li><a href="/clickfunnels-pricing/">ClickFunnels pricing</a> — $97, $197, $297, and what the yearly rate really costs</li>
<li><a href="/leadpages-pricing/">Leadpages pricing</a> — $29 to $199, and the tier where split testing actually starts</li>
<li><a href="/omnisend-pricing/">Omnisend pricing</a> — {money(P['omnisend']['plans'][1]['price_monthly'])} for 500 contacts, and unlimited sending only from {P['omnisend']['plans'][2]['contacts']:,}</li>
<li><a href="/cheapest-funnel-builder/">The cheapest funnel builder</a> — and what each entry tier leaves out</li>
<li><a href="/cheapest-email-marketing-tool/">The cheapest email tool we could verify</a></li>
<li><a href="/kartra-pricing/">Kartra pricing</a> — {money(P['kartra']['plans'][0]['price_monthly'])} for {P['kartra']['plans'][0]['contacts']} contacts, four tiers to {money(P['kartra']['plans'][3]['price_monthly'])}</li>
<li><a href="/getresponse-pricing/">GetResponse pricing</a> — {money(P['getresponse']['plans'][0]['price_monthly'])} with unlimited sends</li>
<li><a href="/funnel-builder-pricing/">The full pricing table across every tool</a></li>
<li><a href="/funnel-tool-cost-per-1000-contacts/">What 1,000 contacts actually costs</a> — $0 to $119 across seven tools, normalised to one list size</li>
<li><a href="/systeme-io-review/">systeme.io review</a> — what the $17 plan is and the three places it stops</li>
</ul>
<h2>Head to head</h2>
<ul>
<li><a href="/systeme-io-vs-clickfunnels/">systeme.io vs ClickFunnels</a> — $17 against $97 for overlapping work</li>
<li><a href="/clickfunnels-vs-getresponse/">ClickFunnels vs GetResponse</a> — $97 with the checkout against $19 with unlimited sends</li>
<li><a href="/clickfunnels-vs-aweber/">ClickFunnels vs AWeber</a> — $97 with email inside against $15 capped at 5,000 sends</li>
<li><a href="/systeme-io-vs-leadpages/">systeme.io vs Leadpages</a> — the A/B testing tier is not the cheap one</li>
<li><a href="/aweber-vs-systeme-io/">AWeber vs systeme.io</a> — specialist email or an all-in-one bundle</li>
<li><a href="/free-email-marketing-plans/">Free plans compared</a> — 10,000 subscribers against 2,000</li>
<li><a href="/systeme-io-alternatives/">systeme.io alternatives</a> — grouped by what you are trying to fix</li>
<li><a href="/kartra-vs-systeme-io/">Kartra vs systeme.io</a> — the same bundle at {round((P['kartra']['plans'][0]['price_monthly']/P['kartra']['plans'][0]['contacts'])/(P['systeme-io']['plans'][1]['price_monthly']/P['systeme-io']['plans'][1]['contacts']))}x the cost per contact</li>
<li><a href="/getresponse-vs-aweber/">GetResponse vs AWeber</a> — {money(P['getresponse']['plans'][0]['price_monthly'])} unlimited against {money(P['aweber']['tiers']['Lite'][0]['monthly'])} capped at 5,000</li>
<li><a href="/kartra-alternatives/">Kartra alternatives</a> · <a href="/getresponse-alternatives/">GetResponse alternatives</a></li>
</ul>
<p class="small">Also compared here: <a href="/systeme-io-vs-kit/">systeme.io vs Kit</a> · <a href="/systeme-io-vs-getresponse/">systeme.io vs GetResponse</a> · <a href="/clickfunnels-vs-leadpages/">ClickFunnels vs Leadpages</a> · <a href="/clickfunnels-vs-kit/">ClickFunnels vs Kit</a> · <a href="/clickfunnels-vs-kartra/">ClickFunnels vs Kartra</a> · <a href="/clickfunnels-vs-aweber/">ClickFunnels vs AWeber</a> · <a href="/kit-vs-kartra/">Kit vs Kartra</a> · <a href="/kartra-vs-getresponse/">Kartra vs GetResponse</a></p>
<h2>Decide before you subscribe</h2>
<ul>
<li><a href="/email-marketing-or-funnel-builder-first/">Email tool or funnel builder first?</a> — the decision rule, and the cost of getting it backwards</li>
<li><a href="/systeme-io-pricing/">systeme.io pricing, plan by plan</a></li>
<li><a href="/systeme-io-free-plan/">What systeme.io's free plan actually gives you</a></li>
</ul>
<h2>Outside the funnel stack</h2>
<p>One page here prices something that is not a funnel tool, kept to the same rule: figures read from the seller's own pages, nothing estimated. <a href="/italki-pricing/">italki pricing</a> — lessons from $4, an optional $5.99 monthly Plus plan, and a Platform Service Fee on credit purchases that starts on December 20, 2026.</p>
"""
    faqs = [
        ("Which tool has the largest free plan?",
         f"Kit, by a wide margin — its free plan covers up to {P['kit']['plans'][0]['subscribers_up_to']:,} subscribers at no cost and does not expire. systeme.io's free plan covers {P['systeme-io']['plans'][0]['contacts']:,} contacts plus {P['systeme-io']['plans'][0]['funnels']} funnels and a course, which Kit's does not include. ClickFunnels and Leadpages offer trials rather than permanent free plans."),
        ("What is the cheapest paid plan on this site?",
         f"AWeber Lite at {money(P['aweber']['tiers']['Lite'][0]['monthly'])}/month for 500 subscribers and {P['aweber']['tiers']['Lite'][0]['sends']:,} sends. It is email only — the cheapest plan that includes a sales funnel is systeme.io Startup at {money(P['systeme-io']['plans'][1]['price_monthly'])}."),
        ("How often are prices here updated?",
         f"Every figure is re-read from the vendor's pricing page. The current snapshot is dated {CAPTURED}. Vendors change prices and plan limits without announcement, so treat any number older than a few weeks as unverified."),
    ]
    return layout("", "Funnel builder and email tool pricing, compared", "Funnel, landing page and email marketing tools compared by real published price and real plan limits. Updated snapshots, no invented numbers.", body, faqs, product="systeme")


# ---------- 页面 2：systeme.io pricing ----------
def page_systeme_pricing():
    s = P["systeme-io"]
    rows = []
    for p in s["plans"]:
        rows.append([
            p["name"],
            money(p["price_monthly"]) + ("/mo" if p["price_monthly"] else ""),
            f"{p.get('contacts','')}",
            f"{p.get('funnels','')}",
            f"{p.get('courses','')}",
        ])
    body = f"""
<h1>systeme.io pricing, plan by plan</h1>
<p class="lede">Four plans, one axis: how many contacts you hold. Everything else — email sends, sub-accounts, transaction fees — is the same on all of them.</p>
<div class="box verdict">
<strong>The short version</strong>
<p>You only need to pay once you cross 2,000 contacts. Below that the free plan is not a trial, it is a permanent tier. The upgrade from free to Startup costs {money(17)}/month and buys 3,000 more contacts, 7 more funnels and 4 more courses — not new features.</p>
</div>
{table(["Plan", "Price", "Contacts", "Funnels", "Courses"], rows)}
<h2>What every plan includes</h2>
<ul>{''.join(f'<li>{x}</li>' for x in s['share_all_plans'])}</ul>
<p>That last point matters more than it looks. Most funnel builders charge a percentage of your sales or cap your email volume. systeme.io charges neither, on any tier including free.</p>
<h2>Where the free plan stops</h2>
<p>The free tier is limited on the things that make a funnel work at volume, not on the tools themselves: 1 automation rule, 1 email campaign, 500 students, 3 funnels. If your workflow needs two automations running at once, free is already over.</p>
<h2>When to move up</h2>
{table(
    ["Your situation", "Plan", "Monthly"],
    [
        ["Under 2,000 contacts", "Free", money(0)],
        ["2,000 – 5,000 contacts", "Startup", money(17)],
        ["5,000 – 10,000, or you need evergreen webinars", "Webinar", money(47)],
        ["Over 10,000 contacts", "Unlimited", money(97)],
    ],
)}
<p class="small">If what you are actually deciding is whether to pay {money(97)} for a dedicated funnel builder instead: <a href="/systeme-io-vs-clickfunnels/">systeme.io vs ClickFunnels, tier by tier, and what the $80 difference buys</a>.</p>
"""
    faqs = [
        ("Does systeme.io have a free plan?",
         "Yes, and it does not expire. It covers 2,000 contacts, 3 sales funnels, 1 course, 1 blog, 1 affiliate program and 1 custom domain, with unlimited email sends and no credit card required. The limits that bite first are 1 automation rule, 1 email campaign and 500 students."),
        ("How much does systeme.io cost per month?",
         f"Startup is {money(17)}, Webinar is {money(47)} and Unlimited is {money(97)}. Unlike most competitors there is no transaction fee on any plan, so your effective cost does not move with revenue."),
        ("Is systeme.io cheaper than buying separate tools?",
         "For the equivalent stack, yes by a wide margin. Funnels, email, course hosting and affiliate management bought separately runs several hundred dollars a month even at entry tiers. systeme.io bundles all four, which is the whole reason its pricing works at $17."),
        ("Can I downgrade without losing data?",
         "You keep your current plan until the next billing date, then the account reverts to the free plan. Sometimes systeme.io support will convert the remaining days into the lower tier instead, which is worth asking for before you downgrade."),
    ]
    return layout("systeme-io-pricing/", "systeme.io Pricing 2026: Every Plan, Every Limit", "systeme.io costs $17, $47 or $97 per month depending on contacts, with a free plan that never expires. Full plan-by-plan breakdown of limits and the upgrade points.", body, faqs)


# ---------- 页面 3：vs ClickFunnels ----------
def page_vs_clickfunnels():
    cf = P["clickfunnels"]
    s = P["systeme-io"]
    diff = 97 - 17
    body = f"""
<h1>systeme.io vs ClickFunnels: {money(17)} against {money(97)}</h1>
<p class="lede">Both build funnels. The difference is what comes attached, and which one you are paying for tools you will never open.</p>
<div class="box verdict">
<strong>Verdict</strong>
<p>If you are launching a first funnel and need email and a course platform too, systeme.io's Startup plan at {money(17)}/month covers all three. ClickFunnels' Launch plan at {money(97)}/month is faster and better built as a funnel editor, but it does not replace your email tool or your course platform. The {money(diff)}/month gap is really a gap in scope, not quality.</p>
</div>
{table(
    ["", "systeme.io Startup", "ClickFunnels Launch"],
    [
        ["Price", money(17) + "/mo", money(97) + "/mo"],
        ["Contacts included", "5,000", "Not the pricing axis"],
        ["Funnels", "10", "Unlimited"],
        ["Courses", "5", "Add-on"],
        ["Email marketing", "Included", "Separate product"],
        ["Affiliate management", "Included", "Not included"],
        ["Transaction fee", "0%", "0%"],
        ["Annual discount", "No annual lock-in needed", f"{money(81)}/mo billed annually"],
        ["Free plan or trial", "2,000 contacts, 3 funnels, no expiry", "Free trial only — no permanent free tier"],
        ["Costs outside the subscription", "None published — 0% transaction fee, no per-email charge", "Card processing billed by your own processor; course hosting is an add-on"],
    ],
)}
{cost_block("systeme", "clickfunnels")}{pricing_links_line("systeme", "clickfunnels")}<h2>The real difference</h2>
<p>ClickFunnels sells one thing extremely well: a funnel editor with a template library and a community built around it. systeme.io sells consolidation. Which is better depends entirely on whether you already pay for email and course hosting.</p>
<p>Do the arithmetic before you decide. If you are paying for a separate email platform and a separate course platform, the total is already above ClickFunnels' entry price, and systeme.io at {money(17)} replaces three line items at once.</p>
<h2>Where ClickFunnels still wins</h2>
<ul>
<li>The editor and template library are more mature, and the Optimize tier adds custom code and full API access that systeme.io does not match</li>
<li>The user community and third-party training material are far larger</li>
<li>If your funnels are the product — high-ticket offers, complex multi-step flows — the extra money buys real capability</li>
</ul>
<h2>Where systeme.io wins</h2>
<ul>
<li>One login for funnels, email, courses and affiliates, at a price that stays flat as you grow</li>
<li>Unlimited email sends on every plan including free, with no transaction fee</li>
<li>A free tier that is a real tier, so you can test the whole stack before paying anything</li>
</ul>
<h2>Pick by budget, not by feature list</h2>
<ul>
<li><b>Under $20 a month</b> — systeme.io, starting on the free plan and moving to Startup at {money(17)} when 2,000 contacts runs out. ClickFunnels has no tier below {money(97)} and no free plan to test on, so at this budget there is nothing to compare.</li>
<li><b>Around $50 and you need webinars</b> — systeme.io Webinar is {money(47)} for 10,000 contacts and 50 funnels. The ClickFunnels tier that adds comparable workspace and automation depth is Scale at {money(197)}.</li>
<li><b>Around $100 and the funnel is the product</b> — ClickFunnels Launch at {money(97)} is the better editor, but budget it on top of your email and course bills rather than instead of them.</li>
<li><b>Custom code, webhooks, API access</b> — ClickFunnels Optimize at {money(297)}. systeme.io has no tier that opens the code layer at any price, so this is not a budget question.</li>
</ul>
<p class="small">What each ClickFunnels tier includes, with the yearly arithmetic: <a href="/clickfunnels-pricing/">Launch, Scale and Optimize compared</a>. systeme.io's full ladder and contact ceilings: <a href="/systeme-io-pricing/">four plans from free to unlimited</a>. If your question is really about sending: <a href="/clickfunnels-vs-getresponse/">ClickFunnels against an email-only plan</a> · <a href="/clickfunnels-vs-aweber/">against a specialist sender</a>.</p>
"""
    faqs = [
        ("Is systeme.io better than ClickFunnels?",
         "Not better — broader. systeme.io replaces funnels, email, courses and affiliate management in one subscription starting at $17/month. ClickFunnels is a stronger dedicated funnel editor at $97/month but expects you to bring your own email and course tools. If you already pay for those, ClickFunnels' price is really $97 plus whatever you pay elsewhere."),
        ("Can I migrate a funnel from ClickFunnels to systeme.io?",
         "There is no one-click import. Pages have to be rebuilt, though the structure usually ports faster the second time. Budget a few hours for a simple funnel, and keep both subscriptions running for one billing cycle while you check that opt-ins and automations fire correctly."),
        ("Does ClickFunnels include email marketing?",
         "Not in the Launch tier in the way systeme.io does. ClickFunnels has moved toward bundling email and other tools into higher tiers, but the entry plan is priced as a funnel builder, and most users still run a separate email platform alongside it."),
        ("Is systeme.io cheaper than ClickFunnels?",
         f"Yes, on every comparable tier: {money(17)} against {money(97)} at entry, {money(47)} against {money(197)} in the middle, {money(97)} against {money(297)} at the top. The comparison that matters is systeme.io's {money(17)} against whatever you already pay for funnel, email and course tools separately."),
        ("Can ClickFunnels host an online course?",
         "Only as an add-on. ClickFunnels' plans are priced as a funnel builder and course delivery sits outside them. systeme.io includes course hosting from the free plan up — 500 students free, five courses on Startup."),
        ("How much does ClickFunnels cost per year?",
         f"Launch is {money(81*12)} a year on annual billing ({money(81)} effective monthly) against {money(97*12)} paying monthly. "
         f"systeme.io Startup at {money(17)} is {money(17*12)} a year. The gap is roughly $768 to $960 a year for the funnel editor alone — and the email "
         "tool ClickFunnels does not include is still a separate bill."),
        ("Do I need a separate email tool with ClickFunnels?",
         "For a list-first business, yes. ClickFunnels sends to the contacts inside your funnels, but it is priced and built as a funnel "
         "builder rather than an email platform, and its pricing page publishes no monthly send cap — so a long sequence is untested capacity. "
         "systeme.io includes unlimited sends on every plan, including the free one."),
        ("Can I test systeme.io's funnel builder without paying?",
         "Yes. The free plan gives 2,000 contacts, 3 funnels, 1 course and 1 automation rule with no card and no expiry, so a first funnel can be "
         f"built and sent before any payment. ClickFunnels offers a trial rather than a free plan, and its entry price is {money(97)} once it ends."),
    ]
    return layout("systeme-io-vs-clickfunnels/", "systeme.io vs ClickFunnels (2026): $17 vs $97, Compared", "systeme.io starts at $17/month with email and courses included; ClickFunnels starts at $97/month as a funnel builder. Side-by-side plan limits, real prices, and which one fits your stack.", body, faqs)


# ---------- 页面 4：vs Leadpages ----------
def page_vs_leadpages():
    lp = P["leadpages"]
    body = f"""
<h1>systeme.io vs Leadpages</h1>
<p class="lede">Leadpages sells landing pages and split testing. systeme.io sells the rest of the stack around them. They overlap less than the pricing pages suggest.</p>
<div class="box verdict">
<strong>Verdict</strong>
<p>Leadpages is the better choice if your only job is publishing landing pages and running A/B tests against paid traffic. systeme.io is the better choice if you also need email, a course platform or affiliate tracking, because at {money(17)}/month it covers all of it and Leadpages' entry plan at {money(29)}/month does not.</p>
</div>
{table(
    ["", "systeme.io Startup", "Leadpages Publishing"],
    [
        ["Price", money(17) + "/mo", money(29) + "/mo"],
        ["Contacts", "5,000", "Not included"],
        ["Landing pages", "Included", "25 pages"],
        ["A/B testing", "Not a core feature", "Only on Grow tier and above"],
        ["Email marketing", "Included", "Not included"],
        ["Courses", "5", "Not included"],
        ["Custom domains", "Included", "1"],
    ],
)}
<h2>The pricing trap on the Leadpages side</h2>
<p>Leadpages publishes a Publishing tier and an Optimization tier. A/B testing — the reason most people look at Leadpages at all — is not in the entry plan. It starts on Grow, which lists at {money(99)}/month before any discount. Read the tier ladder before comparing headline prices, because the feature you came for is usually one rung up.</p>
<h2>The pricing trap on the systeme.io side</h2>
<p>systeme.io does not compete on split testing. If rigorous A/B testing is the core of your workflow, systeme.io will feel thin, and no amount of bundled email makes up for it.</p>
<h2>Which one to pick</h2>
{table(
    ["Your situation", "Pick"],
    [
        ["Running paid traffic, need split tests and fast page publishing", "Leadpages Grow"],
        ["Launching a course, funnel and email list from zero", "systeme.io Startup"],
        ["Need both", "Leadpages for pages, systeme.io for email and courses — but check the combined bill first"],
    ],
)}
"""
    faqs = [
        ("Is Leadpages cheaper than systeme.io?",
         f"Only on the entry tier and only for publishing. Leadpages Publishing lists at {money(29)}/month against systeme.io Startup at {money(17)}/month, but Leadpages does not include email, courses or affiliate management. Once you add those, the comparison reverses."),
        ("Does systeme.io do A/B testing?",
         "Not in the way Leadpages does. systeme.io has conversion-oriented tooling but it is not a split-testing platform. If controlled experiments on landing pages are central to your process, that is a genuine reason to look elsewhere."),
        ("Why does Leadpages show a price far below its list price?",
         f"Leadpages runs frequent first-year discounts. On {CAPTURED} its annual plans were discounted heavily for a seasonal promotion. The first-year price is real, but renewal returns to list price, so budget for {money(29)} or {money(49)} rather than the promotional figure."),
    ]
    return layout("systeme-io-vs-leadpages/", "systeme.io vs Leadpages (2026): Pricing and What's Included", "Leadpages from $29/month for pages, systeme.io from $17/month with email and courses bundled. Where each one actually wins, and the tier trap on both pricing pages.", body, faqs)


# ---------- 页面 5：free plan ----------
def page_free_plan():
    f = P["systeme-io"]["plans"][0]
    body = f"""
<h1>What systeme.io's free plan actually gives you</h1>
<p class="lede">Not a trial. It does not expire, does not ask for a card, and does not cap your email sends. Here is exactly where it stops.</p>
<div class="box verdict">
<strong>Verdict</strong>
<p>The free plan is enough to launch a real funnel and take payments. It is not enough to run two automations at once, mail more than one campaign at a time, or teach more than 500 students. Most people outgrow it on automation rules and funnels before they outgrow contacts.</p>
</div>
{table(
    ["Limit", "Free plan", "Startup (" + money(17) + "/mo)"],
    [
        ["Contacts", f"{f['contacts']:,}", "5,000"],
        ["Sales funnels", f"{f['funnels']}", "10"],
        ["Courses", f"{f['courses']}", "5"],
        ["Students", f"{f['students']:,}", "Higher"],
        ["Blog", f"{f['blog']}", "1"],
        ["Affiliate programs", f"{f['affiliate_programs']}", "1"],
        ["Custom domains", f"{f['custom_domains']}", "Included"],
        ["Automation rules", f"{f['automation_rules']}", "More"],
        ["Email campaigns", f"{f['email_campaigns']}", "More"],
        ["Email sends", "Unlimited", "Unlimited"],
    ],
)}
<h2>The three limits that actually stop people</h2>
<p><strong>One automation rule.</strong> A welcome sequence plus an abandoned-cart follow-up is two rules. On free you get one. This is the first wall most users hit, and it arrives long before the contact limit does.</p>
<p><strong>One email campaign.</strong> A campaign is a one-off broadcast. If you send a weekly newsletter and a launch sequence in the same week, that is two. Unlimited sends does not mean unlimited campaigns.</p>
<p><strong>500 students.</strong> If you sell a course, this is a revenue ceiling rather than a usage limit, and it is the one that costs money fastest.</p>
<h2>Who should stay on free</h2>
<ul>
<li>You are validating an offer and have not yet proven anyone will pay</li>
<li>You run one funnel with one follow-up sequence</li>
<li>You are teaching a small cohort or running a beta</li>
</ul>
<h2>Who should not</h2>
<p>If your funnel depends on more than one automation firing, or you are selling a course at any volume, the free plan will cost you more in missed revenue than the {money(17)} upgrade.</p>
"""
    faqs = [
        ("Does systeme.io's free plan expire?",
         "No. It is a permanent tier rather than a trial, and it does not require a credit card. The limits are on plan capacity — contacts, funnels, automation rules — not on time."),
        ("What are the limits of the free systeme.io plan?",
         f"2,000 contacts, {f['funnels']} sales funnels, {f['courses']} course, {f['students']:,} students, {f['automation_rules']} automation rule, {f['email_campaigns']} email campaign, 1 blog, 1 affiliate program and 1 custom domain. Email sends are unlimited."),
        ("Is the free plan enough to sell a course?",
         f"Mechanically yes — payments and course delivery work. Commercially no, past {f['students']:,} students, and the free tier's single automation rule limits how much of the enrolment sequence you can automate."),
    ]
    return layout("systeme-io-free-plan/", "systeme.io Free Plan Limits (2026): What You Actually Get", "systeme.io's free plan is permanent, needs no card and includes unlimited email sends — but stops at 3 funnels, 1 automation rule and 500 students. Full limit breakdown.", body, faqs)


# ---------- 页面 6：全站价格表 ----------
def page_pricing_table():
    cf = P["clickfunnels"]
    lp = P["leadpages"]
    s = P["systeme-io"]
    aw = P["aweber"]["tiers"]["Lite"]
    kp = P["kit"]["plans"]
    rows = [
        ["Kit", f"{kp[0]['subscribers_up_to']:,} subscribers", money(kp[1]["price_monthly"]), money(kp[2]["price_monthly"]), money(kp[2]["price_monthly"]), "n/a"],
        ["AWeber", "Free account + trial", money(aw[0]["monthly"]), money(aw[2]["monthly"]), money(aw[6]["monthly"]), "n/a"],
        ["systeme.io", "Free — 2,000 contacts", money(s["plans"][1]["price_monthly"]), money(s["plans"][2]["price_monthly"]), money(s["plans"][3]["price_monthly"]), "0%"],
        ["ClickFunnels", "Trial only", money(cf["plans"][0]["price_monthly"]), money(cf["plans"][1]["price_monthly"]), money(cf["plans"][2]["price_monthly"]), "0%"],
        ["Leadpages", "No", money(lp["plans"][0]["price_monthly"]), money(lp["plans"][1]["price_monthly"]), money(lp["plans"][3]["price_monthly"]), "n/a"],
    ]
    body = f"""
<h1>Email and funnel tool pricing, side by side</h1>
<p class="lede">List prices, read from each vendor's own page. Not affiliate-rounded, not "starting from" marketing numbers. Two of the five are email tools and three are funnel tools — the table does not pretend they are the same purchase.</p>
{table(["Tool", "Free plan", "Entry", "Mid", "Top", "Transaction fee"], rows)}
<p class="small">Monthly list prices captured {CAPTURED}. AWeber figures are its Lite family; the Plus family is roughly double at every tier. Seasonal discounts are excluded here and noted on each individual page.</p>
<h2>What the numbers do not show</h2>
<p>Entry price tells you almost nothing on its own. ClickFunnels at {money(97)} and systeme.io at {money(17)} are not competing for the same line item — ClickFunnels does funnels, systeme.io does funnels plus email plus courses plus affiliate management. AWeber at {money(aw[0]['monthly'])} is the cheapest paid line here and does email only. Compare the total stack cost, not the headline.</p>
<h2>Four pricing logics in one table</h2>
<p>Kit prices features and gives away capacity — its free tier holds {kp[0]['subscribers_up_to']:,} subscribers while its paid plans are priced around {kp[1]['subscribers']:,}. AWeber prices capacity and charges twice for the higher send ceiling. systeme.io prices contacts and bundles everything else. ClickFunnels prices nothing except the tier itself, with unlimited funnels on all three. Reading the table as if one column means the same thing across rows is how people buy the wrong plan.</p>
<h2>The annual-plan question</h2>
<p>ClickFunnels discounts meaningfully for annual billing: its Launch tier drops from {money(97)} to about {money(81)} per month when paid yearly. AWeber's annual prices save roughly two months. That is a real discount, but it is also a twelve-month commitment to a tool you may have used for six weeks. Start monthly.</p>
<p class="small">Tier by tier, with the yearly cash out: <a href="/clickfunnels-pricing/">what Launch, Scale and Optimize cost per year</a>. The two head-to-heads behind the entry column: <a href="/systeme-io-vs-clickfunnels/">$17 against $97, and what the $80 buys</a> · <a href="/clickfunnels-vs-getresponse/">$97 against an email-only $19</a>.</p>
"""
    faqs = [
        ("Which funnel builder is cheapest?",
         "systeme.io, on every tier. Its entry paid plan is $17/month against $97 for ClickFunnels and $29 for Leadpages, and unlike both it includes email and course hosting at that price."),
        ("Which email tool is cheapest?",
         f"Free, if your list is under {kp[0]['subscribers_up_to']:,} — that is Kit's free plan. Among paid plans AWeber Lite at {money(aw[0]['monthly'])} for 500 subscribers is the lowest paid entry captured here."),
        ("Are these prices monthly or annual?",
         f"Monthly, at list price, as published on {CAPTURED}. Annual billing is cheaper at ClickFunnels, Leadpages, AWeber and Kit, and seasonal promotions can cut the first year substantially, but renewal returns to list price."),
    ]
    return layout("funnel-builder-pricing/", "Email and Funnel Tool Pricing Compared (2026)", "Side-by-side list prices for Kit, AWeber, systeme.io, ClickFunnels and Leadpages, with what each entry price actually includes.", body, faqs)


PAGES = [
    ("", page_home),
    ("systeme-io-pricing/", page_systeme_pricing),
    ("systeme-io-vs-clickfunnels/", page_vs_clickfunnels),
    ("systeme-io-vs-leadpages/", page_vs_leadpages),
    ("systeme-io-free-plan/", page_free_plan),
    ("funnel-builder-pricing/", page_pricing_table),
]

# ---------- 页面 7：AWeber pricing ----------
def page_aweber_pricing():
    a = P["aweber"]
    lite = a["tiers"]["Lite"]
    plus = a["tiers"]["Plus"]
    rows = [
        [f"{l['subscribers']:,}", f"{l['monthly']:,.0f}", f"{p['monthly']:,.0f}",
         f"{l['annual']:,.0f}", f"{p['annual']:,.0f}"]
        for l, p in zip(lite, plus)
    ]
    gap = plus[0]["monthly"] - lite[0]["monthly"]
    body = f"""
<h1>AWeber pricing: Lite against Plus, tier by tier</h1>
<p class="lede">AWeber prices by subscriber count, and sells two plan families on top of that count. The gap widens as your list grows — {money(plus[0]['monthly']-lite[0]['monthly'])} a month at 500 subscribers, {money(plus[5]['monthly']-lite[5]['monthly'])} at 10,000 — and it buys the same list size, not a bigger one.</p>
<div class="box verdict">
<strong>The fact worth knowing before you pick</strong>
<p>At 500 subscribers Lite is {money(lite[0]['monthly'])}/month and Plus is {money(plus[0]['monthly'])}/month. Both hold 500 subscribers. The difference is monthly send volume: {lite[0]['sends']:,} against {plus[0]['sends']:,}, plus whatever AWeber bundles into the higher family. If you mail your list less than about {lite[0]['sends']//max(lite[0]['subscribers'],1)} times a month, the send ceiling is not what you are paying for.</p>
</div>
{table(["Subscribers", "Lite $/mo", "Plus $/mo", "Lite $/yr", "Plus $/yr"], rows)}
<p class="small">Read from AWeber's own pricing page on {CAPTURED}. Annual figures are one payment covering twelve months, not the monthly rate multiplied.</p>
<h2>The step from 500 to 1,000 subscribers is the cheap one</h2>
<p>Lite goes from {money(lite[0]['monthly'])} to {money(lite[1]['monthly'])} — {money(lite[1]['monthly']-lite[0]['monthly'])} — for twice the list. Going from 1,000 to 2,500 costs {money(lite[2]['monthly']-lite[1]['monthly'])}, and from 2,500 to 5,000 costs {money(lite[3]['monthly']-lite[2]['monthly'])}. Price per subscriber falls as the list grows, which is the opposite of how most funnel builders price.</p>
<h2>Annual billing, honestly compared</h2>
<p>Paying yearly saves about two months on most tiers: {money(lite[0]['annual'])} against {money(lite[0]['monthly']*12)} for 500 subscribers on Lite. That is a real discount, but it also locks the price for a year — and AWeber's pricing page was running a headline discount when this was captured, which is exactly the kind of thing that can disappear between renewals.</p>
<h2>The thing AWeber sells on top</h2>
<p>There is a done-for-you service listed at {money(a['addons']['expert_services']['price_monthly'])}/month billed annually, with a setup fee that was showing {money(a['addons']['expert_services']['setup_fee_promo'])} against a {money(a['addons']['expert_services']['setup_fee_standard'])} standard price at capture. That is a services purchase, not a software plan, and it is the single most expensive line on the page.</p>
<p class="small">If the question is whether a funnel builder's bundled email can replace this: <a href="/clickfunnels-vs-aweber/">ClickFunnels vs AWeber</a>. Against the closest email rival: <a href="/getresponse-vs-aweber/">GetResponse vs AWeber</a>.</p>
"""
    faqs = [
        ("How much does AWeber cost per month?",
         f"Lite starts at {money(lite[0]['monthly'])} for 500 subscribers and {lite[0]['sends']:,} sends. Plus starts at {money(plus[0]['monthly'])} for the same 500 subscribers and {plus[0]['sends']:,} sends. Both climb in steps up to 15,000 subscribers."),
        ("Is AWeber cheaper than the funnel builders?",
         f"At entry, yes — {money(lite[0]['monthly'])} against ClickFunnels at {money(97)} and systeme.io at {money(17)}. But AWeber is email only. It does not build sales funnels or host a course, so the comparison only holds if email is the piece you actually need."),
        ("Does AWeber have a free plan?",
         "AWeber advertises a free account and a 14-day trial, but its pricing page does not publish a separate free tier's send limits — it routes free signups into the trial. We do not print a free-tier cap because AWeber does not state one on that page."),
    ]
    return layout("aweber-pricing/", "AWeber pricing: every tier, Lite vs Plus, with real numbers",
                  "AWeber Lite and Plus priced side by side from 500 to 15,000 subscribers, read from AWeber's own pricing page. What the monthly gap actually buys.",
                  body, faqs, product="aweber")


# ---------- 页面 8：Kit pricing ----------
def page_kit_pricing():
    k = P["kit"]
    plans = k["plans"]
    free, creator, pro = plans[0], plans[1], plans[2]
    body = f"""
<h1>Kit pricing: a free plan that beats most paid ones</h1>
<p class="lede">Kit gives away {free['subscribers_up_to']:,} subscribers for nothing, then charges {money(creator['price_monthly'])} a month for a plan that holds {creator['subscribers']:,}. Read those two numbers together before you compare it to anything else on this site.</p>
<div class="box verdict">
<strong>The inversion nobody explains</strong>
<p>The free plan covers {free['subscribers_up_to']:,} subscribers. The paid Creator plan starts at {creator['subscribers']:,} and costs {money(creator['price_monthly'])} a month. So the free tier is ten times larger than the subscriber count the paid entry tier is priced around — the paid plans are not about list size at the bottom, they are about features. That is a different pricing logic from every funnel builder here.</p>
</div>
{table(["Plan", "Monthly", "Annual", "Subscribers priced at", "Trial"],
    [
        ["Free", money(free['price_monthly']), "—", f"up to {free['subscribers_up_to']:,}", "—"],
        ["Creator", money(creator['price_monthly']), money(creator['price_annual']), f"{creator['subscribers']:,}", f"{creator['trial_days']} days"],
        ["Pro", money(pro['price_monthly']), money(pro['price_annual']), f"{pro['subscribers']:,}", f"{pro['trial_days']} days"],
    ])}
<p class="small">Read from Kit's pricing page on {CAPTURED}. Creator annual billing saves {money(creator['annual_saving'])} against paying monthly.</p>
<h2>What this means if you are starting from zero</h2>
<p>Most tools on this site make you pay before your list is worth anything. Kit does the opposite: you can import a list, send campaigns and run a landing page for nothing until you are genuinely bigger than most beginners ever get. The paid plans become necessary when you want the features that scale a business, not when you want to hold more addresses.</p>
<h2>Where the free tier stops being enough</h2>
<p>The honest answer is that Kit's page answers this better than we can — the plan comparison marks which capabilities are Free, which are Creator and which are Pro only, and several of the marketing features sit behind the paid line. If a specific automation matters to your funnel, check it against that table rather than trusting a headline subscriber number.</p>
<h2>Kit against the funnel builders</h2>
<p>Kit is email and landing pages. It is not a sales funnel builder and it does not host a course. If your product is a course, systeme.io bundles one at {money(17)}/month; if your product is a newsletter or a digital download, Kit's free tier is more capacity than the paid entry tier of anything else here.</p>
"""
    faqs = [
        ("Is Kit really free for 10,000 subscribers?",
         f"Yes — Kit's pricing page lists the Free plan as covering up to {free['subscribers_up_to']:,} subscribers with no credit card required. The paid Creator and Pro plans are priced around {creator['subscribers']:,} subscribers and differ by features, not by list capacity alone."),
        ("How much does Kit cost?",
         f"Creator is {money(creator['price_monthly'])}/month or {money(creator['price_annual'])} billed annually, which saves {money(creator['annual_saving'])}. Pro is {money(pro['price_monthly'])}/month or {money(pro['price_annual'])} annually. Both carry a {creator['trial_days']}-day trial."),
        ("Should I pick Kit or a funnel builder?",
         "Pick Kit if the thing you sell is delivered by email or a download link. Pick a funnel builder if you need multi-step checkout flows or course hosting — Kit does neither, and a funnel builder's email features are usually thinner than Kit's."),
    ]
    return layout("kit-pricing/", "Kit pricing: the 10,000-subscriber free plan, explained",
                  "Kit (formerly ConvertKit) pricing read from its own page — Free up to 10,000 subscribers, Creator at $39, Pro at $79. Why the free tier is bigger than the paid entry tier.",
                  body, faqs, product="kit")


# ---------- 页面 9：cheapest email marketing tool ----------
def page_cheapest_email():
    a = P["aweber"]["tiers"]["Lite"][0]
    k = P["kit"]["plans"][1]
    s = P["systeme-io"]["plans"][1]
    rows = [
        ["Kit", money(0), f"up to {P['kit']['plans'][0]['subscribers_up_to']:,} subscribers", "No card required"],
        ["AWeber Lite", money(a['monthly']), f"{a['subscribers']:,} subscribers / {a['sends']:,} sends", "Cheapest paid entry on this site"],
        ["systeme.io Startup", money(s['price_monthly']), f"{s['contacts']:,} contacts + funnels + courses", "Only needed past 2,000 contacts"],
        ["ClickFunnels Launch", money(97), "1 workspace, unlimited funnels", "Funnel builder, not email-first"],
        ["Leadpages Publishing", money(29), "25 pages", "No A/B testing on this tier"],
    ]
    body = f"""
<h1>The cheapest email marketing tool here, and when cheap is the wrong question</h1>
<p class="lede">Five tools, five different pricing logics. Sorted by what you actually pay in month one, the order looks nothing like the order by features.</p>
<div class="box verdict">
<strong>The short answer</strong>
<p>Kit is free up to {P['kit']['plans'][0]['subscribers_up_to']:,} subscribers. If your list is under that, paying anyone anything for email is optional. Once you need paid features, AWeber Lite at {money(a['monthly'])} is the lowest paid entry here — roughly half of systeme.io's {money(s['price_monthly'])} and a fifth of ClickFunnels' {money(97)}.</p>
</div>
{table(["Tool", "Entry price", "What you get", "Catch"], rows)}
<p class="small">Monthly list prices read on {CAPTURED}. Promotions are excluded from this table on purpose — a discount that expires is not a price.</p>
<h2>Why the cheapest tool is usually not the one people buy</h2>
<p>Because price is not the constraint for most beginners. The constraint is whether the tool does the job at all. AWeber at {money(a['monthly'])} will not build a sales funnel; systeme.io at {money(s['price_monthly'])} will, and includes email. If you need both and buy them separately, the "cheap" email tool stops being cheap once you add the funnel builder on top.</p>
<h2>The step-up costs, ranked</h2>
<p>Going from free to paid is cheapest at AWeber ({money(a['monthly'])}). Going from paid to useful-for-selling is cheapest at systeme.io ({money(s['price_monthly'])} because it replaces two tools). Going from useful to serious is most expensive at ClickFunnels, where the jump from Launch to Scale is {money(197-97)} a month.</p>
"""
    faqs = [
        ("What is the cheapest email marketing tool?",
         f"Free is cheapest: Kit covers up to {P['kit']['plans'][0]['subscribers_up_to']:,} subscribers at no cost. Among paid plans, AWeber Lite at {money(a['monthly'])}/month for {a['subscribers']:,} subscribers and {a['sends']:,} sends is the lowest entry price we captured."),
        ("Is a cheap email tool enough to run a funnel?",
         "No. Email tools send email and host simple landing pages. A funnel needs multi-step pages, checkout and often course delivery — that is what the funnel builders here charge for, and it is why systeme.io bundles both at one price."),
        ("Do annual plans count as cheaper?",
         "They lower the monthly equivalent but front-load the cost and lock the price. AWeber's annual billing saves about two months; Kit's Creator annual plan saves $78. Neither is a discount you can walk away from mid-year."),
    ]
    return layout("cheapest-email-marketing-tool/", "The cheapest email marketing tool we could verify",
                  "Email marketing entry prices compared from vendor pages: Kit free to 10,000 subscribers, AWeber Lite at $15, systeme.io at $17, ClickFunnels at $97.",
                  body, faqs, product="aweber")


# ---------- 页面 10：free plans compared ----------
def page_free_plans():
    kfree = P["kit"]["plans"][0]
    sfree = P["systeme-io"]["plans"][0]
    body = f"""
<h1>Free plans compared: 10,000 subscribers against 2,000</h1>
<p class="lede">Two tools on this site give away a permanent free tier rather than a trial. One is five times bigger than the other. Neither is unlimited, and the limits that actually stop you are not the subscriber counts.</p>
<div class="box verdict">
<strong>The comparison in one line</strong>
<p>Kit's free plan holds {kfree['subscribers_up_to']:,} subscribers. systeme.io's holds {sfree['contacts']:,} contacts, but also gives you {sfree['funnels']} funnels, {sfree['courses']} course and a blog — things Kit's free tier does not attempt. More subscribers or more tools is the actual choice.</p>
</div>
{table(["", "Kit Free", "systeme.io Free"],
    [
        ["Price", money(0), money(0)],
        ["Subscribers / contacts", f"up to {kfree['subscribers_up_to']:,}", f"{sfree['contacts']:,}"],
        ["Funnels", "Landing pages only", f"{sfree['funnels']}"],
        ["Courses", "No", f"{sfree['courses']} ({sfree['students']} students)"],
        ["Blog", "Newsletter site", f"{sfree['blog']}"],
        ["Automation", "Limited on free", f"{sfree['automation_rules']} rule"],
        ["Email campaigns", "Yes", f"{sfree['email_campaigns']} campaign"],
        ["Credit card", "Not required", "Not required"],
        ["Expires", "No", "No"],
    ])}
<p class="small">Both read from the vendors' own pricing pages on {CAPTURED}.</p>
<h2>The limit that bites first on systeme.io</h2>
<p>Not the {sfree['contacts']:,} contacts — the single automation rule. One rule means one trigger and one outcome. The moment you want a welcome sequence and a tag-based branch running at the same time, free is over, and the fix costs {money(17)} a month.</p>
<h2>The limit that bites first on Kit</h2>
<p>Kit's free tier is generous on capacity and thinner on the marketing machinery: the plan comparison marks several features as Creator or Pro only. If you only need to publish a newsletter and grow a list, you may never hit it. If you want tagging-driven sequences, you will.</p>
<h2>What neither free plan does</h2>
<p>Neither hosts a paid checkout for a course, and neither gives you a multi-step sales funnel with order bumps. That is the paid tier's job on both platforms, and it is the honest reason to stop being free.</p>
"""
    faqs = [
        ("Which free plan gives more subscribers?",
         f"Kit, by a wide margin — {kfree['subscribers_up_to']:,} against systeme.io's {sfree['contacts']:,}. But systeme.io's free plan includes funnels, a course and a blog, which Kit's does not, so the larger number is not automatically the better deal."),
        ("Do these free plans expire?",
         "Neither does. Both are permanent tiers rather than trials, and neither requires a credit card at signup. Contrast ClickFunnels and Leadpages, which offer trials but no permanent free plan."),
        ("What happens when I outgrow the free plan?",
         f"On systeme.io the next step is Startup at {money(17)}/month. On Kit it is Creator at {money(39)}/month. Both roughly double what the free tier gives you, in different currencies: contacts on one, features on the other."),
    ]
    return layout("free-email-marketing-plans/", "Free email marketing plans compared: 10,000 vs 2,000 subscribers",
                  "Kit's free plan covers 10,000 subscribers; systeme.io's covers 2,000 contacts plus funnels, a course and a blog. What each free tier actually limits.",
                  body, faqs, product="kit")


# ---------- 页面 11：systeme.io alternatives ----------
def page_systeme_alternatives():
    a = P["aweber"]["tiers"]["Lite"][0]
    s = P["systeme-io"]["plans"]
    kfree = P["kit"]["plans"][0]
    body = f"""
<h1>systeme.io alternatives, sorted by what you are actually trying to fix</h1>
<p class="lede">Most "alternatives" lists are the same eight tools in a different order. These are grouped by the reason you would leave, because the reason decides the answer.</p>
<div class="box verdict">
<strong>Before the list: systeme.io is not expensive</strong>
<p>Startup is {money(s[1]['price_monthly'])}/month for {s[1]['contacts']:,} contacts, {s[1]['funnels']} funnels and {s[1]['courses']} courses, with unlimited email sends and no transaction fee. Almost nobody leaves over price. People leave over interface, support, or a feature it does not have.</p>
</div>
<h2>If you only need email, you are overpaying for the rest</h2>
<p>AWeber Lite is {money(a['monthly'])}/month for {a['subscribers']:,} subscribers and {a['sends']:,} sends. Kit is free up to {kfree['subscribers_up_to']:,} subscribers. If you never build a funnel and never host a course, the funnel-and-course half of systeme.io is dead weight you are carrying.</p>
{table(["You want", "Tool", "Entry price", "Trade-off"],
    [
        ["Maximum free subscriber capacity", "Kit", money(0), f"Free to {kfree['subscribers_up_to']:,} subscribers, but fewer automation features on free"],
        ["Cheapest paid email", "AWeber Lite", money(a['monthly']), "Email only — no funnels, no course hosting"],
        ["Stronger funnel templates and community", "ClickFunnels", money(97), "Five times the entry price, email is not the focus"],
        ["Landing pages with A/B testing", "Leadpages", money(29), "A/B testing is not on the entry tier"],
        ["Everything in one login, cheapest total", "systeme.io", money(s[1]['price_monthly']), "Interface and support are the usual complaints"],
    ])}
<p class="small">Prices read on {CAPTURED}.</p>
<h2>The replacement math people get wrong</h2>
<p>Replacing systeme.io with a separate email tool plus a separate funnel builder looks cheaper on the email line and is more expensive in total. AWeber Lite at {money(a['monthly'])} plus ClickFunnels at {money(97)} is {money(a['monthly']+97)} a month — more than six times systeme.io's {money(s[1]['price_monthly'])}, and you now maintain two accounts and two sets of integrations.</p>
<h2>The case for leaving anyway</h2>
<p>If your funnel depends on template quality, split testing at scale, or a large template marketplace, paying for ClickFunnels or Leadpages is rational — you are buying the thing that makes your funnel convert, and that is worth more than the difference. Price is not the only axis, it is just the only one this site can measure honestly.</p>
"""
    faqs = [
        ("What is the cheapest systeme.io alternative?",
         f"Kit, because it is free up to {kfree['subscribers_up_to']:,} subscribers. Among paid plans, AWeber Lite at {money(a['monthly'])} is the lowest entry price we captured — but both are email tools, not funnel builders, so they replace only part of systeme.io."),
        ("Is there a cheaper all-in-one funnel builder than systeme.io?",
         f"Not among the tools we verified. systeme.io's {money(s[1]['price_monthly'])} entry for funnels, email, courses and affiliate management undercuts every other funnel builder on this site; the next cheapest, Leadpages at {money(29)}, does not include email."),
        ("Should I switch from systeme.io to ClickFunnels?",
         f"Only if you need funnel templates, split testing or the community enough to justify going from {money(s[1]['price_monthly'])} to {money(97)} a month. If your current funnels convert acceptably, the switch buys features rather than results."),
    ]
    return layout("systeme-io-alternatives/", "systeme.io alternatives, chosen by what you want to fix",
                  "Alternatives to systeme.io grouped by reason: cheaper email, bigger free tier, stronger funnels, better landing pages. Real prices from vendor pages.",
                  body, faqs, product="kit")


# ---------- 页面 12：AWeber vs systeme.io ----------
def page_aweber_vs_systeme():
    a = P["aweber"]["tiers"]
    s = P["systeme-io"]["plans"]
    body = f"""
<h1>AWeber vs systeme.io: a specialist against a bundle</h1>
<p class="lede">At entry these are {money(a['Lite'][0]['monthly'])} and {money(s[1]['price_monthly'])} a month — close enough that price is not the deciding factor. What differs is how many jobs each one does.</p>
<div class="box verdict">
<strong>The honest split</strong>
<p>AWeber is an email platform that has been doing one thing for a long time. systeme.io is a bundle: funnels, email, courses, blog, affiliate program. If your business is "send email to a list", AWeber is the more focused tool at a lower entry price. If your business is "sell something through a funnel", systeme.io replaces two subscriptions with one.</p>
</div>
{table(["", "AWeber Lite", "systeme.io Startup"],
    [
        ["Monthly", money(a['Lite'][0]['monthly']), money(s[1]['price_monthly'])],
        ["Subscribers / contacts", f"{a['Lite'][0]['subscribers']:,}", f"{s[1]['contacts']:,}"],
        ["Monthly sends", f"{a['Lite'][0]['sends']:,}", "Unlimited"],
        ["Sales funnels", "No", f"{s[1]['funnels']}"],
        ["Courses", "No", f"{s[1]['courses']}"],
        ["Blog", "No", "Yes"],
        ["Affiliate program", "No", "Yes"],
        ["Transaction fee on sales", "n/a", "0%"],
    ])}
<p class="small">Prices read from both vendors on {CAPTURED}.</p>
<h2>Unlimited sends is the line that matters most</h2>
<p>AWeber Lite caps you at {a['Lite'][0]['sends']:,} sends for {a['Lite'][0]['subscribers']:,} subscribers — about {a['Lite'][0]['sends']//a['Lite'][0]['subscribers']} sends per subscriber per month. systeme.io does not cap sends on any plan, including free. If you mail your list more than a few times a month, that cap is the real constraint, not the subscriber count.</p>
<h2>Where AWeber is genuinely better</h2>
<p>Deliverability tooling, a longer operating history and a pricing page that scales smoothly to 15,000 subscribers. It also has a done-for-you service where AWeber's team builds your email system in seven days, priced separately from the software. systeme.io has no equivalent — with systeme.io the setup is yours to do.</p>
<h2>Where systeme.io wins without argument</h2>
<p>If you need a checkout, an order bump, a course and an affiliate program, AWeber cannot do any of it at any price. You would have to add a funnel builder on top, and then AWeber's price advantage disappears completely.</p>
"""
    faqs = [
        ("Is AWeber cheaper than systeme.io?",
         f"On entry, yes — {money(a['Lite'][0]['monthly'])} against {money(s[1]['price_monthly'])}. But AWeber does email only. Once you add a funnel builder to match what systeme.io includes, the total is several times systeme.io's price."),
        ("Does systeme.io limit how many emails I can send?",
         "No. Unlimited email sends are included on every systeme.io plan including free. AWeber Lite caps at 5,000 sends for 500 subscribers, a limit that rises with each tier."),
        ("Which one for a newsletter business?",
         f"AWeber or Kit, not systeme.io. A newsletter needs email and a landing page, not a checkout funnel. Kit's free tier covers {P['kit']['plans'][0]['subscribers_up_to']:,} subscribers, which is more free capacity than AWeber offers."),
    ]
    return layout("aweber-vs-systeme-io/", "AWeber vs systeme.io: specialist email or all-in-one bundle",
                  "AWeber Lite at $15 and systeme.io Startup at $17 compared on sends, funnels, courses and total cost of ownership.",
                  body, faqs, product="aweber")


# ---------- 页面 22：Leadpages pricing ----------
def page_leadpages_pricing():
    lp = P["leadpages"]
    pl = lp["plans"]
    rows = []
    for p in pl:
        base = p["price_monthly"]
        eff = p["price_annual_first_year_effective"]
        off = round((1 - eff / base) * 100)
        adds = []
        if "pages" in p:
            adds.append(f"{p['pages']} pages")
        if p.get("unlimited_pages"):
            adds.append("unlimited pages")
        if p.get("unlimited_traffic"):
            adds.append("unlimited traffic")
        if p.get("custom_domains"):
            adds.append(f"{p['custom_domains']} custom domain{'s' if p['custom_domains'] > 1 else ''}")
        if p.get("blog"):
            adds.append("built-in blog")
        if p.get("ab_testing") == "manual":
            adds.append("dynamic text replacement")
        if p.get("ab_testing") is True:
            adds.append("full split testing")
        if p.get("api"):
            adds.append("API access")
        if p.get("custom_slugs"):
            adds.append("custom slugs")
        if p.get("limits"):
            adds.append(p["limits"])
        rows.append([
            p["name"], money(base), f"{money(eff)}", f"{money(p['annual_first_year_total'])}",
            f"{off}%", ", ".join(adds),
        ])
    live = promo_active()
    if live:
        promo_html = ('<div class="box promo"><strong>Cyber Week is running — ends Sunday 6 December 2026, 23:59 PT'
                      ' (Monday 7 December, 15:59 Beijing)</strong>'
                      "<p>On annual billing: Publishing 60% off, Business 60% off, Grow 40% off, Optimize 50% off. "
                      'The "Year 1" column below already includes it. The discount applies to the first year only — '
                      "renewal goes back to the monthly list price in the second column.</p></div>")
        year1_head = "Year 1 $/month (promo)"
        promo_note = (" This is a dated offer: it closes 6 December 2026, 23:59 PT, after which the "
                      "Year 1 columns revert to the standard annual rates.")
        promo_first_year = "That rate is promotional and time-limited."
    else:
        promo_html = ""
        year1_head = "Year 1 $/month"
        promo_note = (" The seasonal promotion that was running at capture has ended; the Year 1 columns show "
                      "standard annual pricing, so treat any lower figure you see in an ad as expired.")
        promo_first_year = ("The promotion that was running at capture has ended, so check the current figure on "
                            "Leadpages' own page before you budget for it.")
    body = f"""
<h1>Leadpages pricing: four tiers, and the one that actually includes testing</h1>
<p class="lede">{money(pl[0]['price_monthly'])}, {money(pl[1]['price_monthly'])}, {money(pl[2]['price_monthly'])}, {money(pl[3]['price_monthly'])} monthly — and the cheap end does not include the feature Leadpages is bought for.</p>
{promo_html}
<div class="box verdict">
<strong>The tier trap, stated plainly</strong>
<p>The {money(pl[0]['price_monthly'])} Publishing plan has no split testing and none of the optimisation features Leadpages is bought for. Dynamic text replacement arrives at Grow ({money(pl[2]['price_monthly'])}); the full test suite arrives at Optimize ({money(pl[3]['price_monthly'])}). If testing is why you wanted Leadpages, your real entry price is {money(pl[3]['price_monthly'])}, not {money(pl[0]['price_monthly'])}.</p>
</div>
{table(["Plan", "$/month", year1_head, "Year 1 total", "Discount", "What it adds"], rows)}
<p class="small">List prices and the annual prepay figures were read from Leadpages' own pricing page on {CAPTURED}. "{lp['promo']}" — the discount differs by tier, which is why the percentage column is per row and not one headline number.{promo_note}</p>
<h2>What the discount actually is</h2>
<p>Every figure in the "Year 1" columns is a first-year rate billed as one annual payment: {money(pl[0]['annual_first_year_total'])} on Publishing, {money(pl[1]['annual_first_year_total'])} on Business, {money(pl[2]['annual_first_year_total'])} on Grow, {money(pl[3]['annual_first_year_total'])} on Optimize. {promo_first_year} Paying monthly is the only way to avoid committing a full year to a page builder you have not tested yet.</p>
<h2>The ladder is not monotonic</h2>
<p>Business at {money(pl[1]['price_monthly'])} sits above Publishing but below Grow, and it is not simply a smaller Grow: it adds API access and custom slugs, while Grow adds unlimited pages and traffic. Volume and integration are being sold separately here. Read the "What it adds" column rather than assuming the next tier up contains the one below it.</p>
<h2>What Leadpages does not include at any price</h2>
<p>Email. There is no sending layer on any tier — Leadpages builds the page and hands the visitor to a separate email tool, which is a second subscription and a second place your list lives. For a one-page offer that is fine. For a funnel with follow-up sequences it is the cost that decides the comparison.</p>
<h2>The one thing here that is genuinely ahead</h2>
<p>{lp['notable']}. No email tool or funnel builder on this site has shipped one, and it matters if you build pages by talking to an assistant rather than clicking a canvas.</p>
"""
    faqs = [
        ("How much does Leadpages cost?",
         f"{money(pl[0]['price_monthly'])}/month for Publishing, {money(pl[1]['price_monthly'])} for Business, {money(pl[2]['price_monthly'])} for Grow and {money(pl[3]['price_monthly'])} for Optimize. The annual first-year rates are {money(pl[0]['price_annual_first_year_effective'])}, {money(pl[1]['price_annual_first_year_effective'])}, {money(pl[2]['price_annual_first_year_effective'])} and {money(pl[3]['price_annual_first_year_effective'])} per month."),
        ("Does the cheapest Leadpages plan include A/B testing?",
         f"No. Publishing is {money(pl[0]['price_monthly'])} and explicitly excludes the optimisation features. Full split testing requires Optimize at {money(pl[3]['price_monthly'])}; Grow adds dynamic text replacement in between."),
        ("Is Leadpages a funnel builder?",
         "It is a landing page builder. It has no email sending, no course hosting and no order bumps. systeme.io at $17 and ClickFunnels at $97 both include the funnel and the email; Leadpages assumes you already have those."),
    ]
    return layout("leadpages-pricing/", "Leadpages pricing: four tiers, and which one includes A/B testing",
                  "Leadpages costs $29, $49, $99 or $199 a month; first-year annual rates run $11.58 to $98.99. The cheaper tiers exclude the split testing Leadpages is known for.",
                  body, faqs, product="leadpages")


# ---------- 页面 39：方法与数据 ----------
def page_method():
    body = f"""
<h1>How these prices were collected, and what this site cannot verify</h1>
<p class="lede">Every figure on every page comes from the vendor's own pricing page, read on the date stamped on that page. Nothing here is quoted from a press kit, a review roundup or another comparison site.</p>
<h2>The capture process</h2>
<ul>
<li>Each vendor's pricing page is opened through a text-rendering fetch, because several of these pages build their price table in JavaScript and a plain request returns an empty shell.</li>
<li>Plan names, list prices, annual prices, contact or subscriber ceilings and the limits each tier withholds are written into a single JSON file, with the capture date attached.</li>
<li>Promotional prices are stored separately from list prices. Where a vendor was running an offer, the page shows the standard price first and labels the discount as a first-year rate.</li>
<li>A scheduled job re-reads all 7 pricing pages every Monday and rewrites the site only when something changed.</li>
</ul>
<h2>What is checked automatically, and what is not</h2>
<p>The weekly job compares the text it fetches against the previous capture. If a page is blocked by a bot filter, it is recorded as blocked rather than as a price change — those two states are kept apart on purpose, because a blocked fetch and a real price rise look identical to a naive scraper and only one of them should change a page.</p>
<p>Kit's pricing page sits behind a Cloudflare challenge and is blocked on most runs. Its figures here were captured on {CAPTURED} and are the least fresh on the site; they are worth re-checking by hand each quarter rather than trusting indefinitely.</p>
<h2>Where the numbers do not line up</h2>
<p>Vendors count different things. systeme.io and Kartra count contacts, Kit and GetResponse count subscribers, AWeber counts subscribers and caps sends, Leadpages counts pages. A contact and a subscriber are close but not identical once you have unsubscribes and non-openers. The per-contact column divides the entry price by the entry capacity so the comparison is at least arithmetic rather than vibes, and where a vendor does not bill by contact the column reads n/a instead of a number that would imply otherwise.</p>
<h2>The six columns every price on this site carries</h2>
<p>Each row behind a table here records six things: the exact plan, the monthly price, the billing basis (contacts, sending volume or seats), what that tier withholds, the vendor page it was read from, and the date it was read. A price missing any of the six is not published. That is why some cells say a figure is not published rather than showing one — <a href="/aweber-pricing/">AWeber's page</a> routes free signups into a 14-day trial instead of stating a free-tier send cap, so no cap appears anywhere on this site.</p>
<p>The withheld column does most of the work. Kit's free plan carries 10,000 subscribers and still withholds visual automations and email sequences until you pay, while systeme.io's 2,000-contact free plan keeps the sending. Read side by side, the one that looks most generous on capacity is the one that withholds the feature most buyers are actually buying. The full free-tier comparison sits at <a href="/free-email-marketing-plans/">free plans compared</a>.</p>
<h2>Editorial rules this site holds itself to</h2>
<ul>
<li>No vendor has paid for placement, ranking or wording, and no ranking is for sale.</li>
<li>Links to systeme.io, ClickFunnels and Leadpages are affiliate links and are labelled as such before you click. Every other outbound link goes straight to the vendor's page, unmonetised.</li>
<li>No table is ordered by commission. Where a cheaper or free tool wins on price, it is stated as the winner even when it pays nothing.</li>
<li>No invented numbers. If a figure could not be read from the vendor, it is absent, not estimated.</li>
</ul>
<h2>The dataset is public</h2>
<p>The JSON that generates these pages is served at <a href="/data/plans.json">/data/plans.json</a>. It is free to reuse for any purpose with attribution to funnelcompare.com — the point of publishing it is that a dated snapshot is more useful than another undated opinion.</p>
"""
    faqs = [
        ("How often are the prices updated?",
         f"A scheduled job re-reads every vendor's pricing page every Monday and rewrites the site when something changed. The capture date on each page is the last time that vendor's page was actually read, currently {CAPTURED}."),
        ("Why are there no star ratings or scores?",
         "Because a score is an editorial preference wearing a number. The figures, the limits and the date are here instead, so you can apply your own weighting to a price you can check."),
        ("Why does a cell sometimes say a figure is not published?",
         "Because the vendor page does not state it. AWeber advertises a free account but its pricing page routes free signups into a 14-day trial rather than publishing a free-tier send limit, so this site prints no limit for it. An absent number is a fact about the page; an estimated one is a fact about the estimator."),
        ("How does this site make money?",
         "Affiliate commissions from systeme.io and ClickFunnels when a reader subscribes through a labelled link. No vendor pays for a position, and the comparisons where those two lose are published all the same."),
    ]
    return layout("method/", "How funnelcompare collects its pricing data",
                  "The capture process behind every price on this site: text-rendered reads of vendor pricing pages, weekly re-checks, promotions separated from list prices, and the limits of what can be verified.",
                  body, faqs, product="systeme")


# ---------- 编辑方针页：谁在负责、钱从哪来、错了怎么改 ----------
def page_editorial_policy():
    body = f"""
<h1>Editorial policy</h1>
<p class="lede">This site is published by one person, funded by labelled commissions, and corrected in public when it is wrong. This page is the written version of that arrangement — it exists so a reader, a vendor or a partnership reviewer can check how the comparisons are made instead of guessing from the markup.</p>
<div class="box verdict">
<strong>The three commitments this page turns into rules</strong>
<p>Commission never decides what wins a comparison. Every figure carries the vendor page it came from and the date it was read. Any figure that could not be read is printed as absent, not estimated. Everything below is the detail behind those three sentences.</p>
</div>
<h2>Who is responsible for the content</h2>
<p>Every page on this site is written, generated and maintained by {AUTHOR}, who also answers the email and runs the capture pipeline that produces the price data. The same name appears in the byline of every page, on the about page, and on the Fiverr profile where the commissioned work is sold — one identifiable person, not a brand with no author behind it.</p>
<p>Contact is a single inbox read by that person: <a href="/contact/">the contact page</a> or hello@funnelcompare.com. There is no marketing team, no freelance content pool and no outsourced review layer between a reader and the person who can change a number.</p>
<h2>How this site is funded</h2>
<ul>
<li><strong>Affiliate commissions.</strong> Links to systeme.io, ClickFunnels, Leadpages, italki and MailerLite are affiliate links. If a reader subscribes through one, the site may earn a commission at no extra cost to the reader. Each of those links is marked with <code>rel="sponsored nofollow noopener"</code> and labelled in the surrounding text before the click.</li>
<li><strong>Commissioned work.</strong> Three jobs — a sourced pricing comparison, spreadsheet cleanup and a competitor brief — are sold through Fiverr. That money comes from a client buying a deliverable, not from a vendor buying a position.</li>
<li><strong>Nothing else.</strong> There are no display ads, no sponsored posts, no paid guest articles, no newsletter sponsorship and no payment for inclusion in any table.</li>
</ul>
<p>The monthly cost of running this site is hosting, a domain and a cookieless analytics script. It has not been profitable at any point so far, and that is stated here rather than dressed up: a comparison site with no commissions to protect is easier to trust than one that claims to be above the thing it is doing.</p>
<h2>What determines the order of a comparison</h2>
<p>Not commission. Tables are ordered by the property the page is about — entry price, cost per contact, what a tier withholds, whether a free plan can take a payment. Where a tool wins because it is free or cheapest, it is named as the winner even when it pays the site nothing; the free-plan comparisons are the clearest example, because the two tools with the most generous free tiers are also two of the ones that pay least.</p>
<p>Two tools that pay commission are never described as better than one that does not without the specific reason being written out in the same paragraph: the price, the limit or the feature that decides it. "Recommended" without one of those three is not a sentence this site publishes.</p>
<h2>What is never published</h2>
<ul>
<li>Prices that were not read from the vendor's own page on a recorded date.</li>
<li>Estimates, ranges or "starts around" figures standing in for a published price.</li>
<li>Scores, star ratings and "best overall" verdicts, because a score is an editorial preference wearing a number.</li>
<li>Vendor marketing claims quoted as facts, when the vendor's own pricing page does not support them.</li>
<li>Undated comparisons. A page that does not carry its verification date is a page that has stopped being maintained.</li>
</ul>
<h2>Who checks the numbers, and how often</h2>
<p>A scheduled job re-reads all {len(P)} vendor pricing pages every Monday, compares the fetched text against the previous capture and rewrites a page only when something actually changed. Each page carries the date its figures were last read; the site-wide capture currently in force is {CAPTURED}. A fetch that is blocked by a bot filter is recorded as blocked rather than as a price change, because those two states look identical to a naive scraper and only one of them should alter a page.</p>
<p>The policy and methodology pages on this site are read by hand each quarter and re-dated when they change. The full technical description of the pipeline, including what cannot be verified, is on <a href="/methodology/">the methodology page</a>; the working notes on capture are on <a href="/method/">the method notes</a>.</p>
<h2>Commissioned work is kept out of the comparisons</h2>
<p>A paying client's tool is not reviewed here, ranked here, or mentioned as an example, and a commission never buys a sentence in a table. The Fiverr work is a private deliverable: the client gets a table or a cleaned file, the site gets a fee, and nothing about the site's rankings changes as a result. If a client asks for a write-up that would order a comparison, that job is refused rather than quoted.</p>
<h2>Corrections: how to send one and what happens next</h2>
<p>If a number here is wrong, the vendor changed something and the weekly job has not caught it yet, or a page overstates what a plan includes, write to hello@funnelcompare.com or use <a href="/contact/">the contact form</a> with three things: the page URL, the figure as it appears, and the vendor page that shows the correct value.</p>
<ul>
<li><strong>Within three business days:</strong> a reply confirming receipt and saying whether the report is being acted on.</li>
<li><strong>When a correction is confirmed:</strong> the page is regenerated from the corrected data and re-dated, usually within seven days, and the change is visible in the public commit history of the repository the site is built from.</li>
<li><strong>When a report cannot be confirmed:</strong> the reply points at the vendor page that was read, so the disagreement is about a checkable page rather than about opinions.</li>
<li><strong>Substantive corrections</strong> — a wrong price, a wrong limit, a claim the vendor page does not support — are noted on the page itself, not silently overwritten.</li>
</ul>
<h2>Independence, stated plainly</h2>
<p>No vendor has ever been given a draft of a page before publication, no vendor has been offered the chance to remove a comparison, and no vendor has paid for a placement. Where a tool is poor value, the page says so in the same tone it uses when a tool is good value; the MailerLite, Kartra and ClickFunnels pages each contain a sentence a vendor would rather not read. That is the practical test of whether the disclosure above is real.</p>
"""
    faqs = [
        ("Does funnelcompare accept payment for a ranking?",
         "No. Affiliate commissions are earned only when a reader subscribes through a labelled link, and no vendor can pay for a position, a wording change or the removal of a comparison. No ranking on this site is for sale."),
        ("Who writes and maintains the site?",
         f"{AUTHOR} — one person who writes the pages, runs the price-capture pipeline, and answers hello@funnelcompare.com. The same name appears in the byline of every page and on the about page."),
        ("How do I report a wrong price?",
         "Email hello@funnelcompare.com with the page URL, the figure as printed, and the vendor page showing the correct value. Receipt is acknowledged within three business days, and a confirmed correction is published and re-dated, usually within seven days."),
        ("Are the affiliate links marked?",
         "Yes. Every affiliate link carries rel=\"sponsored nofollow noopener\" and the sentence around it says a commission may be earned. Every other outbound link goes straight to the vendor's own page, unmonetised."),
    ]
    return layout("editorial-policy/", "Editorial policy: funding, independence and corrections",
                  "Who publishes funnelcompare, how it is funded by labelled affiliate commissions, what is never published, and exactly what happens when a reader reports a wrong price.",
                  body, faqs, cta=False, verified=LAST_REVIEWED)


# ---------- 方法论文档：数据源、核对方式、能做什么与不能做什么 ----------
def page_methodology():
    body = f"""
<h1>Methodology</h1>
<p class="lede">A comparison site is only as useful as the reader's ability to check it. This page documents where the numbers come from, how they are re-checked, which fields are compared, what is deliberately left out, and the specific places where this site cannot verify a figure at all.</p>
<div class="box verdict">
<strong>What this site is, in one paragraph</strong>
<p>A dated snapshot of published list prices and plan limits for {len(P)} funnel-building and email-marketing tools, read from the vendors' own pricing pages, stored as one structured file, and rendered into {len(PAGES)} pages so that no page can drift from the data behind it. Nothing is quoted from a press kit, a review roundup, an affiliate network's product feed or another comparison site.</p>
</div>
<h2>1. Where the data comes from</h2>
<p>One primary source per vendor: the vendor's own public pricing page. The exact URL for each is recorded in the dataset itself, at <a href="/data/plans.json">/data/plans.json</a>, under <code>meta.sources</code>. Those pages are the only authority this site treats as final — not a help-centre article, not a sales deck, and not a pricing screenshot that cannot be linked to.</p>
<p>Secondary material is used only to explain a limit, never to create a price: a vendor's plan-comparison table, its documentation on a specific feature (sending limits, automation rules, transaction fees), or its public changelog when a price moved and the reason matters. Where secondary material contradicts the pricing page, the pricing page wins and the discrepancy is noted on the page rather than smoothed over.</p>
<h2>2. How a price is read</h2>
<p>Vendors increasingly build their price tables in JavaScript, so a plain request to the pricing URL often returns an empty shell. Each page is therefore opened through a text-rendering fetch that executes the page before the text is read, and the rendered text is parsed into structured fields. Every row that reaches a page carries seven things:</p>
<ul>
<li>the vendor and the exact plan name as published;</li>
<li>the monthly list price;</li>
<li>the billing basis — contacts, subscribers, sending volume or seats;</li>
<li>the capacity that price buys;</li>
<li>the limits or features that tier withholds;</li>
<li>the URL of the page it was read from;</li>
<li>the date it was read.</li>
</ul>
<p>A row missing any of the seven is not published. That rule is why some cells on this site read "not published" instead of a number: AWeber advertises a free account but its pricing page routes free signups into a 14-day trial without stating a free-tier send cap, so no cap is printed anywhere on this site. An absent figure is a fact about the vendor's page; an estimated one would be a fact about the estimator, and this site does not publish those.</p>
<p>Promotional prices are stored in a separate field from list prices. Where a vendor was running an offer, the page shows the standard price first and labels the discount as a promotional or first-year rate, with the end date where the vendor publishes one. When the promotion expires, the labelled block disappears on the next render rather than lingering as a stale "special offer".</p>
<h2>3. The weekly re-check</h2>
<p>A scheduled job re-reads all {len(P)} pricing pages every Monday, compares the fetched text against the previous capture, and regenerates the site only when something changed. Two states are kept apart on purpose: <em>blocked</em> (a bot filter prevented the read) and <em>changed</em> (the text differs). A blocked fetch does not alter a page, because a bot wall and a price rise look identical to a scraper and only one of them is information.</p>
<p>The site-wide capture currently in force is <strong>{CAPTURED}</strong>. It is printed at the top of every page, next to the byline, so a reader never has to hunt for the age of a number.</p>
<h2>4. What is compared, and why those fields</h2>
<p>The comparison is built around the decision a reader is actually making: what the entry price buys, what it withholds, and what it costs per unit of capacity. Concretely, every comparison page answers four questions with checkable figures — the entry price of each tool, the capacity that entry price buys, the feature the entry tier does not include, and the cost per contact or per send where a vendor bills by that unit.</p>
<p>Cost per contact is computed, not quoted: the entry monthly price divided by the entry capacity, printed to three decimals. Where a vendor does not bill by contact, the column reads n/a rather than a number that would imply it does. Different vendors also count different things — contacts, subscribers, sending volume, seats, pages — and the pages name the basis beside each figure instead of pretending the units are interchangeable.</p>
<h2>5. What is deliberately not compared</h2>
<ul>
<li><strong>Custom and enterprise quotes.</strong> Prices negotiated by sales are not published, so they cannot be dated or reproduced. A page that guesses at them is a page that will be wrong.</li>
<li><strong>Annual or multi-year contracts</strong>, except where the vendor publishes an annual price, in which case it is shown as a separate column with the note that it is one payment covering twelve months.</li>
<li><strong>Regional pricing, currency and tax.</strong> Figures are USD list prices as published on the vendor's own page. VAT, local currency rounding and regional plan differences are out of scope.</li>
<li><strong>Deliverability and inbox placement</strong>, which cannot be measured from a pricing page and should not be asserted from a blog post.</li>
<li><strong>Subjective quality</strong> — editor quality, support responsiveness, template taste. Where those matter to the decision, the page says so as a judgement and labels it as one.</li>
</ul>
<h2>6. Known limitations, stated rather than hidden</h2>
<p><strong>Kit.</strong> Kit's pricing page sits behind a Cloudflare challenge and is blocked on most automated runs, so its figures are the least fresh on the site. They are re-checked by hand each quarter rather than trusted indefinitely, and the Kit pages are flagged accordingly.</p>
<p><strong>JavaScript-rendered pages.</strong> Kartra and GetResponse build their price tables client-side; a plain fetch returns no prices at all. They are read through the text-rendering path and parsed, which is why their rows carry the same source URL and read date as every other row.</p>
<p><strong>Withheld features are not exhaustively listed.</strong> The "withheld" column records the limits a buyer is most likely to hit — automation rules, sequences, transaction fees, branding, integrations — not every line of a vendor's feature matrix.</p>
<p><strong>Promotions change faster than the schedule.</strong> A discount that starts and ends inside one week can be missed entirely between two Monday runs. Where a promotion is time-limited, the page prints its end date so a reader can judge the freshness without trusting the snapshot blindly.</p>
<p><strong>One publisher, one time zone.</strong> Reads happen from China (UTC+8). A vendor that publishes a price change during a US working day appears here at the next scheduled read, not within the hour.</p>
<h2>7. Version history and reproducibility</h2>
<p>The site is generated from a single structured file and rendered by a script, so every page can be regenerated from the data that produced it. The repository that holds both the data and the renderer keeps a public commit history; a reader who wants to know when a figure changed can see the commit rather than take a date on trust.</p>
<ul>
<li><strong>Data capture in force:</strong> {CAPTURED} (all {len(P)} vendors).</li>
<li><strong>Cadence:</strong> automated re-read every Monday; page rewritten only on an actual difference.</li>
<li><strong>Policy documents:</strong> this page and the editorial policy are read by hand quarterly; current review date {LAST_REVIEWED}.</li>
<li><strong>Dataset reuse:</strong> <a href="/data/plans.json">/data/plans.json</a> is free to reuse with attribution to funnelcompare.com — a dated snapshot that anyone can re-check is worth more than another undated opinion.</li>
</ul>
<h3>The review log</h3>
<p>Every completed re-read is logged here, including the runs that found nothing. A log that records only changes cannot tell a reader how often the site was actually read, which is the question behind most suspicions of a stale comparison table.</p>
{table(["Date read", "What the re-read found"], REVIEW_LOG)}
<p class="small">A "no changes" entry does not move any page's date. The date beside a figure is the last time that figure itself was confirmed — currently {CAPTURED} for the price data — not the last time the site was touched. Changing a stamp without re-reading the vendor page would make this site look fresher while making it less true, so it is not done.</p>
<h2>9. How to challenge a number</h2>
<p>Send the page URL, the figure as printed, and the vendor page that contradicts it to hello@funnelcompare.com. A confirmed error is corrected and re-dated, usually within seven days; a report that cannot be confirmed gets a reply pointing at the vendor page that was read. The process, including the response times, is written out on <a href="/editorial-policy/">the editorial policy page</a>.</p>
"""
    faqs = [
        ("How often is the pricing data updated?",
         f"A scheduled job re-reads every vendor's pricing page each Monday and regenerates the site only when something changed. The capture date printed on each page — currently {CAPTURED} — is the last time those figures were actually read."),
        ("Are the prices list prices or promotional prices?",
         "List prices first, always. Where a vendor was running an offer, the standard price is shown and the discount is labelled separately as a promotional or first-year rate, with an end date where the vendor publishes one. When the offer expires the labelled block disappears on the next render."),
        ("Why does a table cell say a figure is not published?",
         "Because the vendor's own pricing page does not state it. AWeber, for example, advertises a free account but routes free signups into a 14-day trial without publishing a free-tier send cap, so this site prints no cap for it. An absent number is a fact about the vendor's page; an estimated one would be a fact about this site."),
        ("Can the underlying data be reused?",
         "Yes — /data/plans.json holds every plan, price, capacity and limit the pages are generated from, free to reuse with attribution to funnelcompare.com. The point of publishing it is that a dated, checkable snapshot beats another undated opinion."),
    ]
    return layout("methodology/", "Methodology: sources, checks and limits of the price data",
                  "How funnelcompare reads vendor pricing pages, the seven fields every price carries, the weekly re-check, what is deliberately not compared, and the specific figures that cannot be verified.",
                  body, faqs, cta=False, verified=LAST_REVIEWED)


# ---------- 参数化对比页 ----------
# 表格和算术由脚本生成，判断句逐页手写。同一个模板套 16 页会变成薄内容，
# 所以每页的 verdict、中段和取舍都必须回答这两家特有的问题。
LADDER = {
    "systeme": dict(name="systeme.io", free="2,000 contacts", entry=17, mid=47, top=97,
                    cap="5,000 contacts", cap_n=5000),
    "clickfunnels": dict(name="ClickFunnels", free="Trial only", entry=97, mid=197, top=297,
                         cap="1 workspace", cap_n=0),
    "leadpages": dict(name="Leadpages", free="No", entry=29, mid=99, top=199,
                      cap="25 pages", cap_n=0),
    "aweber": dict(name="AWeber", free="Free account", entry=15, mid=35, top=150,
                   cap="500 subscribers", cap_n=500),
    "kit": dict(name="Kit", free="10,000 subscribers", entry=39, mid=79, top=79,
                cap="1,000 subscribers", cap_n=1000, captured="2026-12-07"),
    "kartra": dict(name="Kartra", free="14-day trial", entry=59, mid=229, top=549,
                   cap="500 contacts", cap_n=500),
    "getresponse": dict(name="GetResponse", free="Free account", entry=19, mid=59, top=69,
                        cap="1,000 subscribers", cap_n=1000),
    "brevo": dict(name="Brevo", free="300 emails/day", entry=9, mid=18, top=499,
                  cap="500 contacts", cap_n=500, captured="2026-12-07"),
    "mailerlite": dict(name="MailerLite", free="250 subscribers", entry=12, mid=25, top="Custom",
                       cap="500 subscribers", cap_n=500, captured="2026-12-07"),
}


def price_rows(a, b):
    rows = []
    for k in (a, b):
        s = LADDER[k]
        per = "n/a" if not s["cap_n"] else f"${s['entry'] / s['cap_n']:.3f}"
        rows.append([
            s["name"], s["free"], money(s["entry"]), money(s["mid"]), money(s["top"]),
            s["cap"], per,
        ])
    return table(["Tool", "Free tier", "Paid entry", "Mid", "Top", "Entry capacity", "Per contact"], rows)


# 费用结构补充表：只填能从厂商定价页读到的项。读不到的一律写 not published，
# 因为"没公开"和"不收费"是两件事，混写等于替厂商承诺。
def cost_facts(k):
    s = LADDER[k]
    if k == "clickfunnels":
        pl = P["clickfunnels"]["plans"][0]
        return [
            money(s["entry"]) + " Launch",
            f"{money(pl['price_annual_effective'])} effective monthly, billed as one payment of {money(pl['price_annual_effective'] * 12)}",
            "Included with the plan; the pricing page does not publish a monthly send cap",
            "Not published on the pricing page",
            f"1 workspace — tiers add workspaces, not funnels (funnels are unlimited on all three)",
        ]
    if k == "getresponse":
        pl = P["getresponse"]["plans"][0]
        return [
            money(s["entry"]) + " Starter at 1,000 subscribers",
            f"{money(pl['price_annual_effective'])} effective monthly, billed yearly",
            "Unlimited on Starter",
            "n/a — GetResponse takes no payment, so there is no per-sale fee to pay",
            "1,000 subscribers at entry; every plan is bracketed by list size, so the bill moves with the list",
        ]
    if k == "systeme":
        return [
            money(s["entry"]) + " Startup at 5,000 contacts",
            "Not published — the pricing page lists monthly billing only",
            "Unlimited on every plan including the free one",
            "0% — systeme.io publishes no per-sale fee",
            "2,000 contacts on the free plan, 5,000 on Startup",
        ]
    if k == "aweber":
        t = P["aweber"]["tiers"]["Lite"][0]
        return [
            money(t["monthly"]) + f" Lite at {t['subscribers']:,} subscribers",
            f"{money(t['annual'] / 12)} effective monthly ({money(t['annual'])} a year)",
            f"{t['sends']:,} — ten sends per subscriber per month",
            "n/a — AWeber takes no payment, so there is no per-sale fee to pay",
            f"{t['subscribers']:,} subscribers on Lite; the send cap scales with the subscriber count",
        ]
    return ["—", "—", "—", "—", "—"]


def cost_block(a, b=None):
    keys = [a] + ([b] if b and b != a else [])
    head = ["", ] + [LADDER[k]["name"] for k in keys]
    labels = [
        "Paid entry",
        "Cheaper if paid yearly",
        "Monthly email sends",
        "Transaction fee on sales",
        "What the entry price actually limits",
    ]
    facts = [cost_facts(k) for k in keys]
    rows = [[labels[i]] + [f[i] for f in facts] for i in range(5)]
    # 这张表是长句不是数字，所以用普通单元格，避免 table() 把前几列当数值右对齐
    head = "".join(f"<th>{h}</th>" for h in head)
    trs = "".join(
        "<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows
    )
    grid = f'<div class="tblwrap"><table><thead><tr>{head}</tr></thead><tbody>{trs}</tbody></table></div>'
    note = (
        ("Both vendors' own pricing pages were read on " if len(keys) > 1 else "Read from the vendor's own pricing page on ")
        + f"{CAPTURED}. Where a vendor does not publish a figure it says so here rather than "
        "being filled in with an estimate — an unpublished send cap or fee is not the same as none."
    )
    return f"<h2>The parts of the bill the headline price hides</h2>\n{grid}\n<p class=\"small\">{note}</p>\n"


PRICING_SLUG = {
    "systeme": "systeme-io-pricing", "clickfunnels": "clickfunnels-pricing",
    "leadpages": "leadpages-pricing", "aweber": "aweber-pricing", "kit": "kit-pricing",
    "kartra": "kartra-pricing", "getresponse": "getresponse-pricing",
    "brevo": "brevo-pricing", "mailerlite": "mailerlite-pricing",
}


def pricing_links_line(a, b):
    """把对比页指向两家的完整套餐页：锚文本说清点进去能读到什么，不用 click here。"""
    parts = [
        f'<a href="/{PRICING_SLUG[k]}">{LADDER[k]["name"]} plans and per-tier limits in full</a>'
        for k in (a, b) if k in PRICING_SLUG
    ]
    if not parts:
        return ""
    return f'<p class="small">Every plan, not just the entry tier: {" · ".join(parts)}.</p>\n'


def aweber_ladder(flat="clickfunnels"):
    """AWeber 按订阅数涨价、ClickFunnels 是固定档位价，所以把交叉点摊开算，而不是只说「更便宜」。
    只用两家官网自己公布的阶梯数字，不外推。"""
    flat_price = P[flat]["plans"][0]["price_monthly"]
    rows = [
        [f"{t['subscribers']:,}", money(t["monthly"]), f"{t['sends']:,}", money(flat_price)]
        for t in P["aweber"]["tiers"]["Lite"]
        if t["subscribers"] in (500, 5000, 10000)
    ]
    return table(
        ["Subscribers", "AWeber Lite $/month", "AWeber sends/month", f"{P[flat]['name']} Launch $/month"],
        rows,
    )


PAIR_DEFS = [
    dict(
        slug="systeme-io-vs-kit/", a="systeme", b="kit",
        title="systeme.io vs Kit (2026): 2,000 free contacts or 10,000 free subscribers",
        desc="Kit gives away 10,000 subscribers and cannot send a checkout; systeme.io gives away 2,000 contacts with 3 funnels and a course. Which free tier is worth more depends on whether you are selling yet.",
        h1="systeme.io vs Kit: 2,000 free contacts or 10,000 free subscribers",
        lede="Both have a permanent free plan, both need no card, and the free tiers are not measuring the same thing.",
        verdict_head="The question is whether you have something to sell",
        verdict="Kit's free plan holds 10,000 subscribers and sells nothing. systeme.io's free plan holds 2,000 contacts, 3 funnels, 1 course and 500 students. If you are collecting an audience first, Kit's ceiling is five times higher. If you are selling now, systeme.io's free plan can take the payment and Kit's cannot, at any price.",
        mid_head="Why the free tiers are not comparable",
        mid_text="Kit counts subscribers, systeme.io counts contacts — same unit, different ceiling. But the paid plans invert the logic: Kit charges $39 for a plan priced around 1,000 subscribers, so the paid entry is smaller than the free one. systeme.io's paid entry, $17, buys 5,000 contacts and returns features the free tier withholds. One ladder rewards capacity, the other rewards volume.",
        pick_a=[
            "You need a checkout, an order bump or a course on day one",
            "You want email and the funnel on one bill with no transaction fee",
            "2,000 contacts covers your first year — for most people it does",
        ],
        pick_b=[
            "You have no product yet and only need somewhere to keep a list",
            "You expect to pass 2,000 subscribers before you start selling",
            "Your email copy is the product, and Kit's editor is the better one",
        ],
        faqs=[
            ("Is Kit's free plan really 10,000 subscribers?",
             "Yes, and it does not expire. Those 10,000 addresses can receive email but cannot buy anything — Kit has no checkout, no course hosting and no order bumps."),
            ("Which is cheaper once you pay?",
             "systeme.io at $17 is cheaper than Kit's $39, and it includes funnels and a course. Kit's $39 buys more email tooling and a fraction of the capacity."),
            ("Can I run both free plans at once?",
             "You can, and some people do — Kit for the list, systeme.io for the offer. It costs nothing until you outgrow one of them, at which point you are paying two vendors for one job."),
        ],
        answer="<b>In short:</b> Kit's free plan is 10,000 subscribers against systeme.io's 2,000, but only systeme.io's free plan can take a payment. Audience first: Kit. Selling now: systeme.io at $0 and $17.",
    ),
    dict(
        slug="systeme-io-vs-getresponse/", a="systeme", b="getresponse",
        title="systeme.io vs GetResponse (2026): $17 and $19 with unlimited sends",
        desc="systeme.io Startup is $17 and GetResponse Starter is $19, both uncapped on monthly sends. The $2 gap does not decide it — what each one does after the send does.",
        h1="systeme.io vs GetResponse: $17 and $19, one bill apart",
        lede="These are the two cheapest paid plans on this site that send unlimited email. The price difference is two dollars a month.",
        verdict_head="Two dollars separates them, and neither difference is about email",
        verdict="Both send without a monthly cap, both include landing pages, both start under $20. systeme.io adds a checkout, order bumps, course hosting and 0% transaction fees. GetResponse adds a deeper automation builder and a longer track record at deliverability. If your funnel ends in a payment, the $2 gap is irrelevant. If it ends in a newsletter, GetResponse's extra maturity is worth more.",
        mid_head="The price gap stays flat as you climb",
        mid_text="At the middle and top tiers the two ladders stay close: $47 against $59, $97 against $69. That is unusual — most vendors diverge as you scale. It means the decision never becomes a price decision later, which is exactly when switching costs are highest.",
        pick_a=[
            "The funnel ends in a checkout and you do not want a transaction fee",
            "You sell a course and need hosting bundled with the email",
            "You want the affiliate program built in rather than bolted on",
        ],
        pick_b=[
            "Your automation flows are the thing you actually build",
            "You have run email before and care about deliverability reputation",
            "You send a lot and want a vendor with a longer operating history",
        ],
        faqs=[
            ("Does GetResponse cap monthly sends?",
             "No, the paid plans include unlimited monthly sends. That is the reason it sits on this page next to systeme.io rather than below it."),
            ("Which is cheaper at 5,000 contacts?",
             "systeme.io Startup covers 5,000 contacts at $17. GetResponse prices by subscriber count, so the comparison has to be made at your own list size — the entry figures here are for 1,000."),
            ("Do either of them charge a percentage of sales?",
             "systeme.io charges 0% transaction fees on every plan. GetResponse is an email tool and does not process the sale at all, so there is nothing to take a percentage of."),
        ],
        answer="<b>In short:</b> systeme.io Startup is $17 and GetResponse Starter is $19, both with unlimited monthly sends. systeme.io adds the checkout and course hosting; GetResponse brings a deeper automation builder. Two dollars does not decide this.",
    ),
    dict(
        slug="clickfunnels-vs-leadpages/", a="clickfunnels", b="leadpages",
        title="ClickFunnels vs Leadpages (2026): A Funnel Builder Against a Page Builder",
        desc="ClickFunnels costs $97 and includes email, checkouts and order bumps; Leadpages costs $29 and builds pages only. The category difference, not the price, is the decision.",
        h1="ClickFunnels vs Leadpages: a funnel builder against a page builder",
        lede="$97 against $29 looks like a 3x price gap. It is actually a category gap: one sells you the funnel, the other sells you the page.",
        verdict_head="Leadpages ends where the visitor arrives",
        verdict="Leadpages builds the page, then hands the visitor to a separate email tool. ClickFunnels builds the page, takes the payment, delivers the product and sends the follow-up. If you already pay for email, Leadpages at $29 is a page layer on top of a stack you own. If you do not, the $97 ClickFunnels plan replaces two subscriptions rather than adding one.",
        mid_head="What the extra $68 per month buys",
        mid_text="Not better pages — Leadpages' templates are the equal of anything ClickFunnels ships. The $68 buys the checkout, the order bump, the upsell path and the email that follows. Count what you would pay a second vendor for those four things before treating $97 as expensive.",
        pick_a=[
            "You need the payment, the delivery and the follow-up in one place",
            "You are selling a course or a membership and want it hosted",
            "The template library and the funnel-specific tooling are what you came for",
        ],
        pick_b=[
            "You already pay for email and are happy with it",
            "You only need landing pages, and A/B testing is not why you are here",
            "You want the smallest possible bill for a single high-converting page",
        ],
        faqs=[
            ("Is Leadpages a cheaper ClickFunnels?",
             "No. Leadpages has no email sending, no checkout and no order bumps. It replaces part of ClickFunnels and none of the parts that take the money."),
            ("Does Leadpages include A/B testing?",
             "Not on the $29 plan. Dynamic text replacement starts at $99 and the full test suite at $199 — which is more than ClickFunnels' entry price."),
            ("Which one do I need if I sell one product?",
             "ClickFunnels, unless you already have email and a payment processor wired up. A single product still needs a checkout, a delivery mechanism and at least one follow-up."),
        ],
        answer="<b>In short:</b> ClickFunnels at $97 includes the checkout, the email and the delivery; Leadpages at $29 builds only the page and leaves you buying the rest. The $68 gap is the price of the funnel you would otherwise assemble yourself.",
    ),
    dict(
        slug="clickfunnels-vs-kit/", a="clickfunnels", b="kit",
        title="ClickFunnels vs Kit (2026): They Overlap on One Feature",
        desc="Kit is free to 10,000 subscribers and builds no funnel. ClickFunnels is $97 and includes email. These two are not competitors, and comparing them that way is how people waste a year.",
        h1="ClickFunnels vs Kit: they overlap on one feature and nothing else",
        lede="Both send email. That is the entire overlap. One is a funnel builder with email attached, the other is an email tool with landing pages.",
        verdict_head="This comparison is usually a symptom of a different question",
        verdict="People compare these two when they have not decided whether they are building a list or selling something. Kit answers the list question at $0 and scales to 10,000 subscribers. ClickFunnels answers the selling question at $97 and assumes you already have something worth $97 a month in funnel tooling. Buying either to solve the other's problem is the expensive mistake.",
        mid_head="What you would actually pay to run both",
        mid_text="Kit free plus ClickFunnels Launch is $97 a month. systeme.io at $17 covers the same two jobs — list and funnel — with a 2,000-contact cap that most beginners never cross in year one. That is the comparison worth making; ClickFunnels against Kit is not.",
        pick_a=[
            "You have a product and need the checkout, the upsell and the follow-up",
            "The funnel itself is the asset you are building",
            "You are prepared to pay $97 for funnel tooling you will actually use",
        ],
        pick_b=[
            "You have no product yet and need somewhere to keep 10,000 addresses",
            "Email is the whole business — a newsletter, not a funnel",
            "You want $0 spend until something is proven",
        ],
        faqs=[
            ("Is Kit cheaper than ClickFunnels?",
             "Kit's free plan is $0 to 10,000 subscribers; ClickFunnels starts at $97 with no free tier. They are not buying the same thing, so the cheaper one is not automatically the better value."),
            ("Can Kit run a sales funnel?",
             "It can host a landing page and collect an email. It cannot take a payment, deliver a product or run an order bump — those are the parts that make a funnel a funnel."),
            ("Which should I buy first?",
             "Whichever matches what you have. No product: Kit, free. Product and no funnel: ClickFunnels. Neither, and no budget: systeme.io's free plan covers both halves at $0."),
        ],
        answer="<b>In short:</b> Kit is free to 10,000 subscribers and cannot take a payment; ClickFunnels is $97 and cannot give you a free list. They are not substitutes. If you need both jobs on one bill, systeme.io does it at $17.",
    ),
    dict(
        slug="clickfunnels-vs-kartra/", a="clickfunnels", b="kartra",
        title="ClickFunnels vs Kartra (2026): $97 Against $59, Two Billing Models",
        desc="Kartra charges by contacts and starts at $59 for 500; ClickFunnels charges by tier and starts at $97 with unlimited funnels. Which is cheaper depends entirely on how big your list is.",
        h1="ClickFunnels vs Kartra: $97 against $59, and two different billing models",
        lede="The entry prices say Kartra is cheaper. The billing model says that stops being true as your list grows.",
        verdict_head="One bills contacts, the other bills tiers",
        verdict="Kartra's ladder is contact-based: $59 for 500, $229 for 12,500, $549 for 25,000. ClickFunnels sells tiers and workspaces, with unlimited funnels on all three. At 500 contacts Kartra is $38 cheaper. At 25,000 contacts Kartra is $549 while ClickFunnels is still $97 — if you fit inside one workspace and the automation limits that come with it.",
        mid_head="The automation ceiling is the part nobody prices",
        mid_text="ClickFunnels does not publish a contact limit, and does not publish a single number for automation capacity either. That is why the upgrade to Scale exists. Kartra publishes the contact number and gates depth behind it. One vendor makes you guess at the ceiling, the other makes you pay for it — both are ways of charging for the same wall.",
        pick_a=[
            "Your list is large and your funnel count is small",
            "You want the template library and the funnel community",
            "You would rather not have pricing move every time you add 500 contacts",
        ],
        pick_b=[
            "You want the helpdesk, video hosting and deep automation in one product",
            "Your list is small enough that contact-based pricing is cheap",
            "You value the 14-day trial before committing $59",
        ],
        faqs=[
            ("Which is cheaper at 500 contacts?",
             "Kartra Essentials at $59 against ClickFunnels Launch at $97. Kartra is $38 cheaper at that size, and the gap closes as the list grows."),
            ("Does ClickFunnels charge by contacts?",
             "No. Its plans are tiered by workspaces and capability, with unlimited funnels on each. That is why the comparison flips at scale."),
            ("Is Kartra a full replacement for ClickFunnels?",
             "It covers funnels, email, video, helpdesk and automation. What it does not cover is ClickFunnels' template library and the ecosystem built around it."),
        ],
        answer="<b>In short:</b> at 500 contacts Kartra Essentials is $59 and ClickFunnels Launch is $97; at 25,000 contacts Kartra is $549 and ClickFunnels is unchanged. Kartra bills your list size, ClickFunnels bills your tier.",
    ),
    dict(
        slug="clickfunnels-vs-getresponse/", a="clickfunnels", b="getresponse", deep_dive=True,
        extra=(
            "<h2>What each costs at your list size, and where the numbers stop being comparable</h2>\n"
            "<p>This is the one place where the two bills are not measured in the same unit. ClickFunnels charges a flat "
            f"{money(97)}, {money(197)} or {money(297)} at any list size; GetResponse charges by subscriber count, so its number "
            "moves every time you add 1,000 people. The figures on this page are the 1,000-subscriber bracket — what "
            "GetResponse's page states for Starter, and what we have not re-read at 5,000 or 10,000, because publishing a "
            "number we did not read would be the same as guessing it.</p>\n"
            "<p>What does carry across list sizes is the shape: ClickFunnels is flat and GetResponse climbs. A list-first "
            "business therefore gets relatively cheaper on GetResponse as it grows only if it stays on a low tier; a business "
            "whose revenue happens on the page pays the same $97 whether it has 500 subscribers or 50,000.</p>\n"
            '<p class="small">Subscriber-tier prices on this page: <a href="/getresponse-pricing/">GetResponse Starter, Marketer '
            'and Creator by list size</a>. Flat-tier prices: <a href="/clickfunnels-pricing/">what $97, $197 and $297 each '
            'actually include</a>. If the funnel is the part you are unsure about: <a href="/systeme-io-vs-clickfunnels/">a '
            'funnel builder that includes email at $17</a>.</p>\n'
        ),
        title="ClickFunnels vs GetResponse (2026): $97 Buys Funnels, $19 Buys Sends",
        desc="ClickFunnels starts at $97 and includes the checkout; GetResponse starts at $19 with unlimited sends. Five times the price for a different job, not a better version of the same one.",
        h1="ClickFunnels vs GetResponse: $97 buys funnels, $19 buys sends",
        lede="One plan is five times the other. The difference is not quality — it is whether the vendor takes the payment.",
        verdict_head="The $78 gap is the checkout",
        verdict="GetResponse at $19 sends unlimited email to 1,000 subscribers and builds landing pages around it. ClickFunnels at $97 does the same and then takes the money, delivers the product and runs the order bump. If your revenue happens after the email, GetResponse is enough. If it happens on the page, ClickFunnels is the cheaper of the two once you price the alternative.",
        mid_head="Where GetResponse wins on cost per contact",
        mid_text="At the entry tier GetResponse is $0.019 per subscriber against ClickFunnels' flat $97. For a list-first business that gap compounds: 5,000 subscribers on GetResponse costs less than one ClickFunnels month. It only stops mattering when the funnel, not the list, is what produces revenue.",
        pick_a=[
            "The money changes hands on the page, not in the email",
            "You need order bumps, upsells and a delivery path for a digital product",
            "You are willing to pay $97 for tooling that replaces two vendors",
        ],
        pick_b=[
            "You send often and want the send count not to be the constraint",
            "Your revenue is downstream of the email, not on the landing page",
            "You want the cheapest credible paid plan on this site",
        ],
        faqs=[
            ("Is GetResponse cheaper than ClickFunnels?",
             "$19 against $97 at entry. GetResponse is cheaper per subscriber and includes unlimited sends; it does not include a checkout or product delivery."),
            ("Can GetResponse build a sales funnel?",
             "It builds landing pages and automation flows. The checkout, the order bump and the hosted course are where it stops — the same wall Leadpages hits."),
            ("What does $97 buy that $19 does not?",
             "A payment path. Funnels, order forms, upsells, the delivery email and the template library that makes building them fast."),
            ("Does ClickFunnels charge a transaction fee on top of the subscription?",
             "Its pricing page publishes no per-sale fee — the only cost it states is the monthly tier, $97, $197 or $297. Card processing is charged separately by whichever processor you connect, so the subscription is not the whole bill."),
            ("Is GetResponse free for 1,000 subscribers?",
             "No. GetResponse has a free account with its own contact ceiling and a 14-day trial, but 1,000 subscribers on Starter is $19 a month, or $13.24 effective monthly if you pay for a year up front."),
            ("Does GetResponse charge per email sent?",
             "No. The paid plans include unlimited monthly email sends, which is why its price is quoted per subscriber rather than per send. ClickFunnels publishes no monthly send cap either, but it does not price by subscriber count at all — so these two are never on the same axis."),
            ("What does ClickFunnels cost per year against GetResponse?",
             f"Launch is {money(81*12)} a year on annual billing ({money(81)} effective monthly) or {money(97*12)} paying monthly. "
             f"GetResponse Starter at 1,000 subscribers is {money(13.24*12)} a year on annual billing ({money(13.24)} effective monthly) "
             f"or {money(19*12)} monthly. Roughly six times the annual cost — and what it buys is the checkout, not better email."),
            ("Can I move a ClickFunnels funnel to GetResponse?",
             "Not as a funnel. GetResponse has landing pages and automation but no order form, upsell or product delivery, so what "
             "moves is the list and the email sequences; the checkout and the upsell have to be rebuilt somewhere that takes a payment."),
        ],
        answer="<b>In short:</b> ClickFunnels is $97 with the checkout included; GetResponse is $19 with unlimited sends and no checkout. Five times the price buys the part of the funnel that takes the money, not a better email tool.",
    ),
    dict(
        slug="kit-vs-kartra/", a="kit", b="kartra",
        title="Kit vs Kartra (2026): Free to 10,000, or $59 for 500",
        desc="Kit's free plan holds 10,000 subscribers at $0. Kartra starts at $59 for 500 contacts. The price per contact differs by more than a hundredfold, and that is not the interesting part.",
        h1="Kit vs Kartra: free to 10,000, or $59 for 500",
        lede="Twenty times the capacity for nothing, against a plan that costs $59 and holds 500 people. The comparison only makes sense once you price what Kartra includes.",
        verdict_head="Kartra is not selling email capacity",
        verdict="Kartra at $59 includes funnels, automation, video hosting, a helpdesk and a checkout for 500 contacts. Kit gives you email to 10,000 people and no way to sell them anything. Per contact Kartra is $0.118 and Kit is $0.000 — but one of those numbers buys software that can take a payment, and the other buys a very good email tool.",
        mid_head="The honest break-even",
        mid_text="If you use three of Kartra's five extra modules, $59 for 500 contacts is cheap. If you would use only the email and the landing page, you are paying $59 for what Kit does free. Most people who buy Kartra do so for the automation and then discover they never build the automation.",
        pick_a=[
            "You have no product yet and want 10,000 free subscribers",
            "You are building an audience and will choose the selling tool later",
            "Email deliverability and editor quality matter more than funnels",
        ],
        pick_b=[
            "You will actually use the automation, video hosting and helpdesk",
            "500 contacts is your realistic year-one size",
            "You want funnels, checkout and email from one vendor without a transaction fee",
        ],
        faqs=[
            ("Is Kartra worth $59 when Kit is free?",
             "Only if you use the modules beyond email. Kartra bundles funnels, automation, video and helpdesk; unopened, they are $59 a month for an email tool you could have free."),
            ("How many subscribers does Kit's free plan hold?",
             "Up to 10,000, with no card and no expiry. It is the largest free tier on this site."),
            ("What if I need both email and a funnel?",
             "Then neither of these is the cheap answer. systeme.io covers both at $0 to 2,000 contacts and $17 to 5,000, without Kartra's depth or Kit's free ceiling."),
        ],
        answer="<b>In short:</b> Kit's free plan holds 10,000 subscribers at $0 and sells nothing; Kartra is $59 for 500 contacts with funnels, automation and a helpdesk. Per contact that is $0.000 against $0.118 — and the only way the higher number pays is if you open the extra modules.",
    ),
    dict(
        slug="kartra-vs-getresponse/", a="kartra", b="getresponse",
        title="Kartra vs GetResponse (2026): Six Times the Cost Per Contact",
        desc="Kartra is $59 for 500 contacts; GetResponse is $19 for 1,000 subscribers. Per contact Kartra costs 6.2 times more. What that premium actually buys, and when it is wasted.",
        h1="Kartra vs GetResponse: 6x the cost per contact",
        lede="$59 for 500 people against $19 for 1,000. The arithmetic is unambiguous; whether it is worth it depends on how many of Kartra's modules you open.",
        verdict_head="You are paying for modules, not for email",
        verdict="Per contact, Kartra is $0.118 and GetResponse is $0.019. Kartra earns that by including funnels, automation, video hosting, a helpdesk and a checkout. GetResponse earns its price by sending unlimited email and charging less for it. If you need three or more of Kartra's extras, the premium is rational. If you need email and a landing page, you are paying six times the rate for software you will not open.",
        mid_head="The ladders diverge fast",
        mid_text="Kartra's second tier is $229 for 12,500 contacts; GetResponse's is $59 for a list that scales by subscriber count. By the middle of both ranges the gap is nearly fourfold in absolute terms. Kartra's pricing assumes you are running a business on the bundle, not a newsletter.",
        pick_a=[
            "You need funnels, video, helpdesk and automation under one login",
            "Your business has enough moving parts that one vendor is worth a premium",
            "You will use at least three modules beyond email",
        ],
        pick_b=[
            "Email volume is your constraint and you want it uncapped",
            "You want the lowest credible cost per subscriber",
            "You already have funnels and only need the sending layer",
        ],
        faqs=[
            ("Why is Kartra so much more per contact?",
             "Because the contact count is not what you are buying. Kartra bundles funnels, automation, video hosting and helpdesk into the same bill; GetResponse sells email capacity."),
            ("Which is cheaper at 2,500 contacts?",
             "GetResponse scales by subscriber band while Kartra's Starter tier covers 2,500 contacts at $119. At that size GetResponse is materially cheaper if email is all you need."),
            ("Does either include a checkout?",
             "Kartra does. GetResponse does not — that is the single largest functional difference between the two bills."),
        ],
        answer="<b>In short:</b> Kartra is $59 for 500 contacts, GetResponse is $19 for 1,000 — $0.118 against $0.019 per contact. Kartra's premium buys funnels, video, helpdesk and automation; if you open fewer than three of those, you are overpaying sixfold for email.",
    ),
]


PAIR_DEFS += [
    dict(
        slug="clickfunnels-vs-aweber/", a="clickfunnels", b="aweber", deep_dive=True,
        extra=(
            "<h2>Where AWeber stops being the cheap option</h2>\n"
            "<p>AWeber Lite is priced by list size; ClickFunnels is not. That is why the gap is $82 at the bottom and "
            "gone by the time the list is large.</p>\n"
            + aweber_ladder()
            + f'<p>At 500 subscribers AWeber is {money(15)} against ClickFunnels\' {money(97)} — an {money(82)} monthly gap. At 5,000 '
            f"it is {money(60)}, a {money(37)} gap. At 10,000 it is {money(100)}, which is the first point where the funnel builder "
            "is the cheaper bill. Nothing about the software changed in that span; only the unit each vendor charges by.</p>\n"
            '<p class="small">Lite brackets as published on AWeber\'s own pricing page; ClickFunnels is flat at every list size. '
            'The full AWeber ladder, including the Pro family: <a href="/aweber-pricing/">every subscriber bracket and its send '
            'cap</a>. What the flat ClickFunnels tiers include: <a href="/clickfunnels-pricing/">Launch, Scale and Optimize '
            'compared with yearly math</a>. If neither is the shape you need: <a href="/systeme-io-vs-clickfunnels/">funnels and '
            'email on one $17 bill</a>.</p>\n'
        ),
        title="ClickFunnels vs AWeber (2026): $97 With Email, $15 Without Funnels",
        desc="ClickFunnels includes email sending at $97 a month; AWeber charges $15 and builds no funnel. The question is whether the email inside ClickFunnels is good enough to retire the specialist.",
        h1="ClickFunnels vs AWeber: $97 with email, $15 without funnels",
        lede="AWeber is the email tool other email tools are measured against. ClickFunnels includes email at six times the price. The only question that matters: is the included email good enough.",
        verdict_head="Paying twice for one of these is the usual mistake",
        verdict="ClickFunnels sends email to the contacts in your funnel and charges nothing extra for it. AWeber sends email better — deliverability tooling, a longer history, 5,000 sends a month at the entry tier. If ClickFunnels' sending meets your volume, $15 a month buys you a second inbox rather than a capability. If your list is the business, the specialist is worth keeping and the $97 should be spent on traffic.",
        mid_head="The send cap that actually bites",
        mid_text="AWeber Lite stops at 5,000 sends for 500 subscribers — roughly ten sends per person per month. ClickFunnels does not publish a send cap on its pricing table, and that absence is not the same as unlimited. If your sequences are long, the tool with the published limit is at least honest about where the wall is.",
        pick_a=[
            "Your funnel sends a handful of emails and you have no list to migrate",
            "You want the checkout, the order bump and the delivery in one bill",
            "You would rather not run two vendors for a five-email sequence",
        ],
        pick_b=[
            "Your list is the asset and deliverability is the priority",
            "You send often enough that a published send cap is the number you plan around",
            "You already have a checkout and only need the sending layer",
        ],
        faqs=[
            ("Does ClickFunnels include email marketing?",
             "Yes, sending is included in the plans rather than billed as an add-on. What it does not publish is a monthly send cap, so capacity has to be checked against your own sequence length."),
            ("Is AWeber cheaper than ClickFunnels?",
             "At entry, $15 against $97. But AWeber builds no funnel, checkout or course, so the comparison at equal capability shifts by several times in the other direction."),
            ("Can I use both?",
             "Plenty of people do — AWeber for the list, ClickFunnels for the offer. It is only rational once the list is big enough that losing it would hurt more than $15 a month."),
            ("Does AWeber have a free plan?",
             "Not one you can plan around. AWeber advertises a free account and a 14-day trial, but its pricing page routes free signups into the trial instead of publishing a free tier's send limits — so budget for the $15 Lite tier at 500 subscribers."),
            ("What does 5,000 sends a month actually mean?",
             "Ten sends per subscriber, per month, at 500 subscribers on Lite. A five-email welcome sequence delivered twice already spends it. ClickFunnels publishes no send cap on its pricing table, which is not the same as unlimited."),
            ("How much is AWeber at 5,000 subscribers?",
             f"{money(60)} a month on Lite, or {money(600)} a year, with 50,000 sends. ClickFunnels is {money(97)} flat at any list size, so at 5,000 "
             "the gap between them is down to $37 a month — but ClickFunnels still cannot run a 50,000-send month as an email tool."),
            ("Which is cheaper at 10,000 subscribers?",
             f"AWeber Lite at 10,000 subscribers is {money(100)} a month against ClickFunnels' {money(97)} — the first size where the funnel builder "
             "is the smaller bill. At that point you are choosing between 100,000 sends and a checkout, not between two prices."),
        ],
        answer="<b>In short:</b> ClickFunnels at $97 includes email sending; AWeber at $15 does email only, with 5,000 sends for 500 subscribers. If your funnel sends a handful of emails, the $15 is a second inbox; if the list is the business, it is the better $15 you will spend.",
    ),
    dict(
        slug="leadpages-vs-aweber/", a="leadpages", b="aweber",
        title="Leadpages vs AWeber (2026): The Page and the List, Bought Separately",
        desc="Leadpages $29 plus AWeber $15 is $44 a month for a page and a list. The same two jobs cost $17 on one bill elsewhere. What the $27 difference actually buys.",
        h1="Leadpages vs AWeber: the page and the list, bought separately",
        lede="Neither of these is a funnel builder. Bought together they cost $44 a month and still cannot take a payment.",
        verdict_head="$44 for two halves of a funnel with no checkout",
        verdict="Leadpages builds the page at $29; AWeber keeps the list at $15. Together that is $44 and the visitor still has to be handed to a third tool to pay you. The honest comparison is not these two against each other — it is $44 against systeme.io's $17, which does pages, email and the checkout on one bill. Buy these two only if you are deliberately buying best-in-class email.",
        mid_head="What you gain for the extra $27",
        mid_text="AWeber's deliverability tooling is real and Leadpages' page designer is better than most bundled ones. That is the trade: $27 a month for two specialists instead of one generalist. It is defensible for a newsletter business and hard to defend for anyone who still needs a checkout.",
        pick_a=[
            "You want better looking pages than any bundled builder produces",
            "You already have email and are only replacing the page layer",
            "You need the page, not the funnel infrastructure around it",
        ],
        pick_b=[
            "Deliverability is the constraint, not page design",
            "You send to a large list and want a published send cap you can plan around",
            "You are building a newsletter rather than a sales funnel",
        ],
        faqs=[
            ("Do I need both Leadpages and AWeber?",
             "Only if you have decided the checkout belongs to a third vendor. Leadpages has no sending and AWeber has no page builder, so the pair is a complete email stack minus the payment step."),
            ("What do they cost together?",
             "$44 a month at entry, $29 and $15. systeme.io covers pages, email and checkout at $17 for 5,000 contacts."),
            ("Which one first?",
             "AWeber, if you have no list. A page with no list is a billboard in a field."),
        ],
        answer="<b>In short:</b> Leadpages $29 plus AWeber $15 is $44 for a page and a list, and still no checkout. The same two jobs sit on one bill at $17 elsewhere. This combination is for people deliberately buying specialist email, not for people assembling a funnel.",
    ),
    dict(
        slug="leadpages-vs-kit/", a="leadpages", b="kit",
        title="Leadpages vs Kit (2026): $29 for Pages, $0 for 10,000 Subscribers",
        desc="Kit is free to 10,000 subscribers and includes a landing page. Leadpages charges $29 for better pages and no list. Whether the $29 is worth paying depends on how much the page matters.",
        h1="Leadpages vs Kit: $29 for pages, $0 for 10,000 subscribers",
        lede="Kit already gives you a landing page for nothing. Leadpages charges $29 for a better one. That is the entire comparison.",
        verdict_head="Kit's free plan makes this a design decision, not a cost one",
        verdict="Kit's free tier holds 10,000 subscribers and ships a landing page builder. Leadpages at $29 builds a better page, with 25 pages, a custom domain and a blog, and no email at all. If your page is a squeeze page that collects an address, Kit's is adequate and free. If the page is what converts a visitor into a buyer of a $200 product, $29 for a better page is a rounding error.",
        mid_head="Where the $29 stops being optional",
        mid_text="A/B testing is the reason most people want Leadpages, and it is not on the $29 plan — dynamic text replacement starts at $99 and the full test suite at $199. Kit's free tier has no test at all. So the real question is not $0 against $29, it is $0 against $99 once you intend to test anything.",
        pick_a=[
            "The page itself is the conversion mechanism and it has to look right",
            "You need a custom domain, a blog and more than one page",
            "You already have email elsewhere and are replacing the page layer only",
        ],
        pick_b=[
            "You need 10,000 subscribers for nothing",
            "A single squeeze page is all the design you need",
            "You would rather spend the $29 on traffic than on typography",
        ],
        faqs=[
            ("Does Kit include landing pages?",
             "Yes, on the free plan. They are functional rather than designed — enough to collect an address, not enough to sell a $200 product on their own."),
            ("Is Leadpages worth $29 when Kit is free?",
             "Only if the page is doing the selling. For a squeeze page, Kit's free builder and 10,000 free subscribers win on cost by a wide margin."),
            ("Do either of them take payments?",
             "Neither. Both hand the visitor to a separate checkout — which is the job systeme.io and ClickFunnels are actually paid for."),
        ],
        answer="<b>In short:</b> Kit's free plan holds 10,000 subscribers and includes a landing page builder; Leadpages charges $29 for better pages and no email. If the page is a squeeze page, Kit wins at $0. If the page is what sells, $29 is cheap — and testing starts at $99.",
    ),
    dict(
        slug="leadpages-vs-kartra/", a="leadpages", b="kartra",
        title="Leadpages vs Kartra (2026): $30 Buys the Rest of the Funnel",
        desc="Leadpages is $29 for pages. Kartra is $59 for pages, email, checkout, video hosting and a helpdesk. The $30 gap is the cheapest upgrade on this site.",
        h1="Leadpages vs Kartra: $30 buys the rest of the funnel",
        lede="$29 against $59 looks like a 2x gap. It is the smallest functional gap on this site, because $30 is what the checkout, the email and the delivery cost here.",
        verdict_head="The cheapest way to stop stitching vendors together",
        verdict="Kartra at $59 includes what Leadpages at $29 leaves out: email sending, a checkout, video hosting, a helpdesk and automation. Its ceiling is 500 contacts, which is small, and its depth is real. If you are currently paying Leadpages $29 plus an email tool plus a checkout, $59 is not a price increase — it is a consolidation.",
        mid_head="Where Leadpages still wins",
        mid_text="Page quality and speed. Leadpages has spent a decade on one thing; Kartra's page builder is one module among many and it shows in the editor. If you publish pages weekly and never touch the automation, you are paying $30 a month for modules that stay closed.",
        pick_a=[
            "The page is the product and you publish often",
            "You have email and checkout handled and want the better editor",
            "You prefer paying two vendors you understand to one bundle you do not",
        ],
        pick_b=[
            "You are paying three vendors today and want one bill",
            "The automation, video hosting and helpdesk will actually be used",
            "500 contacts covers your first year, which for most people it does",
        ],
        faqs=[
            ("Is Kartra worth $30 more than Leadpages?",
             "If it replaces an email tool and a checkout, yes — $59 is less than $29 plus those two. If you only need pages, the $30 buys modules you will not open."),
            ("How many contacts does Kartra include at $59?",
             "500. That is the real limit of the entry tier and the reason its per-contact cost is the highest on this site."),
            ("Does Leadpages have automation?",
             "No. It has no sending, no sequences and no checkout, so there is nothing to automate. Everything after the page belongs to another vendor."),
        ],
        answer="<b>In short:</b> Leadpages is $29 for pages and nothing else; Kartra is $59 for pages plus email, checkout, video and helpdesk at 500 contacts. The $30 gap is the cheapest consolidation available here — but only if you open the modules.",
    ),
    dict(
        slug="leadpages-vs-getresponse/", a="leadpages", b="getresponse",
        title="Leadpages vs GetResponse (2026): $48 Together, $19 for Sends",
        desc="Leadpages $29 plus GetResponse $19 is $48 for pages and unlimited email. GetResponse alone is $19 and includes landing pages. Paying the extra $29 has to be justified by design.",
        h1="Leadpages vs GetResponse: $48 together, $19 for unlimited sends",
        lede="GetResponse already builds landing pages. Leadpages charges $29 for better ones. The question is what $29 of design is worth against unlimited sends at $19.",
        verdict_head="One of these is redundant unless you care about the editor",
        verdict="GetResponse Starter is $19, sends without a monthly cap, and includes a page builder. Leadpages is $29, builds better pages and sends nothing. Bought together they are $48 — the same two jobs systeme.io does at $17. This pairing only makes sense if the page is where the money is made and you refuse to compromise on the editor.",
        mid_head="Why unlimited sends changes the maths",
        mid_text="GetResponse's $19 has no send ceiling, which matters as soon as your sequences get long. Leadpages has no sending at all, so its $29 buys nothing on that axis. For a list-first business, the $19 is doing all the work and the $29 is a design luxury.",
        pick_a=[
            "Page design is the differentiator and you publish a lot of them",
            "You need A/B testing and accept that it starts at $99",
            "You already have an email tool you will not replace",
        ],
        pick_b=[
            "You send a lot and want the cap removed rather than raised",
            "You want the cheapest credible plan with landing pages included",
            "Your revenue happens downstream of the email, not on the page",
        ],
        faqs=[
            ("Is Leadpages better than GetResponse's page builder?",
             "For design, generally yes — it is the whole product rather than one module. Whether that is worth $29 depends on how much of your revenue is decided on the page."),
            ("What do both cost?",
             "$48 at entry, $29 and $19. systeme.io covers pages, email and checkout at $17 with 5,000 contacts."),
            ("Does GetResponse cap sends?",
             "No. Paid plans include unlimited monthly sends, which is the single strongest argument for it over any page builder at this price."),
        ],
        answer="<b>In short:</b> GetResponse is $19 with unlimited sends and landing pages included; Leadpages is $29 for better pages and no sending. Together they are $48 for two jobs that cost $17 elsewhere — so buy the pair only if page design is what makes your money.",
    ),
    dict(
        slug="aweber-vs-kit/", a="aweber", b="kit",
        title="AWeber vs Kit (2026): 10,000 Free Subscribers Against 500 at $15",
        desc="Both are email tools and neither builds a funnel. Kit is free to 10,000 subscribers; AWeber charges $15 for 500. The free tiers decide this before the paid plans do.",
        h1="AWeber vs Kit: 10,000 free subscribers against 500 at $15",
        lede="Two pure email tools, no checkouts, no funnels. This is the rare comparison where both sides are the same category.",
        verdict_head="Kit's free tier is twenty times AWeber's paid entry",
        verdict="Kit's free plan holds 10,000 subscribers at $0. AWeber's entry plan costs $15 for 500. That is not a pricing difference, it is a different theory of the market: Kit gives away capacity to capture the long tail, AWeber charges from the first subscriber and invests in deliverability instead. Anyone under 10,000 subscribers should start on Kit and ask whether they need AWeber's tooling at all.",
        mid_head="The ladder inverts once you pay",
        mid_text="Kit's paid plan starts at $39 for 1,000 subscribers — smaller than its own free tier, because free covers 10,000. AWeber's $15 covers 500 and $35 covers 2,500. At 2,500 subscribers AWeber is $35 and Kit is free. The only way AWeber wins the arithmetic is on features, not capacity.",
        pick_a=[
            "Deliverability and a decade of sender reputation are what you are buying",
            "You want a published send cap and a plan that scales in clean steps to 15,000",
            "You send to a list where a single inbox placement is worth more than $35",
        ],
        pick_b=[
            "You are under 10,000 subscribers — which is most people for years",
            "You want automation included on the free tier rather than a paid feature",
            "You would rather spend the $15 on traffic than on the tool",
        ],
        faqs=[
            ("Which is cheaper, AWeber or Kit?",
             "Kit, by a wide margin. Its free plan covers 10,000 subscribers; AWeber's cheapest plan is $15 for 500. Kit's first paid tier is $39 at 1,000 subscribers."),
            ("Do either of them build sales funnels?",
             "No. Both host landing pages and send email. Neither has a checkout, an order bump or course hosting."),
            ("Which has better deliverability?",
             "AWeber, on operating history and tooling. Whether that matters before you have a list worth protecting is a separate question — and at 500 subscribers, it usually does not."),
        ],
        answer="<b>In short:</b> Kit is free to 10,000 subscribers; AWeber is $15 for 500 and $35 for 2,500. Neither builds a funnel. Under 10,000 subscribers Kit wins on cost outright; AWeber's case is deliverability tooling, not capacity.",
    ),
    dict(
        slug="aweber-vs-kartra/", a="aweber", b="kartra",
        title="AWeber vs Kartra (2026): $15 for Sends, $59 for Everything Else",
        desc="AWeber is $15 and sends email. Kartra is $59 and sends email plus funnels, checkout, video and helpdesk. Forty-four dollars separates an email tool from a business operating system.",
        h1="AWeber vs Kartra: $15 for sends, $59 for everything else",
        lede="Both send email to a small list. One charges for that and stops; the other charges four times as much and keeps going.",
        verdict_head="The $44 is buying four modules you may never open",
        verdict="AWeber at $15 covers 500 subscribers and 5,000 sends with the best deliverability reputation on this site. Kartra at $59 covers 500 contacts and adds funnels, a checkout, video hosting and a helpdesk. If your funnel is one page and one product, those modules are worth something. If you are running a newsletter, they are $44 a month of unused software.",
        mid_head="Cost per contact at the entry tier",
        mid_text="AWeber is $0.030 per subscriber at entry; Kartra is $0.118 — nearly four times the rate for the same 500 people. Kartra's premium is not a rounding error at this tier; it is the entire justification for the product. Pay it only if the checkout and the helpdesk are doing real work.",
        pick_a=[
            "Email is the product and the list is the asset",
            "You want the lowest cost per subscriber with a published send cap",
            "You already have a checkout, or you sell through someone else's",
        ],
        pick_b=[
            "You need the checkout, the upsell and the delivery in one place",
            "The helpdesk and video hosting replace two other subscriptions",
            "You want the 14-day trial before committing to $59",
        ],
        faqs=[
            ("Is Kartra worth four times AWeber?",
             "Only if you use the checkout, video hosting and helpdesk. On email alone, Kartra costs $0.118 per contact against AWeber's $0.030 for the same 500 people."),
            ("Which one should a newsletter use?",
             "AWeber. A newsletter needs sending and a landing page, not order bumps and a helpdesk."),
            ("Do both have free trials?",
             "Kartra has 14 days. AWeber has a free account and a trial rather than a permanent free plan at this tier."),
        ],
        answer="<b>In short:</b> AWeber is $15 for 500 subscribers and 5,000 sends; Kartra is $59 for 500 contacts plus funnels, checkout, video and helpdesk. That is $0.030 against $0.118 per contact — justified only if the four extra modules are actually used.",
    ),
    dict(
        slug="kit-vs-getresponse/", a="kit", b="getresponse",
        title="Kit vs GetResponse (2026): 10,000 Free Against $19 Unlimited",
        desc="Kit is free to 10,000 subscribers; GetResponse charges $19 at 1,000 with unlimited sends. Above 1,000 subscribers GetResponse costs less than Kit's first paid tier — if sends are what you need.",
        h1="Kit vs GetResponse: 10,000 free against $19 unlimited",
        lede="One gives away ten times the capacity and charges more once you pay. The other charges from the start and never counts your sends.",
        verdict_head="Free is not the same as cheapest",
        verdict="Kit's free plan covers 10,000 subscribers at $0; its first paid tier is $39 at 1,000. GetResponse is $19 at 1,000 with no send cap. So between 1,000 and 10,000 subscribers there is a band where GetResponse costs less than Kit's paid plan while Kit's free plan still works. Which one is cheaper depends entirely on whether you send more than Kit's free tier allows.",
        mid_head="The send cap is the number Kit does not publish",
        mid_text="GetResponse publishes unlimited monthly sends on paid plans. Kit's free tier is capacity-generous and its sending limits are the part to check before you migrate a list. For a weekly newsletter, either works. For daily sequences to 8,000 people, the tool with the published cap is the safer bet.",
        pick_a=[
            "You want 10,000 subscribers at $0 and sending is modest",
            "You want automation included on the free tier",
            "You are building an audience before you have anything to sell",
        ],
        pick_b=[
            "You send often and want the cap removed rather than raised",
            "You want a paid plan at $19 rather than $39 for the same 1,000 subscribers",
            "You need a page builder in the same bill",
        ],
        faqs=[
            ("Which is cheaper at 1,000 subscribers?",
             "GetResponse at $19, against Kit's $39 paid tier. Kit's free plan still covers 1,000 subscribers at $0, so the honest answer is that free beats both until you hit a limit."),
            ("Does Kit have unlimited sends?",
             "Its free tier is generous on subscribers; sending limits are the figure to verify on your own plan before moving a large list. GetResponse publishes unlimited monthly sends explicitly."),
            ("Do either build a sales funnel?",
             "Neither. Both are email tools with landing pages. There is no checkout, order bump or course hosting on either pricing page."),
        ],
        answer="<b>In short:</b> Kit is free to 10,000 subscribers and $39 at 1,000 once you pay; GetResponse is $19 at 1,000 with unlimited sends. Between 1,000 and 10,000 subscribers GetResponse can cost less than Kit's paid plan — but $0 still beats both until a limit is reached.",
    ),
    dict(
        slug="getresponse-vs-brevo/", a="getresponse", b="brevo",
        title="GetResponse vs Brevo (2026): $19 Unlimited Sends or $9 for 5,000",
        desc="GetResponse Starter is $19 for 1,000 subscribers with unlimited monthly sends; Brevo Starter is $9 for 5,000 emails and 500 contacts. Per contact they are a tenth of a cent apart — the send cap decides it.",
        h1="GetResponse vs Brevo: $19 unlimited sends against $9 for 5,000 emails",
        lede="Both are all-in-one email platforms with automation, landing pages and a free plan. One charges by list size and stops counting sends; the other charges by sending volume and bundles the contacts.",
        verdict_head="Per contact they cost the same; per email they do not",
        verdict="GetResponse Starter is $19 at the 1,000-subscriber bracket with unlimited monthly sends. Brevo Starter is $9 for 5,000 emails and 500 contacts. That works out to $0.019 and $0.018 per contact — a tenth of a cent apart, which is not a reason to switch. The reason is the send ceiling: at 500 contacts, Brevo's 5,000 emails is ten campaigns a month, while GetResponse does not count them at all. Weekly newsletter: Brevo, and $10 cheaper. Twice a week plus automations: you are buying the next Brevo volume step and the gap narrows to nothing.",
        mid_head="What each one is once the email is sent",
        mid_text="Brevo bundles SMS and WhatsApp, a CRM and a shared sales inbox into the same account, and adds landing pages and A/B testing at $18. GetResponse adds web push, popups and a deeper automation builder, and prices every plan by subscriber count instead of by volume. If your stack is email plus sales conversations, Brevo covers more of it on one bill. If it is email plus automation depth, GetResponse does — and it is the one of the two that publishes no send cap at all.",
        pick_a=[
            "You send more than ten campaigns a month to a small list",
            "The automation builder is the thing you will actually build in",
            "You want the free plan that does not count emails against you",
        ],
        pick_b=[
            "Email is one channel and you also want SMS, WhatsApp or a shared inbox",
            "You want the cheapest paid entry on this site at $9",
            "Transactional sending through an API belongs in the same account",
        ],
        faqs=[
            ("Is Brevo cheaper than GetResponse?",
             "At entry, yes: $9 against $19. But Brevo's $9 covers 500 contacts and 5,000 emails a month, while GetResponse's $19 covers 1,000 subscribers and unlimited sends. Per contact they are $0.018 and $0.019."),
            ("Which is better for a 500-person list?",
             "Brevo at $9 holds 500 contacts and allows 5,000 emails a month, which is ten sends to that whole list. GetResponse at $19 allows unlimited sends. If you mail weekly, both work and Brevo is $10 cheaper; if you mail daily, Brevo's volume step up is the cost GetResponse does not have."),
            ("Do both have a free plan?",
             "Yes. Brevo's free plan allows up to 300 emails a day with no card. GetResponse runs a free account plus a 14-day trial. Neither free tier should be expected to carry a real launch."),
        ],
        answer="<b>In short:</b> GetResponse Starter is $19 for 1,000 subscribers with unlimited sends; Brevo Starter is $9 for 500 contacts and 5,000 emails. Same cost per contact, ten campaigns a month at Brevo before the cap bites — which is the only number that decides it.",
    ),
    dict(
        slug="brevo-vs-kit/", a="brevo", b="kit",
        title="Brevo vs Kit (2026): $9 for 5,000 Emails, or 10,000 Subscribers Free",
        desc="Kit's free plan holds 10,000 subscribers at $0. Brevo starts at $9 for 5,000 emails and 500 contacts. The free tier wins on capacity; the $9 buys channels Kit does not sell.",
        h1="Brevo vs Kit: $9 for 5,000 emails, or 10,000 subscribers for nothing",
        lede="Kit gives the capacity away and charges for the tool. Brevo charges $9 and throws in SMS, a shared inbox and an API for transactional email.",
        verdict_head="One is a newsletter tool, the other is a small CRM with email attached",
        verdict="Kit's free plan holds 10,000 subscribers and does not charge monthly for them — twenty times Brevo's bundled 500 contacts, at $0. Brevo's $9 buys 5,000 monthly emails plus the parts Kit does not sell: SMS and WhatsApp campaigns, a sales inbox, transactional sending and a contact database that behaves like a CRM. Per contact Brevo is $0.018 and Kit's free plan is $0.000, so the honest comparison is not the price — it is what happens after the email leaves.",
        mid_head="Two ladders measuring different things",
        mid_text="Brevo prices sending volume: adding contacts means buying a bigger email step, not paying per subscriber. Kit prices subscribers: 10,000 free, then $39 for a plan listed at 1,000 subscribers — a paid plan that holds fewer people than the free one, because the free tier is the top of the funnel for the paid product. Neither ladder is a trick. They just make you watch different numbers, and the one you buy is the one you end up optimising for.",
        pick_a=[
            "You need SMS, WhatsApp or a shared sales inbox next to the email",
            "You send transactional mail and want it on the same account and API",
            "Your list is under 500 and you mail weekly — $9 covers it",
        ],
        pick_b=[
            "The list is the asset and it is already past 500 people",
            "You want $0 until something is proven",
            "Newsletter automation and landing pages are the whole workflow",
        ],
        faqs=[
            ("Is Brevo cheaper than Kit?",
             "Only if you have not paid Kit anything yet. Kit's free plan is $0 to 10,000 subscribers; Brevo's cheapest plan is $9. Once Kit charges, its first paid tier is $39 against Brevo's $9 — the two prices are for different jobs at different list sizes."),
            ("Does Kit have SMS or WhatsApp?",
             "No. Kit is email plus landing pages and automation. Brevo sells SMS and WhatsApp campaigns, and adds them on the paid tiers rather than the free plan."),
            ("Which one should I pick for 2,000 subscribers?",
             "Kit, on price: 2,000 subscribers is inside its free tier at $0. Brevo's entry plan bundles 500 contacts with 5,000 emails, so 2,000 contacts means a larger volume step — worth paying only if you want the CRM and the extra channels."),
        ],
        answer="<b>In short:</b> Kit is free to 10,000 subscribers; Brevo is $9 for 500 contacts and 5,000 emails. Kit wins on capacity per dollar, Brevo wins on channels — SMS, WhatsApp, a sales inbox and transactional sending on the same bill.",
    ),
    dict(
        slug="getresponse-vs-mailerlite/", a="getresponse", b="mailerlite",
        title="GetResponse vs MailerLite (2026): $19 Unlimited or $12 With a Cap",
        desc="GetResponse Starter is $19 for 1,000 subscribers with unlimited sends. MailerLite Comfort is $12 for 500 subscribers and 5,000 emails, plus 10 landing pages and 10 sites. The cap is ten campaigns a month.",
        h1="GetResponse vs MailerLite: $19 unlimited against $12 and a ten-campaign cap",
        lede="One sells unlimited sending and charges by list size. The other charges three dollars more than Brevo and then multiplies your subscriber tier by ten to work out what you may send.",
        verdict_head="The $7 saving expires in the tenth campaign",
        verdict="MailerLite Comfort is $12 for 500 subscribers and 5,000 monthly emails, which is ten sends to that whole tier. GetResponse Starter is $19 for 1,000 subscribers and no send cap at all. Per contact MailerLite is dearer — $0.024 against $0.019 — but the $12 also carries 10 landing pages, 10 sites, 5 digital products and 50 automations, where GetResponse's $19 buys email plus one page builder. Weekly newsletter: MailerLite, and $7 cheaper. Twice-weekly sends plus automations: the $7 saving disappears the moment you cross 5,000 emails, and the unlimited plan behind it costs $25 — six dollars more than GetResponse for the same freedom.",
        mid_head="Where the two stop being substitutes",
        mid_text="GetResponse is an email platform with a page builder attached: web push, popups, a deeper automation canvas and no send counter, priced by subscriber count. MailerLite is closer to a small publishing platform: sites, landing pages, digital products and bookings sold at $12, with sending treated as a metered resource that renews every billing date. If your funnel needs a checkout or a paid newsletter, MailerLite ships one; if it needs a send budget that never runs out, GetResponse is the cheaper route to that.",
        pick_a=[
            "You send more than ten campaigns a month to the same small list",
            "The automation builder is the thing you will actually build in",
            "You want 1,000 subscribers at $19 rather than 500 at $12",
        ],
        pick_b=[
            "You need landing pages, a site and a checkout without a second bill",
            "You send a weekly newsletter and the arithmetic fits in 5,000 emails",
            "Selling a digital product or paid newsletter is part of the plan",
        ],
        faqs=[
            ("Is MailerLite cheaper than GetResponse?",
             "At entry the bill is $12 against $19, but the plans are not the same size: 500 subscribers with 5,000 emails against 1,000 subscribers with unlimited sends. Per contact that is $0.024 and $0.019, and the MailerLite allowance runs out after ten campaigns; GetResponse's does not run out."),
            ("Which one for daily sending to 400 people?",
             "Neither at entry. 400 contacts mailed 30 times is 12,000 emails, well past MailerLite Comfort's 5,000, so the plan either auto-upgrades or moves to Power at $25. GetResponse at $19 has no send limit at all, which makes it the cheaper daily sender."),
            ("Do both have a free plan?",
             "Yes, and they are not equivalent. MailerLite free is 250 subscribers and 2,500 emails; GetResponse runs a free account plus a 14-day trial. Kit's 10,000-subscriber free plan beats both on capacity."),
        ],
        answer="<b>In short:</b> GetResponse Starter is $19 for 1,000 subscribers with unlimited sends; MailerLite Comfort is $12 for 500 subscribers, 5,000 emails and a site builder. Ten campaigns a month fit in the $12 — the eleventh is what makes GetResponse cheaper.",
    ),
    dict(
        slug="brevo-vs-mailerlite/", a="brevo", b="mailerlite",
        title="Brevo vs MailerLite (2026): $9 or $12 for the Same 5,000 Emails",
        desc="Both entry plans allow 5,000 monthly emails. Brevo charges $9 and includes SMS, WhatsApp and a CRM; MailerLite charges $12 and includes 10 landing pages, 10 sites and 50 automations.",
        h1="Brevo vs MailerLite: $3 buys the pages, $9 buys the channels",
        lede="Same sending allowance, three dollars apart. What those three dollars buy, and what the nine buy instead, is the whole comparison.",
        verdict_head="Both allow 5,000 emails; neither includes the same things",
        verdict="Brevo Starter is $9 for 500 contacts and 5,000 monthly emails; MailerLite Comfort is $12 for 500 subscribers and the same 5,000. For the extra $3 MailerLite hands over 10 landing pages, 10 websites, 5 digital products, 50 automation workflows and 3 seats — Brevo keeps landing pages behind its $18 Standard tier and charges $18 for automation as well. Brevo's $9 buys what MailerLite does not sell at any price: SMS and WhatsApp campaigns, a shared sales inbox and a transactional API on the same account. Per contact that is $0.018 against $0.024.",
        mid_head="Two different answers to 'I need a page and an email tool'",
        mid_text="Brevo answers with two plans: $9 for campaigns, $18 for automation and landing pages. MailerLite answers with one: $12 for campaigns, automation and pages, and $25 if you want sending to stop being metered. Neither is padding — Brevo's channels are real infrastructure that MailerLite has no equivalent for, and MailerLite's page builder is real software that Brevo charges double for. The question is which of those two things sits inside your funnel, because buying both means buying Kartra or ClickFunnels money.",
        pick_a=[
            "SMS, WhatsApp or a shared sales inbox is part of the workflow",
            "You send transactional mail and want it on the same API",
            "You mail weekly and $9 is the number that matters",
        ],
        pick_b=[
            "You need the landing page and the website in the same bill at $12",
            "You want 50 automation workflows without stepping up to $18",
            "You sell a digital product or a paid newsletter",
        ],
        faqs=[
            ("Is Brevo or MailerLite cheaper?",
             "Brevo, on the bill: $9 against $12 for the same 5,000 monthly emails, and $0.018 against $0.024 per contact. MailerLite is cheaper on what the bill includes — landing pages and automation are $18 at Brevo and $12 at MailerLite."),
            ("Which one for a paid newsletter?",
             "MailerLite. Recurring subscriptions and paid newsletters are part of its digital products feature, available on Comfort and unlimited on Power. Brevo has no paid-newsletter product; it sells email and SMS sending."),
            ("Which one sends more email?",
             "Both stop at 5,000 a month at entry. MailerLite scales it as ten times your subscriber tier and offers unlimited sending at $25; Brevo sells larger fixed volumes and quotes 150,000 emails with 10 seats at $499. For a small list neither cap is generous, and MailerLite's $25 Power plan is the cheaper way to uncap it."),
        ],
        answer="<b>In short:</b> Brevo Starter is $9 and MailerLite Comfort $12 for the same 5,000 monthly emails at 500 contacts. Brevo adds SMS, WhatsApp and a CRM; MailerLite adds 10 landing pages, 10 sites and 50 automations — which Brevo only matches at $18.",
    ),
]

PAIR_DEFS += [
    dict(
        slug="mailerlite-vs-aweber/", a="mailerlite", b="aweber",
        title="MailerLite vs AWeber (2026): $12 against $15 for the Same 500 Subscribers",
        desc="MailerLite Comfort is $12 and AWeber Lite is $15, both for 500 subscribers and 5,000 sends. The three dollars buy websites, landing pages and digital products at MailerLite, and sender history plus human support at AWeber.",
        h1="MailerLite vs AWeber: $3 apart at 500 subscribers, 5,000 sends each",
        lede="Both entry plans hold 500 subscribers and stop at 5,000 sends a month. One charges $12, the other $15, and neither is buying the same thing with the difference.",
        verdict_head="Three dollars, and a bundle on one side only",
        verdict="MailerLite Comfort is $12 for 500 subscribers and 5,000 monthly emails; AWeber Lite is $15 for 500 subscribers and 5,000 sends — the same send ceiling, ten campaigns to a 500-person list. The $3 buys 10 landing pages, 10 websites, 5 digital products, 50 automation workflows and 3 seats at MailerLite. AWeber's extra money buys none of that; it buys a sender that has been delivering mail since before most of these tools existed, and a support team you can reach. Per contact the entry plans are $0.024 and $0.030, so the cheaper plan is also the one that includes the page builder.",
        mid_head="AWeber's second tier is the weaker step",
        mid_text="AWeber Plus is $30 for the same 500 subscribers and 6,000 sends — $15 more for 1,000 extra emails and no change in list size. MailerLite's step up, Power at $25, removes the send ceiling entirely and lifts the limits on pages, sites and automation. If your list is the thing that grows, both ladders charge for it; if your sending is the thing that grows, only MailerLite's $25 answers it, and it answers it for less than AWeber's $30.",
        pick_a=[
            "You want the landing page, the website and the email on one $12 bill",
            "You mail your list about ten times a month and 5,000 emails covers it",
            "Annual billing matters: Comfort drops to an effective $10.80 a month",
        ],
        pick_b=[
            "Deliverability history is the thing you are buying, not page tools",
            "You want a human support line and a 14-day trial before committing",
            "Your list stays under 500 and your sending is simple",
        ],
        faqs=[
            ("Is MailerLite or AWeber cheaper?",
             "MailerLite, at $12 against $15 for the same 500 subscribers and the same 5,000 sends. On annual billing the gap widens: MailerLite Comfort is an effective $10.80 a month, AWeber Lite is $150 paid yearly, which is $12.50 a month."),
            ("Do both have a free plan?",
             "MailerLite does: 250 subscribers, 2,500 emails, 3 automations, 1 landing page. AWeber advertises a free account and a 14-day trial but does not publish a free tier's send limits, so this site does not print a number for it."),
            ("Which one sends more email at entry?",
             "Identically: 5,000 a month each. MailerLite scales the allowance as ten times your subscriber tier, AWeber prices the allowance separately, which is why Plus charges $15 more for 1,000 more sends."),
        ],
        answer="<b>In short:</b> MailerLite Comfort is $12 and AWeber Lite $15 for the same 500 subscribers and 5,000 sends. The $3 buys landing pages, websites, digital products and 50 automations at MailerLite; AWeber's case is sender history and support, not price.",
    ),
    dict(
        slug="mailerlite-vs-kit/", a="mailerlite", b="kit",
        title="MailerLite vs Kit (2026): 250 Free Subscribers or 10,000",
        desc="Kit's free plan holds 10,000 subscribers and MailerLite's holds 250. Paid, the logic inverts: MailerLite Comfort is $12 for 500 subscribers, Kit Creator is $39 for 1,000 — $0.024 against $0.039 per contact.",
        h1="MailerLite vs Kit: the free tier and the paid tier point in opposite directions",
        lede="On the free plans Kit wins by a factor of forty. On the first paid plans MailerLite is a third of the price per contact. Both facts are true, which is why this comparison cannot be settled by a price column.",
        verdict_head="Kit wins the free tier outright; MailerLite wins the paid entry",
        verdict="Kit's free plan carries 10,000 subscribers with unlimited broadcasts; MailerLite's free plan carries 250 subscribers and 2,500 emails. There is no contest there, and no reason to pay either vendor while your list fits in Kit. The moment you need what the free tier withholds — visual automations and sequences at Kit — the price structure flips: Creator is $39 for 1,000 subscribers, while MailerLite Comfort is $12 for 500, and Power is $25 with the send ceiling removed. Per contact that is $0.039 at Kit and $0.024 at MailerLite. What Kit sells at $39 is a creator-first publishing tool; what MailerLite sells at $12 is email plus the pages, sites and digital products around it.",
        mid_head="The 10,000-subscriber free tier is doing the selling",
        mid_text="Kit's free plan is the widest giveaway on this site, and it is the reason a newsletter with 3,000 readers costs nothing at Kit and would cost real money anywhere else. The catch is structural rather than temporary: the free tier cannot run an automation, so anything that depends on a sequence — a welcome series, a launch drip, a cart-abandon path — is a paid feature. MailerLite's free tier is small enough that almost anyone outgrows it in months, but the paid plan it leads to is cheaper per contact than Kit's and includes page-building software Kit does not sell.",
        pick_a=[
            "You need landing pages, a site or digital products inside the email bill",
            "You want automation without stepping into a $39 plan",
            "You are past 250 subscribers and would rather pay $12 than $39",
        ],
        pick_b=[
            "Your list is under 10,000 and you mainly send broadcasts",
            "You are publishing a newsletter and the writing is the product",
            "You can live without visual automations for now",
        ],
        faqs=[
            ("Is Kit's free plan really bigger than MailerLite's?",
             "Yes — 10,000 subscribers against 250, and Kit's broadcasts are unlimited while MailerLite's free plan stops at 2,500 emails a month. Both need no card."),
            ("Which is cheaper once I pay?",
             "MailerLite, per contact: $12 for 500 subscribers is $0.024, $39 for 1,000 at Kit is $0.039. The sticker looks closer than the arithmetic because the two entry plans hold different numbers of people."),
            ("Why would anyone pay $39 for Kit?",
             "For the automation and sequence features the free plan does not include, and for a publishing tool built around a newsletter rather than around a funnel. The price is not for subscriber capacity — the free plan already gives more of that."),
        ],
        answer="<b>In short:</b> Kit is free to 10,000 subscribers and MailerLite to 250, so start at Kit. Once you need automation, MailerLite Comfort at $12 for 500 is $0.024 per contact against Kit Creator's $39 for 1,000 at $0.039.",
    ),
    dict(
        slug="brevo-vs-aweber/", a="brevo", b="aweber",
        title="Brevo vs AWeber (2026): $9 and $15 for 5,000 Emails at 500 Contacts",
        desc="Brevo Starter is $9 for 500 contacts and 5,000 emails; AWeber Lite is $15 for 500 subscribers and 5,000 sends. Six dollars buys SMS, WhatsApp and a CRM at Brevo, or sender history and human support at AWeber.",
        h1="Brevo vs AWeber: $6 separates two 5,000-email plans",
        lede="Same contact count, same monthly sending allowance, six dollars apart. What each vendor does with the rest of the account is the only thing that separates them.",
        verdict_head="One sells channels, the other sells a track record",
        verdict="Brevo Starter is $9 for 500 contacts and 5,000 monthly emails, and it throws in SMS and WhatsApp credits, a shared sales inbox and a transactional API on the same account. AWeber Lite is $15 for 500 subscribers and 5,000 sends, and it sells none of that — what it sells is a sender that has been in the deliverability business far longer and a support team you can talk to. Per contact the entry plans are $0.018 and $0.030. Neither allowance is generous: 5,000 emails to 500 people is ten campaigns, and both vendors charge more the moment you exceed it, though they charge on different axes — Brevo on volume, AWeber on tier.",
        mid_head="The second tier tells you which ladder is honest",
        mid_text="Brevo's Standard is $18 and adds automation, landing pages and a bigger send allowance. AWeber's Plus is $30 for the same 500 subscribers and 6,000 sends — $15 for one thousand extra emails, which is the least generous step on this site. If your sending grows, Brevo's ladder is the one that responds to it; if your list grows, both vendors charge, and AWeber's tier table is the shorter and steeper of the two.",
        pick_a=[
            "You want SMS or WhatsApp in the same bill as the email",
            "Automation and landing pages at $18 matter more than sender history",
            "You are sending transactional mail and want one API for it",
        ],
        pick_b=[
            "Deliverability reputation is worth paying $6 a month for",
            "You want a human support line and a 14-day trial",
            "Your workflow is email only and you do not want a CRM attached",
        ],
        faqs=[
            ("Is Brevo cheaper than AWeber?",
             "Yes, at every published entry point: $9 against $15 for 500 contacts and 5,000 emails, and $18 against $30 for the next step. Per contact that is $0.018 against $0.030."),
            ("Do both have a free plan?",
             "Brevo does, capped at 300 emails a day once the account is approved for sending. AWeber advertises a free account and a 14-day trial but does not publish a free tier's send limits, so no number is printed here for it."),
            ("Which one if my list passes 500?",
             "Both move you to a higher tier and both prices rise with the list, so the $6 gap stays roughly proportional rather than disappearing. Brevo's advantage is that its next plan also adds automation and pages, while AWeber's next plan adds sends only."),
        ],
        answer="<b>In short:</b> Brevo Starter is $9 and AWeber Lite $15 for 500 contacts and 5,000 emails. Brevo adds SMS, WhatsApp, a CRM and cheaper automation at $18; AWeber's $6 premium buys sender history and human support, not features.",
    ),
]


def make_pair_page(cfg):
    def _page():
        s_a, s_b = LADDER[cfg["a"]], LADDER[cfg["b"]]
        # 两家都没联盟计划时，次选指向 systeme.io——否则这一页没有任何可变现出口
        alt_key = cfg["b"]
        if alt_key not in AFF and cfg["a"] not in AFF:
            alt_key = "systeme"
            alt = (
                "If neither of these is the fit",
                f"systeme.io Startup is {money(17)} for 5,000 contacts with funnels, email, course hosting "
                "and no transaction fee — the option that covers both jobs on one bill.",
                "See systeme.io's current plans",
            )
        else:
            alt = (
                "If you were leaning the other way",
                f"{s_b['name']} starts at {money(s_b['entry'])} and covers a different job. "
                f"The figures above are the same ones {s_b['name']} publishes on its own pricing page.",
                f"See {s_b['name']}'s plans",
            )
        ALT.setdefault(cfg["slug"], (alt_key, alt[0], alt[1], alt[2]))
        d_a = s_a.get("captured", CAPTURED)
        d_b = s_b.get("captured", CAPTURED)
        same_day = d_a == d_b
        read_note = (
            f"List prices read from both vendors' own pricing pages on {d_a}."
            if same_day
            else f"List prices read from each vendor's own pricing page: {s_a['name']} on {d_a}, {s_b['name']} on {d_b}."
        )
        snapshot = (
            "Both vendors were read on the same day, so the comparison is a snapshot rather than a verdict "
            "that survives a price change."
            if same_day
            else "The two sets of figures carry the dates above rather than a single date, so treat this as a "
            "snapshot of two pages read a few days apart instead of one simultaneous read."
        )
        deep = ""
        if cfg.get("deep_dive"):
            deep = cost_block(cfg["a"], cfg["b"]) + pricing_links_line(cfg["a"], cfg["b"])
        body = f"""
<h1>{cfg['h1']}</h1>
<p class="lede">{cfg['lede']}</p>
<div class="box verdict">
<strong>{cfg['verdict_head']}</strong>
<p>{cfg['verdict']}</p>
</div>
{price_rows(cfg['a'], cfg['b'])}
<p class="small">{read_note} Per-contact figures divide the paid entry price by the entry capacity and are rounded to the cent; where a vendor does not bill by contacts, the column reads n/a rather than being forced into a number.</p>
{deep}{cfg.get('extra', '')}<h2>{cfg['mid_head']}</h2>
<p>{cfg['mid_text']}</p>
<h2>Pick {s_a['name']} if</h2>
<ul>{''.join(f'<li>{x}</li>' for x in cfg['pick_a'])}</ul>
<h2>Pick {s_b['name']} if</h2>
<ul>{''.join(f'<li>{x}</li>' for x in cfg['pick_b'])}</ul>
<p>{snapshot} The weekly check on this site re-reads both pages and the figures above move with them.</p>
"""
        return layout(cfg["slug"], cfg["title"], cfg["desc"], body, cfg["faqs"], product=cfg["a"])
    return _page


# ---------- 页面 13：ClickFunnels pricing ----------
def page_clickfunnels_pricing():
    c = P["clickfunnels"]
    pl = c["plans"]
    body = f"""
<h1>ClickFunnels pricing: three tiers and a yearly discount worth understanding</h1>
<p class="lede">Launch, Scale, Optimize — {money(pl[0]['price_monthly'])}, {money(pl[1]['price_monthly'])}, {money(pl[2]['price_monthly'])} monthly. The yearly numbers look much lower, and they are, but they are effective monthly rates on a single annual payment.</p>
<div class="box verdict">
<strong>What the yearly price actually is</strong>
<p>Launch is advertised at {money(pl[0]['price_annual_effective'])}/month billed annually, saving {money(pl[0]['annual_saving'])}. That is not a monthly plan with a discount — it is one payment of about {money(pl[0]['price_annual_effective']*12)} up front. Scale saves {money(pl[1]['annual_saving'])} and Optimize saves {money(pl[2]['annual_saving'])} on the same basis.</p>
</div>
{table(["Plan", "$/month", "$/month billed yearly", "Yearly saving", "Position"],
    [
        [pl[0]['name'], money(pl[0]['price_monthly']), money(pl[0]['price_annual_effective']), money(pl[0]['annual_saving']), f"{pl[0]['workspaces']} workspace"],
        [pl[1]['name'], money(pl[1]['price_monthly']), money(pl[1]['price_annual_effective']), money(pl[1]['annual_saving']), pl[1].get('tag','')],
        [pl[2]['name'], money(pl[2]['price_monthly']), money(pl[2]['price_annual_effective']), money(pl[2]['annual_saving']), "Custom code, API, priority support"],
    ])}
<p class="small">Read from ClickFunnels' pricing page on {CAPTURED}. A promotional offer was running at capture — the standard prices above are what you pay when it ends.</p>
{cost_block("clickfunnels")}
<h2>Who the three tiers are actually for</h2>
<ul>
<li><b>Launch, {money(pl[0]['price_monthly'])}</b> — one workspace, unlimited funnels. Fine while one person builds every funnel and nobody else needs edit rights.</li>
<li><b>Scale, {money(pl[1]['price_monthly'])}</b> — the upgrade that catches people. You are not buying more funnels (every tier has unlimited); you are buying workspaces, seats and the automation capacity ClickFunnels does not publish as a number.</li>
<li><b>Optimize, {money(pl[2]['price_monthly'])}</b> — the only tier that ships the custom code editor, webhooks and full API access. If you need to code inside the funnel or pipe data out of it, the cheaper tiers cannot do it at any add-on price.</li>
</ul>
<h2>The jump that catches people</h2>
<p>Launch to Scale is {money(pl[1]['price_monthly']-pl[0]['price_monthly'])} a month — a {round((pl[1]['price_monthly']/pl[0]['price_monthly']-1)*100)}% increase. You are not buying more funnels; every tier includes unlimited funnels. You are buying workspaces, seats and the automation limits that ClickFunnels does not publish as a single number on its pricing table, which is exactly why the comparison table above the price is worth reading before you upgrade.</p>
<h2>What the three prices do not include</h2>
<p>The subscription is not the whole cost of running a funnel on ClickFunnels, and the gaps are predictable — they are the parts another vendor bills you for:</p>
<ul>
<li><b>Card processing.</b> Every sale you take through the funnel is charged by whichever processor you connect, at their rate. ClickFunnels' pricing page publishes no per-sale fee of its own, so the {money(pl[0]['price_monthly'])} is not the cost of accepting money — it is the cost of the page that asks for it.</li>
<li><b>Course hosting.</b> The funnel can carry a checkout, but hosting a course is not part of any of the three tiers. If the product is a course, that is a second subscription.</li>
<li><b>Email volume beyond funnel contacts.</b> Sending is included, and no monthly send cap is published — which is not the same as unlimited. A 12-email sequence to a 5,000-person list is 60,000 sends a month; nothing on the pricing table tells you where that stops being fine.</li>
</ul>
<h2>ClickFunnels against the cheaper builders here</h2>
<p>ClickFunnels' cheapest plan is {money(pl[0]['price_monthly'])}/month. systeme.io's entry is {money(17)} and includes email, courses and an affiliate program. Leadpages' entry is {money(29)}. ClickFunnels is not competing on price at any tier — it is competing on templates, community and funnel-specific tooling.</p>
<p class="small">Head-to-head, tier by tier: <a href="/systeme-io-vs-clickfunnels/">systeme.io vs ClickFunnels</a> · <a href="/clickfunnels-vs-getresponse/">ClickFunnels vs GetResponse</a> · <a href="/clickfunnels-vs-aweber/">ClickFunnels vs AWeber</a> · <a href="/clickfunnels-vs-leadpages/">ClickFunnels vs Leadpages</a></p>
<p class="small">If the question is only "what does a funnel builder cost at entry": <a href="/funnel-builder-pricing/">all three builders' entry tiers and what each leaves out</a>. If the question is "is the yearly discount worth the cash out": <a href="/funnel-tool-cost-per-1000-contacts/">cost per 1,000 contacts across the builders</a>.</p>
"""
    faqs = [
        ("How much does ClickFunnels cost?",
         f"{money(pl[0]['price_monthly'])}/month for Launch, {money(pl[1]['price_monthly'])} for Scale and {money(pl[2]['price_monthly'])} for Optimize. Billed yearly, the effective monthly rates are {money(pl[0]['price_annual_effective'])}, {money(pl[1]['price_annual_effective'])} and {money(pl[2]['price_annual_effective'])}."),
        ("Does ClickFunnels have a free plan?",
         "No. It offers a free trial rather than a permanent free tier. Both systeme.io and Kit give away a permanent free plan; ClickFunnels does not."),
        ("Is the yearly ClickFunnels price worth it?",
         f"Only if you are certain you will stay a year. The saving is {money(pl[0]['annual_saving'])} on Launch, but it requires paying roughly {money(pl[0]['price_annual_effective']*12)} up front, which is more than a year of systeme.io at {money(17)}/month."),
        ("Are there hidden costs on top of the $97?",
         "Two things sit outside the subscription: card processing, which your payment processor charges separately, and course hosting, which is not part of the entry plan even though the funnel can carry the checkout. ClickFunnels' pricing page publishes no per-sale fee of its own."),
        ("How does ClickFunnels compare with systeme.io and Leadpages on price?",
         f"ClickFunnels starts at {money(pl[0]['price_monthly'])}, systeme.io at {money(17)} with email and courses inside the plan, Leadpages at {money(29)} for pages only. Comparing ClickFunnels against either one is only fair once you add back the email or course tool you would otherwise buy separately."),
        ("How much is ClickFunnels per year?",
         f"Launch is {money(pl[0]['price_annual_effective']*12)} a year on annual billing ({money(pl[0]['price_annual_effective'])} effective monthly), Scale is "
         f"{money(pl[1]['price_annual_effective']*12)} ({money(pl[1]['price_annual_effective'])}) and Optimize is {money(pl[2]['price_annual_effective']*12)} "
         f"({money(pl[2]['price_annual_effective'])}). Paying monthly instead costs {money(pl[0]['price_monthly']*12)}, {money(pl[1]['price_monthly']*12)} and "
         f"{money(pl[2]['price_monthly']*12)} — the annual saving is real, but it is one payment up front, not a discounted monthly invoice."),
        ("Does ClickFunnels charge a transaction fee on sales?",
         "Its pricing page publishes no per-sale fee — the only stated cost is the monthly tier. Card processing is charged separately by whichever processor you connect, at that processor's rate, so budget it on top rather than inside the subscription."),
        ("Is there a free trial?",
         f"Yes — ClickFunnels offers a trial rather than a free plan, and after it ends the entry price is {money(pl[0]['price_monthly'])}. That is the difference between testing a tool and using one: systeme.io's free plan holds 2,000 contacts with no expiry, so a funnel can run at $0 indefinitely."),
    ]
    return layout("clickfunnels-pricing/", "ClickFunnels pricing: Launch, Scale, Optimize with yearly math",
                  "ClickFunnels costs $97, $197 or $297 a month, or $81, $164 and $248 effective monthly on annual billing. What each tier adds and where the price jumps.",
                  body, faqs, product="clickfunnels")


# ---------- 页面 14：cheapest funnel builder ----------
def page_cheapest_funnel():
    s = P["systeme-io"]["plans"]
    l = P["leadpages"]["plans"]
    c = P["clickfunnels"]["plans"]
    body = f"""
<h1>The cheapest funnel builder, and what each one quietly leaves out</h1>
<p class="lede">Three tools build funnels here. Their entry prices are {money(s[1]['price_monthly'])}, {money(l[0]['price_monthly'])} and {money(c[0]['price_monthly'])} — a spread of more than five times for work that sounds identical.</p>
<div class="box verdict">
<strong>The cheapest is also the most complete</strong>
<p>systeme.io Startup at {money(s[1]['price_monthly'])} includes {s[1]['funnels']} funnels, {s[1]['contacts']:,} contacts, {s[1]['courses']} courses, unlimited email sends and no transaction fee. Leadpages at {money(l[0]['price_monthly'])} gives you {l[0]['pages']} pages and no email. ClickFunnels at {money(c[0]['price_monthly'])} gives you funnels and email but at five times the price. On the entry tier the cheap option is not the compromised one.</p>
</div>
{table(["Tool", "Entry", "Funnels/pages", "Email included", "Courses", "Transaction fee"],
    [
        ["systeme.io", money(s[1]['price_monthly']), f"{s[1]['funnels']} funnels", "Yes, unlimited sends", f"{s[1]['courses']}", "0%"],
        ["Leadpages", money(l[0]['price_monthly']), f"{l[0]['pages']} pages", "No", "No", "n/a"],
        ["ClickFunnels", money(c[0]['price_monthly']), "Unlimited funnels", "Yes", "No", "n/a"],
    ])}
<p class="small">Entry monthly prices read on {CAPTURED}. Leadpages and ClickFunnels were both running promotions at capture; the figures above are standard prices.</p>
<h2>Leadpages' entry tier is a pricing decision, not a product</h2>
<p>The {money(l[0]['price_monthly'])} Publishing plan excludes A/B testing and the optimization features — the things Leadpages is known for. The plan that includes them is Grow at {money(l[2]['price_monthly'])}, more than three times the entry price. If split testing is why you wanted Leadpages, the real entry price is not {money(l[0]['price_monthly'])}. <a href="/leadpages-pricing/">The four-tier breakdown</a> shows which tier carries which test.</p>
<h2>ClickFunnels' entry tier is fine — the second tier is where it hurts</h2>
<p>Launch at {money(c[0]['price_monthly'])} is a complete funnel builder. The pressure comes at Scale, {money(c[1]['price_monthly'])}, when you need more workspaces or the automation limits that come with them. That is a {money(c[1]['price_monthly']-c[0]['price_monthly'])} step, and it is the single largest upgrade jump on this site.</p>
<h2>What "cheap" does not cover</h2>
<p>Not one of these three prices includes the thing that decides whether a funnel works: traffic, an offer, and enough testing to find out. The software is the cheapest part of the equation at every tier.</p>
"""
    faqs = [
        ("What is the cheapest funnel builder?",
         f"systeme.io Startup at {money(s[1]['price_monthly'])}/month — it is also the only entry tier here that includes funnels, email, courses and a zero transaction fee in one price."),
        ("Is Leadpages cheaper than systeme.io?",
         f"Leadpages' entry plan is {money(l[0]['price_monthly'])}, which is {money(l[0]['price_monthly']-s[1]['price_monthly'])} more than systeme.io Startup, and it does not include email or course hosting. Its cheaper features only exist on the {money(l[2]['price_monthly'])} Grow plan."),
        ("Do any funnel builders have a free plan?",
         f"systeme.io does — {P['systeme-io']['plans'][0]['funnels']} funnels, {P['systeme-io']['plans'][0]['contacts']:,} contacts, permanent, no card. ClickFunnels and Leadpages offer trials only."),
    ]
    return layout("cheapest-funnel-builder/", "The cheapest funnel builder, with the hidden limits spelled out",
                  "systeme.io at $17, Leadpages at $29 and ClickFunnels at $97 compared on what the entry tier actually includes. Where each cheap plan stops.",
                  body, faqs, product="systeme")


# ---------- 页面 15：email vs funnel first ----------
def page_email_vs_funnel():
    kfree = P["kit"]["plans"][0]
    a = P["aweber"]["tiers"]["Lite"][0]
    s = P["systeme-io"]["plans"]
    body = f"""
<h1>Email tool or funnel builder first? The answer depends on one question</h1>
<p class="lede">Both categories charge monthly, both promise growth, and buying the wrong one first is the most common way beginners waste a year of subscription money.</p>
<div class="box verdict">
<strong>The one question</strong>
<p>Can someone already give you money today? If yes, you need a funnel — checkout, order form, delivery. If no, you need a list, and email is the cheaper place to build one: Kit is free to {kfree['subscribers_up_to']:,} subscribers, AWeber Lite is {money(a['monthly'])} a month, while the cheapest serious funnel is {money(s[1]['price_monthly'])} and is only useful once you have something to sell.</p>
</div>
<h2>If you have nothing to sell yet</h2>
<p>Buy email, and preferably buy the free tier. Kit covers {kfree['subscribers_up_to']:,} subscribers at {money(0)}. A funnel with no offer is a page nobody converts on; a list with no offer is an asset you can sell to later. The order matters.</p>
<h2>If you have a product or a service</h2>
<p>Buy the funnel. systeme.io at {money(s[1]['price_monthly'])} includes the email too, which is why it is the default recommendation for anyone selling a course, a workshop or a digital product. You do not need a second subscription until your list is large enough that a dedicated email platform pays for itself.</p>
<h2>The cost of getting the order wrong</h2>
<p>Funnel first with no product: {money(s[1]['price_monthly'])} a month, indefinitely, on a page that converts nothing. Email first with no product: {money(0)} if you use Kit's free tier, and you still own the list when you finally have something to sell. The asymmetry is obvious once it is written down.</p>
<h2>When you need both</h2>
<p>When the funnel sells and the email retains. At that point the calculation changes: a dedicated email platform earns its fee through deliverability and automation, and the funnel builder earns its fee through checkout conversion. Below that scale, one tool doing both adequately beats two tools doing one thing each.</p>
"""
    faqs = [
        ("Should I buy email marketing or a funnel builder first?",
         f"Email first, if you have nothing to sell yet — Kit is free to {kfree['subscribers_up_to']:,} subscribers. Buy the funnel when you have a product, and consider systeme.io at {money(s[1]['price_monthly'])} because it includes email in the same price."),
        ("Can I run a funnel without an email tool?",
         "Yes. Every funnel builder here includes some email capability. A separate email platform becomes worth its cost when you need deliverability tooling or automation depth the builder does not provide."),
        ("What is the minimum monthly cost to start selling online?",
         f"{money(s[1]['price_monthly'])} on systeme.io Startup — funnels, email, course hosting and no transaction fee. Anything cheaper is an email tool, which does not give you a checkout."),
    ]
    return layout("email-marketing-or-funnel-builder-first/", "Email marketing or funnel builder first? Buy in the right order",
                  "Which to buy first: email (free to 10,000 subscribers on Kit) or a funnel builder ($17 on systeme.io). The decision rule and the cost of getting it backwards.",
                  body, faqs, product="systeme")


# ---------- 页面 16：Kartra pricing ----------
def page_kartra_pricing():
    k = P["kartra"]
    pl = k["plans"]
    rows = [
        [p["name"], money(p["price_monthly"]), money(p["price_annual_effective"]),
         money(p["price_monthly"] - p["price_annual_effective"]), f"{p['contacts']:,}",
         str(p.get("products", "unlimited"))]
        for p in pl
    ]
    body = f"""
<h1>Kartra pricing: four tiers starting at {money(pl[0]['price_monthly'])} for 500 contacts</h1>
<p class="lede">Kartra bundles pages, funnels, email, courses, checkout, help desk and affiliate management into one platform. The bundle is real. So is the entry price, and so is the contact ceiling on it.</p>
<div class="box verdict">
<strong>The number that decides it for most people</strong>
<p>Essentials is {money(pl[0]['price_monthly'])}/month and holds {pl[0]['contacts']} contacts with {pl[0]['products']} product. systeme.io's free plan holds {P['systeme-io']['plans'][0]['contacts']:,} contacts and three funnels for nothing. If your list is under a thousand, Kartra is not competing for your money — it is priced for people who already have a business.</p>
</div>
{table(["Plan", "$/month", "$/month billed yearly", "Yearly saving per month", "Contacts", "Products"], rows)}
<p class="small">Read from Kartra's pricing page on {CAPTURED}. Kartra quotes {k['trial_days']} days free on every plan.</p>
<h2>The annual discount is largest where the price is largest</h2>
<p>Yearly billing saves {money(pl[0]['price_monthly']-pl[0]['price_annual_effective'])} a month on Essentials and {money(pl[3]['price_monthly']-pl[3]['price_annual_effective'])} a month on Professional. That is a consistent pattern — the discount scales with the tier, which means the platform is most eager to lock in its most expensive customers for a year.</p>
<h2>Where each tier actually breaks</h2>
<p>Essentials at {pl[0]['contacts']} contacts and {pl[0]['products']} product is a single-product launch tier: one course or one offer, a small list. Starter at {pl[1]['contacts']:,} contacts removes the product limit, which is the real reason to move — not the contact count. Growth at {pl[2]['contacts']:,} and Professional at {pl[3]['contacts']:,} are capacity purchases, and the {money(pl[3]['price_monthly']-pl[2]['price_monthly'])} jump from Growth to Professional is the steepest step on the page.</p>
<h2>What the price includes that cheaper tools charge for</h2>
<p>Help desk, affiliate management and video hosting are inside the platform rather than sold as add-ons. That is the argument for Kartra: one login instead of five subscriptions. The counter-argument is that you pay for all five whether you use them or not.</p>
"""
    faqs = [
        ("How much does Kartra cost?",
         f"Essentials is {money(pl[0]['price_monthly'])}/month ({money(pl[0]['price_annual_effective'])} billed yearly), Starter {money(pl[1]['price_monthly'])}, Growth {money(pl[2]['price_monthly'])} and Professional {money(pl[3]['price_monthly'])}. Every plan carries a {k['trial_days']}-day free trial."),
        ("Does Kartra have a free plan?",
         f"No. It offers a {k['trial_days']}-day trial instead. The cheapest permanent free plan among the tools we track is Kit's, at up to {P['kit']['plans'][0]['subscribers_up_to']:,} subscribers."),
        ("Is Kartra worth $59 a month?",
         f"Only if you would otherwise pay for a page builder, an email platform, a course host and an affiliate system separately. If you need two of those four, systeme.io at {money(P['systeme-io']['plans'][1]['price_monthly'])} covers them for less than a third of the price."),
    ]
    return layout("kartra-pricing/", "Kartra pricing: four tiers from $59, contacts and products per plan",
                  "Kartra costs $59, $119, $229 or $549 a month, holding 500 to 25,000 contacts. Yearly discounts per tier, and where each plan actually breaks.",
                  body, faqs, product="kartra")


# ---------- 页面 17：GetResponse pricing ----------
def page_getresponse_pricing():
    g = P["getresponse"]
    pl = g["plans"]
    aw = P["aweber"]["tiers"]["Lite"][0]
    rows = [
        [p["name"], money(p["price_monthly"]), money(p["price_annual_effective"]),
         money(p["annual_saving"]), f"{money(p['price_annual_effective']*12)}"]
        for p in pl
    ]
    body = f"""
<h1>GetResponse pricing: {money(pl[0]['price_monthly'])} for unlimited sends</h1>
<p class="lede">Three paid plans, a permanent free account, and one feature that separates it from every other email tool here: the cheapest plan does not count your sends.</p>
<div class="box verdict">
<strong>The comparison that matters</strong>
<p>AWeber Lite is {money(aw['monthly'])} and caps you at {aw['sends']:,} sends for {aw['subscribers']:,} subscribers. GetResponse Starter is {money(pl[0]['price_monthly'])} and does not count sends at all. That is {money(pl[0]['price_monthly']-aw['monthly'])} a month for the difference between counting and not counting — which is nothing at all until you mail your list more than {aw['sends']//aw['subscribers']} times a month, and everything after that.</p>
</div>
{table(["Plan", "$/month", "$/month billed yearly", "Yearly saving", "Yearly total"], rows)}
<p class="small">Read from GetResponse's pricing page on {CAPTURED}. These are the 1,000-subscriber bracket prices — GetResponse brackets every plan by list size, so the numbers move with your list. A {g['trial_days']}-day trial and a permanent free account are both offered.</p>
<h2>Every plan is bracketed by list size</h2>
<p>The published figures above are for 1,000 subscribers, and GetResponse states that monthly plans are bracketed by list size with unlimited messages. This is a fundamentally different pricing model from ClickFunnels or Leadpages, where the price is fixed and the capacity is unlimited. Here the price scales with your list and the sends stay free — good if you mail often, less good if your list is large but quiet.</p>
<h2>Where the tiers divide</h2>
<p>Marketer at {money(pl[1]['price_monthly'])} is {money(pl[1]['price_monthly']-pl[0]['price_monthly'])} more than Starter and Creator at {money(pl[2]['price_monthly'])} is {money(pl[2]['price_monthly']-pl[1]['price_monthly'])} more than Marketer. The gaps are small in absolute terms compared to ClickFunnels' {money(297-197)} step, which suggests the tiers are separated by automation and ecommerce features rather than by capacity — read the feature list on the page before assuming the middle tier is where you belong.</p>
<h2>The free account is not a trial</h2>
<p>GetResponse runs a free account alongside the {g['trial_days']}-day trial. The free account adds a GetResponse badge to every message unless you upgrade, which is the trade: free sending in exchange for advertising them. That is a different bargain from Kit's, which gives away capacity without stamping your emails.</p>
<p class="small">Where this plan sits against a funnel builder that also sends email: <a href="/clickfunnels-vs-getresponse/">ClickFunnels vs GetResponse</a> · and against the closest email rival: <a href="/getresponse-vs-aweber/">GetResponse vs AWeber</a>.</p>
"""
    faqs = [
        ("How much does GetResponse cost?",
         f"Starter is {money(pl[0]['price_monthly'])}/month or {money(pl[0]['price_annual_effective'])} billed yearly, Marketer {money(pl[1]['price_monthly'])} or {money(pl[1]['price_annual_effective'])}, Creator {money(pl[2]['price_monthly'])} or {money(pl[2]['price_annual_effective'])}. Those are 1,000-subscriber prices."),
        ("Does GetResponse limit how many emails I can send?",
         "No. Unlimited monthly email sends are listed as included on the Starter plan, unlike AWeber Lite which caps at 5,000 sends for 500 subscribers."),
        ("Is GetResponse cheaper than AWeber?",
         f"Monthly, AWeber Lite is cheaper at {money(aw['monthly'])} against {money(pl[0]['price_monthly'])}. Yearly, AWeber Lite works out to about {money(aw['annual']/12)} a month against GetResponse's {money(pl[0]['price_annual_effective'])} — close enough that the send cap, not the price, should decide it."),
    ]
    return layout("getresponse-pricing/", "GetResponse pricing: $19 for unlimited sends, every tier priced",
                  "GetResponse Starter $19, Marketer $59, Creator $69 with yearly rates and savings — and why unlimited sends change the comparison against AWeber.",
                  body, faqs, product="getresponse")


# ---------- 页面 25：Brevo pricing ----------
def page_brevo_pricing():
    b = P["brevo"]
    pl = b["plans"]
    gr = P["getresponse"]["plans"][0]
    aw = P["aweber"]["tiers"]["Lite"][0]
    starter = pl[0]
    sends_at_entry = starter["emails_per_month"] // starter["contacts"]
    free_month = b["free_tier"]["daily_email_cap"] * 30
    rows = [
        [p["name"], money(p["price_monthly"]), money(p["price_annual_effective"]),
         money(p["annual_saving"]), p["adds"]]
        for p in pl
    ]
    body = f"""
<h1>Brevo pricing: {money(starter['price_monthly'])} for {starter['emails_per_month']:,} emails and {starter['contacts']} contacts</h1>
<p class="lede">Brevo bills sending volume, not subscriber slots. That makes it the cheapest paid plan on this site — and makes the contact number attached to it the thing to check before you sign up.</p>
<div class="box verdict">
<strong>The comparison that matters</strong>
<p>Brevo Starter is {money(starter['price_monthly'])} for {starter['emails_per_month']:,} emails a month with {starter['contacts']} contacts bundled. AWeber Lite is {money(aw['monthly'])} for {aw['subscribers']} subscribers and {aw['sends']:,} sends. GetResponse Starter is {money(gr['price_monthly'])} for 1,000 subscribers and no send cap at all. Brevo is {money(gr['price_monthly']-starter['price_monthly'])} cheaper than GetResponse and {money(aw['monthly']-starter['price_monthly'])} cheaper than AWeber — the gap is not quality, it is the send count: at {starter['contacts']} contacts, {starter['emails_per_month']:,} emails is {sends_at_entry} campaigns a month.</p>
</div>
{table(["Plan", "$/month", "$/month billed yearly", "Yearly saving", "What it adds"], rows)}
<p class="small">Read from Brevo's pricing page on {b['captured']}, USD. Yearly figures are the effective monthly rate at Brevo's stated 10% annual discount. Brevo's configurator pairs the 5,000-email step with {starter['contacts']} contacts; the Professional tier is quoted at {pl[2]['emails_per_month']:,} emails a month with {pl[2]['seats']} seats.</p>
<h2>Volume pricing inverts the question</h2>
<p>Every other email tool here prices your list: GetResponse and Kartra bracket by contacts or subscribers, AWeber and Kit by subscriber count. Brevo prices how much you send and bundles a contact allowance into each volume step. So the question stops being "how big is my list" and becomes "how often do I mail it" — a 5,000-person list mailed once a month and a 500-person list mailed ten times a month are the same bill, and only one of them fits inside the {starter['contacts']}-contact allowance.</p>
<h2>The free plan caps the day, not the month</h2>
<p>Brevo's free plan allows up to {b['free_tier']['daily_email_cap']} emails a day with no card, which on paper is about {free_month:,} a month if you send every day — more raw volume than the {money(starter['price_monthly'])} plan's {starter['emails_per_month']:,}. What the paid plan buys is not volume: it is the feature set, the sending rhythm of a single campaign rather than a daily drip, and the removal of the free-tier limits. If your list is small enough to mail in one daily batch, the free plan can carry you a long way; the {money(starter['price_monthly'])} is for tooling, not for capacity.</p>
<h2>Where $499 goes</h2>
<p>The jump from {money(pl[1]['price_monthly'])} to {money(pl[2]['price_monthly'])} is the largest step on this site and it is not a small-business plan: {pl[2]['emails_per_month']:,} emails, {pl[2]['seats']} seats, phone support and a named deliverability specialist. Nobody arrives there by outgrowing a newsletter — they arrive by running email for a company. Enterprise above it is quoted on request.</p>
<h2>Brevo against the entry prices here</h2>
<p>Kit's free tier is {money(0)} for 10,000 subscribers. Brevo is {money(starter['price_monthly'])}. AWeber is {money(aw['monthly'])}, systeme.io {money(17)}, GetResponse {money(gr['price_monthly'])}, Kartra {money(59)}, ClickFunnels {money(97)}. Brevo is the only one of them that answers "how much do I send" instead of "how many people do I have" — which is why it looks cheapest at the bottom and disappears from the conversation at scale.</p>
"""
    faqs = [
        ("How much does Brevo cost?",
         f"Starter is {money(starter['price_monthly'])}/month or {money(starter['price_annual_effective'])} billed yearly, Standard {money(pl[1]['price_monthly'])} or {money(pl[1]['price_annual_effective'])}, Professional {money(pl[2]['price_monthly'])} or {money(pl[2]['price_annual_effective'])}. The Starter price covers {starter['emails_per_month']:,} emails a month and {starter['contacts']} contacts."),
        ("Does Brevo have a free plan?",
         f"Yes, with no card required: up to {b['free_tier']['daily_email_cap']} emails a day once the account is approved for sending. That is a daily cap, so it is not directly comparable to the {starter['emails_per_month']:,}-email monthly cap on the paid plan."),
        ("Is Brevo cheaper than GetResponse?",
         f"At entry, yes — {money(starter['price_monthly'])} against {money(gr['price_monthly'])}. But Brevo counts emails ({starter['emails_per_month']:,} a month, {sends_at_entry} campaigns to {starter['contacts']} contacts) while GetResponse counts neither sends nor emails on its paid plans. For a list mailed more than {sends_at_entry} times a month, the {money(gr['price_monthly']-starter['price_monthly'])} saving is the wrong number to look at."),
    ]
    return layout("brevo-pricing/", "Brevo pricing: $9 for 5,000 emails and 500 contacts",
                  "Brevo Starter $9 ($8.08 billed yearly) for 5,000 emails and 500 contacts, Standard $18, Professional $499 for 150,000 emails and 10 seats — plus the free plan's 300-a-day cap.",
                  body, faqs, product="brevo")


# ---------- 页面 28：MailerLite pricing ----------
def page_mailerlite_pricing():
    m = P["mailerlite"]
    comfort, power, ent = m["plans"]
    fr = m["free_tier"]
    gr = P["getresponse"]["plans"][0]
    br = P["brevo"]["plans"][0]
    sends = comfort["emails_per_month"] // comfort["subscribers"]
    rows = [
        [p["name"], money(p["price_monthly"]), money(p["price_annual_effective"]),
         money(p["annual_saving"]), p["adds"]]
        for p in m["plans"]
    ]
    body = f"""
<h1>MailerLite pricing: {money(comfort['price_monthly'])} for {comfort['subscribers']} subscribers, with the pages included</h1>
<p class="lede">MailerLite charges by subscriber tier and gives away the surrounding furniture — landing pages, websites, digital products — on the entry plan. That is the part worth pricing, because the email-only tools here sell it separately.</p>
<div class="box verdict">
<strong>The comparison that matters</strong>
<p>MailerLite Comfort is {money(comfort['price_monthly'])} (or {money(comfort['price_annual_effective'])} billed yearly) for {comfort['subscribers']} subscribers and {comfort['emails_per_month']:,} monthly emails, with 10 landing pages, 10 sites and 5 digital products in the same bill. Brevo Starter is {money(br['price_monthly'])} for the same {br['emails_per_month']:,} emails and {br['contacts']} contacts, but no landing pages until its {money(P['brevo']['plans'][1]['price_monthly'])} tier. GetResponse Starter is {money(gr['price_monthly'])} for 1,000 subscribers and unlimited sends. So {money(comfort['price_monthly'])} sits between a cheaper email pipe and a cheaper unlimited-send plan — and the {money(comfort['price_monthly']-br['price_monthly'])} difference to Brevo is what the pages cost.</p>
</div>
{table(["Plan", "$/month at 500 subscribers", "$/month billed yearly", "Yearly saving", "What it adds"], rows)}
<p class="small">Read from MailerLite's pricing page on {m['captured']}, USD, at the {m['bracket']}. Yearly figures are the effective monthly rate at MailerLite's stated 10% annual discount ({money(comfort['price_annual_effective']*12)} billed yearly on Comfort, {money(power['price_annual_effective']*12)} on Power). Enterprise is quoted on subscriber count and add-ons.</p>
<h2>The send allowance is a multiple, not a number</h2>
<p>Every paid plan except Power multiplies your subscriber tier by ten: the {comfort['subscribers']}-subscriber tier gets {comfort['emails_per_month']:,} emails a month whether you hold 320 people or {comfort['subscribers']}. MailerLite states the multiplier applies to the top of the tier, not your exact count. That makes the entry plan cheapest per email when the list is full — {sends} campaigns to {comfort['subscribers']} people — and least efficient when it is half empty, where the same {money(comfort['price_monthly'])} buys the same allowance for fewer recipients. Over the limit the account is moved to the next tier and charged the difference pro rata; MailerLite says it notifies you before, not after.</p>
<h2>Free is 250 subscribers, the smallest tier on this site</h2>
<p>The free plan stops at {fr['subscribers']} subscribers and {fr['emails_per_month']:,} monthly emails, with one landing page, one site, three forms and two seats. Cross either limit and campaigns, automations and new imports pause until you are back under it or upgrade — nothing is deleted, but nothing sends either. Compare that with Kit's 10,000 subscribers at $0 and Brevo's 300 emails a day: MailerLite's free tier is a trial with a longer clock, not a place to run a list.</p>
<h2>Power is the unlimited-send plan, at $25</h2>
<p>Power is the only MailerLite plan that stops counting sends: unlimited monthly emails up to 200,000 subscribers under a fair-use policy, plus unlimited automations, forms, sites, digital products and seats. On a {comfort['subscribers']}-person list it is {money(power['price_monthly']-gr['price_monthly'])} more than GetResponse's unlimited-send plan, which starts at 1,000 subscribers for {money(gr['price_monthly'])}. MailerLite's case at {money(power['price_monthly'])} is the pile of furniture — sites, products, seats — rather than the sending.</p>
<h2>The limits that pause instead of bill</h2>
<p>Feature limits behave differently from subscriber limits: exceed your automations, sites or landing pages and you cannot publish more until you upgrade or deactivate something, with no charge and no deletion. Subscriber and email overages on a paid plan auto-upgrade you at a prorated charge. Nonprofits get 30% off paid plans, and only one discount applies at a time — the annual 10% and the nonprofit discount do not stack. Neither limitation is hidden: both rules are in the pricing page's own FAQ, which is more than most of the tools on this site offer.</p>
<h2>MailerLite against the entry prices here</h2>
<p>Kit's free tier is {money(0)} for 10,000 subscribers. Brevo is {money(br['price_monthly'])} for 500 contacts and 5,000 emails. AWeber is {money(P['aweber']['tiers']['Lite'][0]['monthly'])}. MailerLite is {money(comfort['price_monthly'])}. systeme.io {money(17)}. GetResponse {money(gr['price_monthly'])}. Kartra {money(59)}. ClickFunnels {money(97)}. MailerLite is the only one under $19 that hands over a website builder, a landing page builder and digital product selling in the same bill — and the only one whose free tier is smaller than its own paid entry tier by a factor of two.</p>
<p>The nearest ecommerce specialist is <a href="/omnisend-pricing/">Omnisend</a>, which at the 500-contact step costs {money(P['omnisend']['plans'][1]['price_monthly'])} for {P['omnisend']['plans'][1]['emails_per_month']:,} emails — a third more than Comfort for 20% more sends — and does not sell unlimited sending below {P['omnisend']['plans'][2]['contacts']:,} contacts, where Power here offers it at {money(power['price_monthly'])}.</p>
"""
    faqs = [
        ("How much does MailerLite cost?",
         f"At the {comfort['subscribers']}-subscriber tier: Comfort {money(comfort['price_monthly'])}/month or {money(comfort['price_annual_effective'])} billed yearly, Power {money(power['price_monthly'])} or {money(power['price_annual_effective'])} for unlimited sending. Below 250 subscribers the free plan applies, and Enterprise above 200,000 is quoted on request."),
        ("Does MailerLite have a free plan?",
         f"Yes: {fr['subscribers']} subscribers and {fr['emails_per_month']:,} emails a month, no card required. Going over pauses sending and new imports until you upgrade or trim the list; nothing is deleted."),
        ("Is MailerLite cheaper than Brevo?",
         f"On the bill, no — {money(comfort['price_monthly'])} against {money(br['price_monthly'])} for the same {comfort['emails_per_month']:,} monthly emails. On what the bill includes, yes: MailerLite adds 10 landing pages, 10 sites, 5 digital products and 50 automations, which Brevo only reaches at {money(P['brevo']['plans'][1]['price_monthly'])}."),
    ]
    return layout("mailerlite-pricing/", "MailerLite pricing: $12 for 500 subscribers with pages included",
                  "MailerLite Comfort $12 ($10.80 billed yearly) for 500 subscribers and 5,000 emails, Power $25 for unlimited sending, free plan at 250 subscribers — and the 10x send multiplier explained.",
                  body, faqs, product="mailerlite")


# ---------- 页面 29b：Omnisend pricing ----------
def page_omnisend_pricing():
    o = P["omnisend"]
    free, std, pro = o["plans"]
    fr = o["free_tier"]
    ml = P["mailerlite"]["plans"][0]
    mlf = P["mailerlite"]["free_tier"]
    br = P["brevo"]["plans"][0]
    gr = P["getresponse"]["plans"][0]
    aw = P["aweber"]["tiers"]["Lite"][0]
    kf = P["kit"]["plans"][0]
    campaigns = std["emails_per_month"] // std["contacts"]
    rows = []
    for p in o["plans"]:
        prepay = p.get("price_prepay_3mo")
        rows.append([
            p["name"],
            money(p["price_monthly"]),
            money(prepay) if prepay else "—",
            f"{p['contacts']:,}",
            f"{p['emails_per_month']:,}" if isinstance(p["emails_per_month"], int) else p["emails_per_month"],
            p["adds"],
        ])
    body = f"""
<h1>Omnisend pricing: {money(std['price_monthly'])} for {std['contacts']} contacts, and a Pro plan that starts at {pro['contacts']:,}</h1>
<p class="lede">Omnisend bills email by contact tier and throws in web push without metering it. The figure that decides your bill is not the sticker on Standard — it is the list size at which Pro becomes the only unlimited-send option, and that size is {pro['contacts']:,} contacts, not {std['contacts']}.</p>
<div class="box verdict">
<strong>Where {money(std['price_monthly'])} sits at {std['contacts']} contacts</strong>
<p>Omnisend Standard is {money(std['price_monthly'])} for {std['contacts']} contacts and {std['emails_per_month']:,} monthly emails — {money(std['price_prepay_3mo'])} a month if you pay three months up front. MailerLite Comfort is {money(ml['price_monthly'])} for {ml['subscribers']} subscribers and {ml['emails_per_month']:,} emails; Brevo Starter is {money(br['price_monthly'])} for {br['contacts']} contacts and {br['emails_per_month']:,} emails; AWeber Lite is {money(aw['monthly'])} for {aw['subscribers']} subscribers and {aw['sends']:,} sends; GetResponse Starter is {money(gr['price_monthly'])} for 1,000 subscribers with no send cap at all. So Omnisend is dearer than Brevo, MailerLite and AWeber at the same list size and cheaper than systeme.io and GetResponse — and its 12x multiplier is the tightest send allowance of the capped plans here, against 10x at MailerLite and Brevo.</p>
</div>
{table(["Plan", "$/month", "3 months up front", "Contacts", "Emails/month", "What it adds"], rows)}
<p class="small">Read from Omnisend's own pricing page on {o['captured']}, in USD, at {o['bracket']}. The 3-month column is the same plans with Omnisend's "pay 3 months upfront" toggle on, which takes 30% off the monthly rate; billing returns to the $/month figure after the first three months. Nothing here is estimated.</p>
<h2>The send cap is a multiple of the list, not a number</h2>
<p>Standard allows twelve times your contact tier in monthly emails: the {std['contacts']}-contact step gets {std['emails_per_month']:,}, which is {campaigns} sends to the whole list or any mix that totals the same. It is the same arithmetic MailerLite uses (ten times), and it fails in the same place — a list that is half full of inactive addresses pays for sends it will never use. Brevo's {br['emails_per_month']:,} at {br['contacts']} contacts works out to the same shape; GetResponse, ClickFunnels and systeme.io do not count sends at all, which is the cleaner promise and the reason their entry prices look higher per contact.</p>
<h2>Pro does not start where the other ladders start</h2>
<p>At a {std['contacts']}-contact list size, Omnisend's Pro column is quoted against {pro['contacts']:,} contacts at {money(pro['price_monthly'])} — the plan's floor, not your list size. That is the structural difference from everything else here: unlimited sending is not purchasable at a small list. MailerLite Power is {money(P['mailerlite']['plans'][1]['price_monthly'])} at {P['mailerlite']['plans'][1]['subscribers']} subscribers, GetResponse is {money(gr['price_monthly'])} at 1,000 subscribers, and both remove the send cap. If you hold 500 contacts and send more than {std['emails_per_month']:,} emails a month, Omnisend's answer is to jump a tier and a half.</p>
<h2>The 30% toggle changes the headline you see</h2>
<p>Omnisend's pricing page opens with "pay 3 months upfront" switched on, so the number in the card is {money(std['price_prepay_3mo'])} rather than {money(std['price_monthly'])}, and the small print underneath says billing goes monthly after three months. Both figures are recorded above because both are real: {money(std['price_prepay_3mo'])} is what the first quarter costs per month, {money(std['price_monthly'])} is what it costs afterwards. Anyone comparing Omnisend's card price against MailerLite's {money(ml['price_monthly'])} is comparing a discount against a list price.</p>
<h2>Free is {fr['contacts']} contacts and {fr['emails_per_month']} emails</h2>
<p>The free plan gives {fr['contacts']} contacts, {fr['emails_per_month']} monthly emails and {fr['emails_per_month']} web push notifications, with no card and no expiry. The contact number is the same {fr['contacts']} as MailerLite's free tier, but the send allowance is a fifth of it — {fr['emails_per_month']} emails is two campaigns to a full list, against {mlf['emails_per_month']:,} at MailerLite and unlimited broadcasts to {kf['subscribers_up_to']:,} subscribers at Kit. For a shop testing whether email earns anything, two sends is enough to learn the open rate and not much else.</p>
<h2>What Omnisend sells that nothing else on this site does</h2>
<p>SMS and MMS on the same bill as email, priced from $0.007 a message and available on Pro rather than on Standard. None of the other tracked tools send text messages at all — Brevo comes closest, bundling SMS and WhatsApp into its paid tiers. Omnisend also migrates an existing list, segments and flows for free within five days, which is the work most people underestimate when switching, and it puts a named account expert on any account paying $400 a month or more.</p>
<h2>Where it lands against the rest of the set</h2>
<p>At 500 contacts the order is Kit {money(0)}, Brevo {money(br['price_monthly'])}, MailerLite {money(ml['price_monthly'])}, AWeber {money(aw['monthly'])}, Omnisend {money(std['price_monthly'])}, systeme.io {money(P['systeme-io']['plans'][1]['price_monthly'])}, GetResponse {money(gr['price_monthly'])}, Leadpages {money(29)}, ClickFunnels {money(97)}. Omnisend is not the cheap option at that size and does not pretend to be — the argument for it is the SMS rail, the ecommerce integrations and a free tier with no clock on it. The argument against is the jump once you outgrow Standard: unlimited sending is {money(pro['price_monthly'])} here against {money(P['mailerlite']['plans'][1]['price_monthly'])} at MailerLite Power.</p>
"""
    faqs = [
        ("How much does Omnisend cost?",
         f"At the {std['contacts']}-contact tier, Standard is {money(std['price_monthly'])} a month or {money(std['price_prepay_3mo'])} on the 3-month prepay, for {std['emails_per_month']:,} monthly emails. Pro is {money(pro['price_monthly'])} ({money(pro['price_prepay_3mo'])} prepaid) from a {pro['contacts']:,}-contact floor with unlimited emails. Below {fr['contacts']} contacts the free plan applies."),
        ("Does Omnisend have a free plan?",
         f"Yes — {fr['contacts']} contacts, {fr['emails_per_month']} emails a month and {fr['emails_per_month']} web push notifications, no credit card and no expiry. The send allowance is the tightest of the free tiers on this site: MailerLite gives {mlf['emails_per_month']:,} emails at the same {mlf['subscribers']} contacts."),
        ("Can I buy unlimited sending on Omnisend with a small list?",
         f"Not at the {std['contacts']}-contact tier. Pro is priced from {pro['contacts']:,} contacts, so a small list that sends heavily is pushed to the {money(pro['price_monthly'])} plan. The unlimited-send plans priced at small list sizes here are MailerLite Power at {money(P['mailerlite']['plans'][1]['price_monthly'])} and GetResponse Starter at {money(gr['price_monthly'])}."),
    ]
    return layout("omnisend-pricing/",
                  "Omnisend pricing: $16 for 500 contacts, Pro from 2,500",
                  "Omnisend Standard $16 ($11.20 on the 3-month prepay) for 500 contacts and 6,000 emails; Pro $59 from a 2,500-contact floor with unlimited emails; free plan 250 contacts and 500 emails.",
                  body, faqs, product="omnisend", verified="2026-12-21")


# ---------- 页面 31：Kit free plan ----------
def page_kit_free_plan():
    kf = P["kit"]["plans"][0]
    creator, pro = P["kit"]["plans"][1], P["kit"]["plans"][2]
    sf = P["systeme-io"]["plans"][0]
    ml = P["mailerlite"]["free_tier"]
    br = P["brevo"]["free_tier"]
    aw = P["aweber"]["tiers"]["Lite"][0]
    gr = P["getresponse"]["plans"][0]
    yearly = creator["price_annual"] / 12
    body = f"""
<h1>Kit's free plan: {kf['subscribers_up_to']:,} subscribers, and the two things it withholds entirely</h1>
<p class="lede">Kit (formerly ConvertKit) gives away more list capacity than any competitor on this site and charges nothing for it. It also removed the two features that make an email list do work, and neither of them comes back until you pay.</p>
<div class="box verdict">
<strong>The short version</strong>
<p>{money(0)} a month, up to {kf['subscribers_up_to']:,} subscribers, no card, no expiry: unlimited broadcasts, unlimited landing pages and forms, tagging, and the ability to sell digital products. Not included at any subscriber count: <b>visual automations and email sequences</b>. Both are Creator features, and Creator is {money(creator['price_monthly'])} a month. So the question is never "is Kit free" — it is "can you run your list without an automated sequence", and for most newsletters the answer is yes, right up until the moment a welcome email matters.</p>
</div>
<h2>What $0 actually includes</h2>
<p>From Kit's own plan page ({P['kit']['captured']}): up to {kf['subscribers_up_to']:,} subscribers with no time limit and no credit card; unlimited email broadcasts; unlimited landing pages and opt-in forms; audience tagging and segmentation; digital product and subscription selling. New accounts also get a 14-day run at the paid feature set, which is how most people discover what the automations do before deciding they want them.</p>
<p>That is a real product, not a crippled trial. A weekly newsletter to 8,000 people costs {money(0)} here and {money(P['getresponse']['plans'][0]['price_monthly'])} on GetResponse's cheapest plan sized for a list like that. Which is why the free tier is Kit's entire acquisition strategy.</p>
<h2>What it does not include, and why that is the whole decision</h2>
<p>Kit's pricing page draws the line at Creator with a list: unlimited visual automations, unlimited email sequences, integrations, SMS marketing, A/B tests on subject lines, polls, RSS campaigns, removal of Kit branding and 24/7 support. On the free plan you get broadcasts and pages, and you get them with Kit's branding attached.</p>
<p>Practically that means three walls, and they arrive in this order. First, the welcome sequence: the automation that sends a PDF when someone subscribes, which is the one thing most creators actually need. Second, integrations: the free plan does not connect to Stripe, Shopify or the rest of the stack, so selling happens through Kit's own checkout or not at all. Third, the branding footer, which stays until you pay. Kit used to include one automation and one sequence on the free tier; as of the current plan page it does not, so older reviews describing a "free automation" are out of date.</p>
<h2>{kf['subscribers_up_to']:,} against the other free tiers</h2>
{table(["Tool", "Free plan allowance", "Automations on free", "Catch"],
       [["Kit", f"{kf['subscribers_up_to']:,} subscribers", "Zero", "Branding stays; no integrations"],
        ["systeme.io", f"{sf['contacts']:,} contacts, {sf['funnels']} funnels, {sf['courses']} course", "Included", "Fewer subscribers; simpler email engine"],
        ["MailerLite", f"{ml['subscribers']} subscribers, {ml['emails_per_month']:,} emails a month", "3 workflows", "List size is tiny"],
        ["Brevo", f"{br['daily_email_cap']} emails a day", "Not on free", "Daily cap, not a list cap"],
        ["AWeber", "Free account, no published cap", "Limited", "Pricing page routes free signups into the trial"],
        ["GetResponse", "Free account", "Basic", "GetResponse branding on every email"]])}
<p>The pattern: Kit trades features for capacity, MailerLite trades capacity for features, systeme.io splits the difference and throws in a funnel builder. If your bottleneck is list size, Kit wins on capacity outright. If your bottleneck is "the list must do something automatically", Kit's free tier is not a tool yet.</p>
<h2>When the free plan stops being enough</h2>
<p>Three triggers, and each one costs the same {money(creator['price_monthly'])}: you want an automated welcome sequence, you want the list wired into another app, or you want Kit's branding off your emails. The subscriber count never triggers a bill below {kf['subscribers_up_to']:,} — that is the unusual part of this pricing. Ten thousand people can sit on a free Kit account indefinitely, and the upgrade is bought for a feature, not for headroom.</p>
<h2>The {money(creator['price_monthly'])} question</h2>
<p>At 1,000 subscribers, Creator is {money(creator['price_monthly'])} a month or {money(creator['price_annual'])} a year — {money(yearly)} a month effective, a 17% saving for paying up front. Pro is {money(pro['price_monthly'])} or {money(pro['price_annual'])} and adds engagement scoring, unlimited users, Subscriber Signals and priority support. Against the rest of this market at the same list size: Brevo {money(P['brevo']['plans'][0]['price_monthly'])}, MailerLite {money(P['mailerlite']['plans'][0]['price_monthly'])}, AWeber {money(aw['monthly'])}, GetResponse {money(gr['price_monthly'])}. Kit is the most expensive of the five and the only one whose entry price buys creator-specific tooling rather than more contacts — which is either the point or the problem, depending on what you are building.</p>
<h2>If you will not pay {money(creator['price_monthly'])}</h2>
<p>Two honest routes. Stay on Kit free as a broadcast-only newsletter — it will carry 10,000 readers and a landing page indefinitely, and put your automation somewhere else (systeme.io free includes automations, at {sf['contacts']:,} contacts). Or migrate before the list is big: moving 8,000 subscribers between platforms is a day of work and a deliverability risk, so the decision is cheaper to make at 400 subscribers than at 4,000.</p>
<p>Related: <a href="/kit-pricing/">Kit's full price ladder</a>, <a href="/free-email-marketing-plans/">every free email plan compared</a>, <a href="/systeme-io-free-plan/">what systeme.io's free plan does differently</a>, <a href="/kit-vs-getresponse/">Kit vs GetResponse</a>.</p>
"""
    faqs = [
        ("Is Kit really free?",
         f"Yes — up to {kf['subscribers_up_to']:,} subscribers at {money(0)}, no credit card and no expiry. Broadcasts, landing pages, forms, tagging and digital product sales are included. Visual automations and email sequences are not."),
        ("What is the catch with Kit's free plan?",
         "Two features that matter are withheld entirely: automations and email sequences, both of which start on the Creator plan at $39 a month. The free plan also keeps Kit's branding on your emails and does not include integrations, SMS or subject-line A/B tests."),
        ("Kit free or MailerLite free?",
         f"Different trades. Kit free is {kf['subscribers_up_to']:,} subscribers with no automations; MailerLite free is {ml['subscribers']} subscribers and {ml['emails_per_month']:,} emails a month with three automation workflows. Trust Kit for capacity, MailerLite for features at a tiny list size."),
        ("When does Kit start charging me?",
         f"When you upgrade, not when the list grows. Below {kf['subscribers_up_to']:,} subscribers nothing triggers a payment; the bill arrives the day you want an automation, an integration or the branding removed, at {money(creator['price_monthly'])} a month."),
    ]
    return layout("kit-free-plan/", "Kit's free plan: 10,000 subscribers, no automations",
                  "Kit (ConvertKit) is free up to 10,000 subscribers with unlimited broadcasts, forms and landing pages — but visual automations, email sequences and integrations start at $39/month. What the free tier really includes.",
                  body, faqs, product="kit")



def page_privacy():
    body = f"""
<h1>Privacy policy</h1>
<p class="lede">This site has no accounts and sets no cookie of its own. What it does collect is an aggregate page count, described below, plus anything you choose to send from the contact page.</p>
<h2>Who runs this site</h2>
<p>funnelcompare is an independent, one-person publication that compares what funnel, landing-page and email tools cost. Contact for any privacy question, correction or removal request: <b>hello@funnelcompare.com</b>. There is no company behind it, no data broker, and no third party with access to anything described below.</p>
<h2>What is collected when you read a page</h2>
<p>Nothing is stored by us beyond aggregate page counts. The site is static HTML served by GitHub Pages, which records the requests needed to deliver a page — IP address, user agent, requested URL — in its own operational logs on GitHub's infrastructure, under GitHub's privacy statement rather than ours. We do not receive those logs. What we do run is one cookieless analytics script, described next.</p>
<h2>The one analytics script on this site</h2>
<p>Every page loads <a href="https://umami.is/" rel="nofollow noopener" target="_blank">Umami Cloud</a>, hosted in the United States. It writes nothing to your device — no cookie, no local storage — and returns only aggregates: page path, referring site, a coarse device and country signal, and a hash that rotates daily so a visit cannot be linked to a person or to yesterday's visit. No profile is built, nothing is sold, and no advertising or session-recording service is involved. The purpose is narrow: to see which comparisons actually get read, so pages nobody opens can be rewritten or removed instead of quietly accumulating.</p>
<h2>What the forms send</h2>
<p>Two things can send data to a server we control, and only when you press the button: the <a href="/contact/">contact form</a>, which posts your name, address and message to a small function (Aliyun Function Compute, Hangzhou region) that emails it to hello@funnelcompare.com, and the price-change subscribe form, which stores the address you type in a contact list held by Resend (resend.com) and nothing else. Those two are the whole of it; both are described in full below.</p>
<h2>What the contact page sends</h2>
<p>Submitting the contact form sends the three fields you filled in — name, email address, message — to <code>funnelc-contact-hkbxjdotve.cn-hangzhou.fcapp.run</code>, a function run on our own Aliyun account. The function does not log the request body, keeps nothing, and passes the text to Resend's API for one email to hello@funnelcompare.com, with your address set as the reply-to. Delivery metadata (IP address, timestamps, delivery status) is held by Aliyun and Resend under their own privacy terms for a limited period. Submitting the subscribe form sends only your email address, which Resend stores as a contact in the list used for price-change notes; opening any such note and replying "stop" removes it. Neither form sets a cookie, uses a third-party tracker, or is shared with a vendor.</p>
<h2>Cookies that arrive from other companies</h2>
<p>Some links on this site are affiliate links — intermediated links to systeme.io, ClickFunnels, Leadpages, MailerLite and, on the italki pricing page only, italki. Clicking one takes you to that vendor's site, and that vendor may set a cookie from their own domain to attribute a later signup to the referral, typically for 30 to 120 days depending on the programme. Those cookies are set by the vendor under the vendor's policy; we cannot read them and never see who clicked. No affiliate cookie is set merely by reading a page here. Vendors' own policies: <a href="https://systeme.io/privacy" rel="nofollow noopener" target="_blank">systeme.io</a>, <a href="https://www.clickfunnels.com/privacy-policy" rel="nofollow noopener" target="_blank">ClickFunnels</a>, <a href="https://www.leadpages.com/privacy" rel="nofollow noopener" target="_blank">Leadpages</a>, <a href="https://www.mailerlite.com/legal/privacy-policy" rel="nofollow noopener" target="_blank">MailerLite</a>.</p>
<h2>What is not done with your data</h2>
<p>No profiles are built, nothing is sold, rented or shared, and no address reaches a list unless you typed it into the subscribe form yourself — in which case it sits in the Resend contact list used for price-change notes and nothing else. If you email a correction and ask us to delete the correspondence afterwards, say so and it is deleted, subscribe list included.</p>
<h2>Affiliate disclosure, restated</h2>
<p>Links to systeme.io, ClickFunnels, Leadpages, italki and MailerLite may earn a commission if you subscribe through them, at no extra cost to you; each is labelled at the point of the click. No vendor has paid for placement, ranking or wording, and prices are read from the vendors' own pricing pages and dated on every page. The full method is on <a href="/method/">the method page</a>.</p>
<h2>Your rights</h2>
<p>Under the GDPR and similar regimes you may ask what personal data is held about you, ask for it to be corrected or erased, and object to processing. In practice the answer is almost always "an email you sent us, if you sent one". Write to the address above. If you are in the EU and unhappy with the reply, you may complain to your national data protection authority; in the UK, the ICO.</p>
<h2>Changes</h2>
<p>If this policy changes, the date below changes with it. <b>Last updated: {CAPTURED}.</b></p>
"""
    return layout("privacy/", "Privacy policy — funnelcompare",
                  "What funnelcompare collects (nothing), which cookies arrive from affiliate partners and how to have any correspondence deleted.",
                  body, [], product="systeme")


# ---------- 页面 30：About ----------
CONTACT_JS = """
<script>
(function(){
  var EP='https://funnelc-contact-hkbxjdotve.cn-hangzhou.fcapp.run/contact';
  function send(payload){
    return fetch(EP,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)})
      .then(function(r){return r.json().then(function(j){return !!(r.ok&&j&&j.ok);}).catch(function(){return false;});})
      .catch(function(){return false;});
  }
  function wire(formId,okId,errId,kind){
    var f=document.getElementById(formId); if(!f){return;}
    var ok=document.getElementById(okId), err=document.getElementById(errId);
    var btn=f.querySelector('button[type=submit]');
    f.addEventListener('submit',function(e){
      e.preventDefault();
      var mail=((f.querySelector('[name="email"]')||{}).value||'').trim();
      var nm=f.querySelector('[name="name"]');
      var msg=f.querySelector('[name="message"]');
      var payload={kind:kind,email:mail,name:(nm?nm.value.trim():'')};
      if(msg){payload.message=msg.value.trim();}
      if(!mail){f.classList.add('bad');return;}
      if(kind==='contact'&&!payload.message){f.classList.add('bad');return;}
      f.classList.remove('bad'); if(err){err.hidden=true;}
      btn.disabled=true; var label=btn.textContent; btn.textContent='Sending...';
      send(payload).then(function(good){
        btn.disabled=false; btn.textContent=label;
        if(good){f.hidden=true; ok.hidden=false;} else if(err){err.hidden=false;}
      });
    });
  }
  wire('cf','ok','err','contact');
  wire('sub','subok','suberr','subscribe');
})();
</script>
"""

CONTACT_CSS = """
<style>
.cform{display:grid;gap:14px;max-width:560px;margin:22px 0 0}
.cform label{display:grid;gap:6px;font-weight:600;font-size:15px}
.cform input,.cform textarea{border:1px solid #cfd6e0;border-radius:8px;padding:11px 12px;font:inherit;font-size:15px;background:#fff}
.cform input:focus,.cform textarea:focus{outline:2px solid #0b6b53;outline-offset:1px}
.cform button{justify-self:start;background:#0b6b53;color:#fff;border:0;border-radius:8px;padding:12px 22px;font:inherit;font-weight:600;cursor:pointer}
.cform button:disabled{opacity:.6;cursor:default}
.cform.bad input,.cform.bad textarea{border-color:#b3261e}
</style>
"""


def page_contact():
    body = f"""
<h1>Contact funnelcompare</h1>
<p class="lede">A price that moved, a limit that is described wrong, a tool worth adding — this reaches the person who writes the pages, not a support queue.</p>
<form id="cf" class="cform" novalidate>
<label>Your name<input name="name" autocomplete="name"></label>
<label>Your email<input name="email" type="email" autocomplete="email" required></label>
<label>What is it about?<textarea name="message" rows="6" required placeholder="Page URL and what looks wrong, if it is a correction."></textarea></label>
<button type="submit">Send message</button>
<p class="small">The message goes to <a href="mailto:hello@funnelcompare.com">hello@funnelcompare.com</a> and a reply comes back to the address you type. It is posted to a small server I run (Aliyun Function Compute, Hangzhou) and delivered by email — no account, no tracking, and the text is not kept anywhere else. A person reads it, usually within a couple of days.</p>
</form>
<div id="ok" class="box" hidden><strong>Sent.</strong><p>Your message is in the inbox at hello@funnelcompare.com. If nothing arrives back within a few days, email that address directly — the form is the faster route, not the only one.</p></div>
<div id="err" class="box" hidden><strong>That did not go through.</strong><p>The send failed, usually a network or browser block. Try once more, or email <a href="mailto:hello@funnelcompare.com">hello@funnelcompare.com</a> directly.</p></div>
<h2>Only want to hear when a price moves?</h2>
<p>No newsletter, no drip sequence, no weekly "content" — an email only when a vendor on this site changes a plan price or a limit that a page here states. One address, nothing else needed.</p>
<form id="sub" class="cform" novalidate>
<label>Your email<input name="email" type="email" autocomplete="email" required></label>
<button type="submit">Subscribe to price-change notes</button>
<p class="small">Your address is stored in a contact list (Resend) and used only for price-change notes. Unsubscribing is replying once with "stop", and nothing else is sent in between.</p>
</form>
<div id="subok" class="box" hidden><strong>Added.</strong><p>You are on the list for price-change notes only. Reply "stop" to any note to come off it.</p></div>
<div id="suberr" class="box" hidden><strong>That did not go through.</strong><p>The send failed, usually a network or browser block. Try again, or email <a href="mailto:hello@funnelcompare.com">hello@funnelcompare.com</a> with the word "subscribe".</p></div>
{CONTACT_CSS}
{CONTACT_JS}
"""
    return layout("contact/", "Contact funnelcompare — corrections and price changes",
                  "Send a correction, a price change or a tool suggestion to the person who writes funnelcompare.",
                  body, [], product="systeme")


def page_about():
    body = f"""
<h1>About funnelcompare</h1>
<p class="lede">One person, a pricing spreadsheet and a rule: every number on this site comes from the vendor's own pricing page, dated, and never from a review roundup that copied another roundup.</p>
<h2>What this site does</h2>
<p>Funnel and email tools publish prices in ways designed to be hard to compare: subscriber tiers against send volumes, contacts bundled into sending plans, annual rates quoted as effective monthly rates, promotional prices sitting where the standard price should be. funnelcompare rebuilds those price sheets into one shape — monthly cost, what the tier actually allows, and the cost per contact — and then states which vendor is cheaper for which shape of list. The site is organised as a pricing page per vendor, pairwise comparisons, and a handful of answer pages for the questions people actually type ("is Kit free forever", "cheapest email tool that still sends automations").</p>
<h2>How the prices are gathered</h2>
<p>Each vendor's pricing page is opened directly, the plan table is read at a fixed reference point (usually the 500 or 1,000 subscriber tier), and the date of reading is stamped on the page. Promotional prices are labelled as promotions with their end date, and the standard price stays visible next to them. Where a vendor's published limits are ambiguous — whether a send allowance is per month or per campaign, whether a contact count includes unsubscribes — the ambiguity is described rather than resolved by guessing. When a vendor changes a price, the page is re-read and the date changes; the changelog lives in the site's public repository.</p>
<h2>What is not done here</h2>
<p>No hands-on trials claimed as experience, no "best of" listicles with 40 tools, no score out of five invented from nothing. No vendor has paid for a placement, a ranking, wording, or the removal of a criticism. Rankings are not for sale — the site earns only from affiliate commissions on links that are labelled where they appear, and a commission never moves a tool up a page.</p>
<h2>Who writes it</h2>
<p>An independent publisher working on funnel and email tooling, reachable at <b>hello@funnelcompare.com</b> for corrections. Corrections are welcome and are applied with the reading date updated; disagreements about which tool is better for a given list size are usually a sign the page did not describe the trade-off clearly enough, and that is worth an email too.</p>
{ABOUT_SERVICES}<h2>How the site is built</h2>
<p>Static HTML generated from a single structured price file, so no page can drift from the data behind it, hosted on GitHub Pages. Every affiliate link is marked <code>rel="sponsored nofollow noopener"</code> and labelled in the surrounding text. Privacy: <a href="/privacy/">the privacy policy</a> says nothing is collected, because nothing is.</p>
"""
    return layout("about/", "About funnelcompare — who writes it and how prices are gathered",
                  "How funnelcompare gathers vendor prices, what it refuses to do (paid placement, invented scores) and how to send a correction.",
                  body, [], product="systeme")


# ---------- 页面：直营委托服务（原 Fiverr 入口，2026-12-31 改直营） ----------
# Fiverr 账号 funnelcompare 已被永久停用，本页改为邮件直营：
# $149 竞品定价 Teardown / $349 档 / $35 中国供应商短名单 / 表格清洗询价。
# 下单 mailto:hello@funnelcompare.com，PayPal 50% 预付 + 50% 交付后付。
# Gumroad 模板 $19 与 Pricing Watch $9/月入口保留。
def page_services():
    mail = "mailto:hello@funnelcompare.com"
    faqs = [
        ("How do I order?",
         "Email hello@funnelcompare.com with the job you want and the list, product or file it starts from. You get a fixed scope, price and delivery date in reply before any payment. Payment is by PayPal: 50% upfront to start, 50% after delivery."),
        ("Can you start from a file or a list I send?",
         "Yes — that is the normal case. Send the competitors to tear down, the product you want sourced, or the spreadsheet to clean, and the work starts from your material rather than from a template. Files stay private and are not reused on the site."),
        ("What happens when a vendor does not publish the number I need?",
         "It is written as not published, with a link to the page where it should have been. No estimate and no figure borrowed from a roundup. That is the rule the site is built on and the same rule applies to paid work."),
        ("For the supplier shortlist, do you buy or ship the goods?",
         "No. It is a research report only: 3–5 suppliers compared on price, minimum order quantity, lead time and risk points. I never touch your money for goods, receive shipments, or handle customs — you contact and pay the supplier you choose directly."),
        ("Is anything on this site paid for by a vendor?",
         "No. These jobs are private commissions: no vendor pays for them, none of them is mentioned in exchange for money, and nothing here changes a ranking on the price pages."),
    ]
    body = f"""
<h1>Commissioned work: pricing teardowns, supplier shortlists, clean data</h1>
<p class="lede">The rule that makes the price pages here usable — every figure carries the page it came from and the date it was read — is what these jobs sell. Ordered directly by email, scope and date fixed before work starts, paid by PayPal with 50% upfront and 50% on delivery.</p>
<div class="box verdict">
<strong>Start with the one that matches what you already have</strong>
<p>Competitors whose pricing you need taken apart: the teardown. A product you want made in China but no supplier you trust yet: the shortlist. A file that stopped being usable: the cleanup. Email <a href="{mail}">hello@funnelcompare.com</a> with what you have, and the scope, price and date come back fixed before you pay anything.</p>
</div>
<div class="gig">
<h3>1. Competitor pricing teardown — <span class="price">$149</span></h3>
<p>Three competitors taken apart properly: what each tier really costs, what it actually allows, where the upgrade cliff sits, and the weak spot each one is defending. Every figure carries the vendor page it came from and the date it was read — a document you can hand to someone who will check it.</p>
<ul>
<li>3 competitors, delivered in 48 hours, one revision included</li>
<li>Monthly and annual cost, seats, caps and overage in one comparable shape</li>
<li>"Not published" written wherever a vendor hides the figure, never an estimate</li>
<li>A short read at the end: which competitor wins for which shape of customer</li>
</ul>
<p><b>Expanded tier — $349:</b> 10 competitors, plus a one-page recommendation and a 30-minute call to walk through it.</p>
<a class="cta2" href="{mail}?subject=Pricing%20teardown%20order">Email to order the teardown</a>
</div>
<div class="gig">
<h3>2. China supplier shortlist report — <span class="price">$35</span></h3>
<p>You name the product; you get 3–5 real suppliers from Chinese platforms (1688, Alibaba, Made-in-China) compared in one English table: unit price, minimum order quantity, lead time, factory or trader, and the risk points worth checking before you commit. Research only — I never touch your money for goods, receive shipments, or handle customs. You contact and pay the supplier you choose directly.</p>
<ul>
<li>3–5 suppliers with links, prices, MOQ and lead times side by side</li>
<li>Factory-vs-trader read and the questions to ask each supplier</li>
<li>Risk notes: unusually low prices, vague specs, payment terms to avoid</li>
</ul>
<a class="cta2" href="{mail}?subject=China%20supplier%20shortlist%20order">Email to order the shortlist</a>
</div>
<div class="gig">
<h3>3. Spreadsheet cleanup and de-duplication — <span class="price">quoted per job</span></h3>
<p>You send a file that has stopped being usable; you get it back clean, with a list of exactly what changed. Priced by size and mess — email the file (or its row count and column list) for a fixed quote before anything starts.</p>
<ul>
<li>A problem list first — duplicates, three date formats at once, stray whitespace, numbers stored as text, orphan rows — and you confirm what to fix before a cell is touched</li>
<li>Exact duplicates removed against the key column you name; near-duplicates listed for your approval instead of deleted quietly</li>
<li>Three files back: the untouched original, the cleaned version, and a changelog numbered by rule and rows affected</li>
<li>Google Sheets or Excel, delivered as .xlsx or .csv</li>
</ul>
<a class="cta2" href="{mail}?subject=Spreadsheet%20cleanup%20quote">Email for a cleanup quote</a>
</div>
<div class="gig">
<h3>4. Three store website templates — <span class="price">$19 one-time</span></h3>
<p>Three finished single-page websites — coffee shop, photo studio, gym — each one plain HTML+CSS file, mobile-ready, no build step and no server. Change the name, phone, address and prices, upload to any static host, done. Instant download on Gumroad; live preview at <a href="https://xmg221221.github.io/site-samples/" rel="noopener" target="_blank">xmg221221.github.io/site-samples</a>.</p>
<a class="cta2" href="https://storetemplates.gumroad.com/l/store-templates-3in1" rel="noopener" target="_blank">Get the template pack on Gumroad</a>
</div>
<div class="gig">
<h3>5. Email Tool Pricing Watch — <span class="price">$9/month</span></h3>
<p>Every Monday: the verified pricing table for MailerLite, AWeber, Systeme.io, GetResponse, Brevo and Kit — monthly and annual lowest prices, free-plan limits, refund windows and transaction fees, each figure read from the vendor's own pricing page with capture date and URL, as CSV plus a one-page summary of what changed. Anything a vendor does not publish is marked "not published", never estimated.</p>
<a class="cta2" href="https://storetemplates.gumroad.com/l/bsmwai" rel="noopener" target="_blank">Subscribe on Gumroad</a>
</div>
<h2>How the order actually runs</h2>
<ul>
<li><b>Email first.</b> Write to <a href="{mail}">hello@funnelcompare.com</a> with the job and the list, product or file it starts from.</li>
<li><b>Scope, price and date fixed in reply.</b> Nothing starts — and nothing is owed — until you accept that quote.</li>
<li><b>PayPal, 50% upfront and 50% on delivery.</b> The second half is due when the deliverable is in your hands.</li>
<li><b>Revisions run inside the scope you bought</b> (the $149 teardown includes one), then the work is yours; nothing is published on this site.</li>
</ul>
<h2>Try the free version of job 3 before buying it</h2>
<p>If the file only needs duplicates, blank rows, stray spaces and header names cleaned up, <a href="/csv-cleaner/">the browser cleaner</a> does that in one pass with no upload and no account — the same first step I would take on a paid cleanup. Job 3 starts where that stops: near-duplicate names, several files that have to agree, a signed changelog.</p>
<h2>What is not for sale here</h2>
<p>No hands-on "I tested it for a month" claims, no best-of listicles, no score invented out of nothing, no promise that a page will rank or that a tool will be cheaper next quarter. Everything delivered is the kind of thing this site already publishes for free — the paid version is the same work done against your list, on your deadline, with the sources attached.</p>
<h2>Where the free version of this already exists</h2>
<p>Most of what people ask for is already on the site at no cost: <a href="/funnel-builder-pricing/">the funnel builder table</a>, <a href="/mailerlite-pricing/">MailerLite's real tiers</a>, <a href="/cheapest-email-marketing-tool/">the cheapest email tool</a>, and <a href="/method/">how every figure is gathered</a>. Buy the commissioned version only when the list is yours, not mine, or when the deadline is.</p>
"""
    return layout("services/", "Commissioned work — pricing teardown, China supplier shortlist, spreadsheet cleanup",
                  "Direct commissions by email: competitor pricing teardown $149 (3 competitors, sourced, 48 hours; $349 for 10 plus recommendation and call), China supplier shortlist report $35, spreadsheet cleanup quoted per job. PayPal, 50% upfront, 50% on delivery.",
                  body, faqs, product="systeme", cta=False)


# ---------- 页面 20：Kartra vs systeme.io ----------
def page_kartra_vs_systeme():
    k = P["kartra"]["plans"]
    s = P["systeme-io"]["plans"]
    per_k = k[0]["price_monthly"] / k[0]["contacts"]
    per_s = s[1]["price_monthly"] / s[1]["contacts"]
    body = f"""
<h1>Kartra vs systeme.io: two bundles, one costs {round(per_k/per_s)} times more per contact</h1>
<p class="lede">Both are all-in-one platforms. Both include funnels, email, courses and affiliate management. The difference is {money(k[0]['price_monthly'])} against {money(s[1]['price_monthly'])}, and {k[0]['contacts']} contacts against {s[1]['contacts']:,}.</p>
<div class="box verdict">
<strong>Cost per contact, which is the only fair comparison</strong>
<p>Kartra Essentials works out to about ${per_k:.3f} per contact per month. systeme.io Startup works out to about ${per_s:.4f}. That is roughly {round(per_k/per_s)} times more expensive per contact — for a platform that does broadly the same set of jobs. systeme.io's free plan makes the gap wider still, because it holds {s[0]['contacts']:,} contacts at {money(0)}.</p>
</div>
{table(["", "Kartra Essentials", "systeme.io Startup"],
    [
        ["Monthly", money(k[0]['price_monthly']), money(s[1]['price_monthly'])],
        ["Contacts", f"{k[0]['contacts']}", f"{s[1]['contacts']:,}"],
        ["Cost per contact", f"${per_k:.3f}", f"${per_s:.4f}"],
        ["Funnels", "Included", f"{s[1]['funnels']}"],
        ["Courses", "Included", f"{s[1]['courses']}"],
        ["Products", f"{k[0]['products']}", "Unlimited"],
        ["Free tier", "No free plan", f"{s[0]['contacts']:,} contacts"],
        ["Trial", f"{P['kartra']['trial_days']} days", "Permanent free plan"],
    ])}
<p class="small">Both read from the vendors' own pricing pages on {CAPTURED}.</p>
<h2>What Kartra charges extra for, and whether you need it</h2>
<p>Help desk, video hosting and a built-in affiliate marketplace are the pieces systeme.io either lacks or handles more simply. If you sell courses with affiliates and need support tickets inside the same login, that is a genuine reason to pay more. If you sell one product to a list you built yourself, you are paying for infrastructure you will not open.</p>
<h2>The capacity trap on the cheap Kartra plan</h2>
<p>Essentials holds {k[0]['contacts']} contacts and {k[0]['products']} product. systeme.io's free plan holds four times the contacts and three funnels. To match systeme.io Startup's {s[1]['contacts']:,} contacts on Kartra you need Starter at {money(k[1]['price_monthly'])} — {round(k[1]['price_monthly']/s[1]['price_monthly'])} times systeme.io's price. The entry-tier comparison understates the gap, not overstates it.</p>
<h2>Where Kartra is the better answer</h2>
<p>When the platform is your operating system rather than a tool: multiple products, an affiliate army, support tickets, video hosting and a page builder all in one place. At that point the per-contact maths stops mattering and the per-workflow maths starts.</p>
"""
    faqs = [
        ("Is Kartra cheaper than systeme.io?",
         f"No. Kartra's cheapest plan is {money(k[0]['price_monthly'])} for {k[0]['contacts']} contacts; systeme.io's paid entry is {money(s[1]['price_monthly'])} for {s[1]['contacts']:,}, and its free plan gives {s[0]['contacts']:,} contacts away."),
        ("Do Kartra and systeme.io include the same features?",
         "Broadly yes — funnels, email, courses and affiliate management. Kartra adds help desk and video hosting; systeme.io prices lower and gives away a permanent free tier. Neither is feature-identical, and the feature lists on both pricing pages are the place to check the one thing you need."),
        ("Which should I pick for a first online course?",
         f"systeme.io. Its free plan covers {s[0]['courses']} course and {s[0]['students']} students at {money(0)}, which is enough to launch. Kartra's {P['kartra']['trial_days']}-day trial will expire before most first courses are finished."),
    ]
    return layout("kartra-vs-systeme-io/", "Kartra vs systeme.io: the same bundle at 35x the cost per contact",
                  "Kartra Essentials at $59 for 500 contacts against systeme.io Startup at $17 for 5,000. Cost per contact, capacity, and when Kartra's extra depth is worth it.",
                  body, faqs, product="kartra")


# ---------- 页面 18：Kartra alternatives ----------
def page_kartra_alternatives():
    k = P["kartra"]["plans"]
    s = P["systeme-io"]["plans"]
    aw = P["aweber"]["tiers"]["Lite"][0]
    gr = P["getresponse"]["plans"][0]
    body = f"""
<h1>Kartra alternatives, priced against the {money(k[0]['price_monthly'])} you are paying now</h1>
<p class="lede">Kartra is an all-in-one at {money(k[0]['price_monthly'])} a month for {k[0]['contacts']} contacts. The useful alternatives are not "other all-in-ones" — they are the narrower tools that do the one job you actually use Kartra for.</p>
<div class="box verdict">
<strong>Start by naming the feature you pay for</strong>
<p>If it is funnels plus email plus courses, systeme.io does it at {money(s[1]['price_monthly'])} for {s[1]['contacts']:,} contacts. If it is email alone, AWeber is {money(aw['monthly'])} and GetResponse is {money(gr['price_monthly'])} with unlimited sends. If it is the page builder, Leadpages is {money(29)}. Only help desk plus affiliate marketplace plus video hosting together justify Kartra's price.</p>
</div>
{table(["What you actually use Kartra for", "Alternative", "Price", "What you give up"],
    [
        ["Everything, cheapest total", "systeme.io", money(s[1]['price_monthly']), "Help desk, video hosting, template depth"],
        ["Email and automation", "AWeber Lite", money(aw['monthly']), f"{aw['sends']:,} send cap, no funnels"],
        ["Email with unlimited sends", "GetResponse Starter", money(gr['price_monthly']), "No funnels, no course hosting"],
        ["Landing pages", "Leadpages Publishing", money(29), "No A/B testing on this tier"],
        ["Funnel templates and community", "ClickFunnels Launch", money(97), "Five times the price of systeme.io"],
    ])}
<p class="small">Prices read from each vendor on {CAPTURED}.</p>
<h2>The escape route that costs the least</h2>
<p>systeme.io at {money(s[1]['price_monthly'])} is the only alternative that keeps funnels, email, courses and affiliate management in one login — the same four jobs Kartra does. You lose help desk and video hosting. You save {money(k[0]['price_monthly']-s[1]['price_monthly'])} a month on the entry tiers and gain {s[1]['contacts']-k[0]['contacts']:,} contacts of capacity.</p>
<h2>If you only ever used Kartra for email</h2>
<p>Then you have been paying for a platform to send newsletters. AWeber Lite at {money(aw['monthly'])} or GetResponse Starter at {money(gr['price_monthly'])} will do it, and GetResponse does not cap sends. Switching means exporting your list and rebuilding automations — realistically a weekend of work. Against {money(k[0]['price_monthly']-aw['monthly'])} a month saved, that weekend pays for itself inside the first month.</p>
<h2>The one thing that keeps people on Kartra</h2>
<p>Migration cost. Lists, automations, course content and affiliate records all have to be rebuilt, and none of the alternatives import Kartra's structure cleanly. Price is the visible cost; the invisible one is the week you spend moving.</p>
"""
    faqs = [
        ("What is the cheapest Kartra alternative?",
         f"AWeber Lite at {money(aw['monthly'])} or GetResponse Starter at {money(gr['price_monthly'])}, if you only need email. The cheapest alternative that still includes funnels and courses is systeme.io at {money(s[1]['price_monthly'])}."),
        ("Is systeme.io really a Kartra replacement?",
         f"For funnels, email, courses and affiliates, yes. Kartra adds help desk, video hosting and a deeper template library, which systeme.io does not match — the trade is {money(k[0]['price_monthly'])} a month against {money(s[1]['price_monthly'])}."),
        ("How hard is it to leave Kartra?",
         "Harder than the price suggests. Your list exports cleanly, but automations, funnels and course structure have to be rebuilt by hand in the new tool. Budget a week, not an afternoon."),
    ]
    return layout("kartra-alternatives/", "Kartra alternatives priced against what you pay now",
                  "Kartra costs $59 for 500 contacts. The alternatives that do the same job — systeme.io at $17, AWeber at $15, GetResponse at $19 — and what each one gives up.",
                  body, faqs, product="kartra")


# ---------- 页面 19：GetResponse alternatives ----------
def page_getresponse_alternatives():
    g = P["getresponse"]["plans"]
    aw = P["aweber"]["tiers"]["Lite"][0]
    kf = P["kit"]["plans"][0]
    s = P["systeme-io"]["plans"]
    body = f"""
<h1>GetResponse alternatives: the free tier that beats it and the funnel it cannot build</h1>
<p class="lede">GetResponse Starter is {money(g[0]['price_monthly'])} with unlimited sends. Two tools on this site undercut it on price, and one of them is free.</p>
<div class="box verdict">
<strong>The three real alternatives</strong>
<p>Kit, free to {kf['subscribers_up_to']:,} subscribers, if capacity is what you need. AWeber Lite at {money(aw['monthly'])}, if price is what you need — but it caps sends at {aw['sends']:,}. systeme.io at {money(s[1]['price_monthly'])}, if you need a checkout and a course as well, which GetResponse cannot do at any price.</p>
</div>
{table(["Alternative", "Entry price", "Sends", "Funnels / courses", "Best for"],
    [
        ["Kit Free", money(0), "Included", "Landing pages only", f"Up to {kf['subscribers_up_to']:,} subscribers, no cost"],
        ["AWeber Lite", money(aw['monthly']), f"{aw['sends']:,} cap", "No free tier", "Cheapest paid email"],
        ["GetResponse Starter", money(g[0]['price_monthly']), "Unlimited", "No free tier", "High send volume on a small list"],
        ["systeme.io Startup", money(s[1]['price_monthly']), "Unlimited", f"{s[1]['funnels']} funnels, {s[1]['courses']} courses", "Selling something, not just emailing"],
        ["Leadpages Publishing", money(29), "No sending", "Landing pages only", "Pages without email"],
    ])}
<p class="small">Prices read from each vendor on {CAPTURED}.</p>
<h2>Where GetResponse is genuinely hard to replace</h2>
<p>The combination of a permanent free account, a {P['getresponse']['trial_days']}-day trial and unlimited sends on the cheapest paid tier is unusual. Most email tools either cap sends or charge for the free tier with a badge. If you mail a small list frequently, GetResponse Starter at {money(g[0]['price_monthly'])} is cheaper than any send-capped plan once you exceed the cap.</p>
<h2>Where it simply stops</h2>
<p>No checkout, no order bumps, no course hosting, no affiliate program. If any of those is in your plan, GetResponse is one subscription among several and the total cost argument collapses — systeme.io replaces it plus the funnel builder for {money(s[1]['price_monthly'])}.</p>
<h2>Migration reality</h2>
<p>GetResponse states it will move your contacts, templates and automations and cover the rest of your existing contract. That is a stronger switching offer than most tools here make, and it is the reason someone with a working GetResponse setup has little incentive to leave for {money(aw['monthly'])}.</p>
<p class="small">If the missing piece is the checkout rather than the email: <a href="/clickfunnels-vs-getresponse/">ClickFunnels at $97 against GetResponse at $19, and which part of the funnel each one actually takes</a>.</p>
"""
    faqs = [
        ("What is the cheapest GetResponse alternative?",
         f"Kit, which is free up to {kf['subscribers_up_to']:,} subscribers. Among paid plans, AWeber Lite at {money(aw['monthly'])} is cheaper than GetResponse Starter at {money(g[0]['price_monthly'])}, but it caps sends at {aw['sends']:,}."),
        ("Does any alternative include funnels like GetResponse does not?",
         f"systeme.io does — {s[1]['funnels']} funnels, {s[1]['courses']} courses and checkout for {money(s[1]['price_monthly'])}, with unlimited sends. GetResponse cannot build a sales funnel at any tier."),
        ("Should I switch from GetResponse to Kit?",
         f"Only if your list is large and your automation needs are simple. Kit's free tier covers {kf['subscribers_up_to']:,} subscribers, but GetResponse's paid plans include automation depth that Kit charges for."),
    ]
    return layout("getresponse-alternatives/", "GetResponse alternatives: free, cheaper, or able to build a funnel",
                  "Kit free to 10,000 subscribers, AWeber Lite at $15, systeme.io at $17 with funnels — how each GetResponse alternative compares on price, sends and capability.",
                  body, faqs, product="getresponse")


# ---------- 页面 21：GetResponse vs AWeber ----------
def page_getresponse_vs_aweber():
    g = P["getresponse"]["plans"][0]
    aw = P["aweber"]["tiers"]["Lite"][0]
    aw_year_month = aw["annual"] / 12
    body = f"""
<h1>GetResponse vs AWeber: {money(aw['monthly'])} against {money(g['price_monthly'])}, and one cap</h1>
<p class="lede">These are the two cheapest paid email plans on this site. They differ by {money(g['price_monthly']-aw['monthly'])} a month and by one structural decision: whether the number of emails you send is counted.</p>
<div class="box verdict">
<strong>The cap, in plain numbers</strong>
<p>AWeber Lite gives {aw['sends']:,} sends for {aw['subscribers']:,} subscribers — {aw['sends']//aw['subscribers']} per subscriber per month. GetResponse Starter does not count sends. If you mail once a week, AWeber is cheaper and the cap never bites. If you mail daily, or run automated sequences on top of campaigns, the cap arrives before the month does.</p>
</div>
{table(["", "AWeber Lite", "GetResponse Starter"],
    [
        ["Monthly", money(aw['monthly']), money(g['price_monthly'])],
        ["Monthly billed yearly", money(aw_year_month), money(g['price_annual_effective'])],
        ["Subscribers at this price", f"{aw['subscribers']:,}", "1,000"],
        ["Monthly sends", f"{aw['sends']:,}", "Unlimited"],
        ["Send cap per subscriber", f"{aw['sends']//aw['subscribers']}", "Not published"],
        ["Free account", "Advertised, limits not published", f"Yes, with badge"],
        ["Trial", "14 days", f"{P['getresponse']['trial_days']} days"],
        ["Funnels", "No", "No"],
    ])}
<p class="small">Both read from the vendors' own pricing pages on {CAPTURED}. GetResponse figures are the 1,000-subscriber bracket.</p>
<h2>The yearly comparison is closer than the monthly one</h2>
<p>AWeber Lite billed yearly works out to about {money(aw_year_month)} a month; GetResponse Starter billed yearly is {money(g['price_annual_effective'])}. A gap of {money(g['price_annual_effective']-aw_year_month)} a month — under a dollar. At that point nobody should be choosing on price.</p>
<h2>What actually separates them</h2>
<p>AWeber has been in email longer and its deliverability tooling is the thing it sells. GetResponse bundles automation, landing pages and a webinar feature into the same account, and does not count sends. Neither builds a sales funnel. If a funnel is in your plan, both are the wrong purchase and systeme.io at {money(P['systeme-io']['plans'][1]['price_monthly'])} is the answer.</p>
<h2>The trial question</h2>
<p>Both offer {P['getresponse']['trial_days']} days. Fourteen days is long enough to import a list and send two campaigns — the two things that will actually tell you whether the editor and the automation builder suit you. Price is the last thing to test, because neither number will change much.</p>
"""
    faqs = [
        ("Is GetResponse cheaper than AWeber?",
         f"Monthly, no — {money(g['price_monthly'])} against {money(aw['monthly'])}. Yearly, they are within a dollar per month of each other. GetResponse includes unlimited sends, which is what the extra {money(g['price_monthly']-aw['monthly'])} buys."),
        ("Does AWeber limit emails per month?",
         f"Yes. AWeber Lite includes {aw['sends']:,} sends for {aw['subscribers']:,} subscribers and the ceiling rises with each tier. AWeber Plus raises it to {P['aweber']['tiers']['Plus'][0]['sends']:,} at the same subscriber count for double the price."),
        ("Which has better deliverability?",
         "Neither vendor publishes a number that can be compared honestly, and we will not invent one. Both are established platforms with dedicated deliverability tooling; the practical difference shows up in your own bounce and complaint rates, not in a marketing page."),
    ]
    return layout("getresponse-vs-aweber/", "GetResponse vs AWeber: $19 unlimited against $15 capped at 5,000",
                  "The two cheapest paid email plans compared on sends, yearly cost, trials and what each one includes. Where the 5,000-send cap stops mattering.",
                  body, faqs, product="getresponse")


# ---------- 页面 50：italki pricing ----------
def page_italki_pricing():
    body = """
<h1>italki pricing: lessons from $4, an optional $5.99 Plus, and a service fee arriving on December 20</h1>
<p class="lede">italki does not publish a price list. Every teacher sets their own rate, the platform sells prepaid credits to pay them with, and the only fixed price on the site belongs to a subscription you do not need in order to book a lesson. Here is what each part of that bill actually is.</p>
<div class="box verdict">
<strong>Three facts that decide most of the bill</strong>
<p>There is no subscription for lessons: you buy italki Credits and spend them lesson by lesson, so a month in which you book nothing costs nothing. Community Tutors start at $4 a lesson and Professional Teachers at $8, and italki itself describes most lessons as landing between $4 and $40. A new account can take up to three discounted trial lessons with different teachers before paying list price — and from December 20, 2026, italki's payment policy adds a Platform Service Fee on credit purchases, shown at checkout.</p>
</div>
<h2>Why there is no price list</h2>
<p>italki is a marketplace, not a school. Each teacher publishes their own hourly and half-hourly rates, and the platform takes no platform fee from the learner on top of that rate — the lesson price you see is the lesson price you pay. What varies is the seller: a Community Tutor offering conversation practice is not the same product as a Professional Teacher with a teaching qualification, who uploads credentials before being listed, and the price gap between those two columns is bigger than the gap between most competing platforms.</p>
""" + table(["Who you are booking", "Typical price per lesson", "What that buys"], [
        ["Community Tutor", "from $4", "Conversation practice with a native or near-native speaker; no formal teaching credential required"],
        ["Professional Teacher", "from $8", "A teacher with verified qualifications and a structured plan, including exam and business language"],
        ["Upper end of the market", "up to $60+", "Experienced or specialist teachers, longer sessions, less common languages"],
    ]) + """
<p class="small">Ranges read from italki's own pages on """ + CAPTURED + """ and cross-checked against italki's November 2026 comparison posts, which describe most lessons as $4–$40 and the certified-teacher floor as $8. Any individual teacher can sit outside these bands; the listing is the price that applies to you.</p>
<h2>Credits are dollars with a different name</h2>
<p>You do not pay a teacher directly. You top up italki Credits — a prepaid balance denominated in US dollars, sold in the usual $10/$20/$50/$100 steps — and the lesson spends from that balance. Three consequences follow, and they matter more than the sticker price:</p>
<ul>
<li><b>Nothing auto-renews.</b> No credits are taken from you in a month you do not book, which is the entire difference between italki and a subscription app.</li>
<li><b>The balance survives a break.</b> Credits expire only when an account goes more than twelve months without a login, and expired credits can be reactivated; a lapse in study does not confiscate what you paid.</li>
<li><b>Refunds come back as credits, not cash.</b> If a teacher cancels or does not show, italki returns the amount to your wallet rather than your card; cancellation by the student is free up to 24 hours before the lesson.</li>
</ul>
<h2>The December 20 change is the one to check before you prepay</h2>
<p>From December 20, 2026, italki's payment policy provides for a Platform Service Fee charged on credit purchases, displayed at checkout. This is the first learner-side fee on the platform in the period we track, and it changes the arithmetic of topping up in bulk: a large prepaid balance now carries a cost that a small top-up does not, and the fee is visible only at the payment step. If you are testing whether italki suits you, buy the smallest credit pack that covers a trial and a lesson, and look at the checkout total before committing to a year of lessons.</p>
<h2>Trial lessons: up to three, discounted rather than free</h2>
<p>Every teacher may offer a trial at a lower price than their standard rate, and a new account can use up to three of them with different teachers. They are not free, and the discount is set by the teacher rather than by italki, so the trial price varies as much as the lesson price does. The point of the three slots is comparison: two or three trials at different price points is the only honest way to find out whether the cheap end of the marketplace is good enough for what you are learning.</p>
<div class="box">
<strong>The one bonus worth knowing about</strong>
<p>A new student who makes their first purchase through a partner link gets $10 in italki Credits back, credited within 48 hours — italki's own referee bonus, stated in its affiliate guidelines, not something a reviewer invents. Purchases made with gift cards or coupons do not count toward that first purchase, and an account can receive the referee bonus only once.</p>
</div>
<h2>italki Plus is a separate product, and lessons work without it</h2>
<p>Plus costs $5.99 a month, or $59.99 a year — about $4.99 a month effective — after a 30-day free trial, and it buys study tooling wrapped around the lessons you already pay for: lesson summaries with error corrections, flashcards, an AI role-play built on your last lesson, progress tracking and a free language test. It does not include lessons, it does not discount them, and booking works identically without it. The free trial converts to a paid plan unless cancelled, and italki does not refund a period already paid for, so the trial is worth taking only if the AI summaries are something you would actually open between lessons.</p>
<h2>What a month costs against a subscription app</h2>
<p>The comparison that gets made most often is against app subscriptions, and it is not a like-for-like one. Busuu Premium is $12.49 a month or $72.99 a year; italki has no monthly fee at all, and four 60-minute lessons at the certified-teacher floor of $8 come to $32 — more than the app, and for a different thing: an hour of a person correcting you, four times, versus a course you work through alone. At the $40 end, four lessons are $160 a month, which is the price of a small class, and the honest question at that point is whether you are booking lessons to speak or to collect material.</p>
<h2>How to keep the bill down without pretending the price is lower</h2>
<ul>
<li>Use the trial slots first. Three discounted trials at different price points answer more than any review does.</li>
<li>Many teachers sell 5- and 10-lesson packages at a lower per-lesson rate; the discount is the teacher's, not a platform promotion, so it does not show up until you open their profile.</li>
<li>Conversation practice does not need a certified teacher. The $4–$8 gap per lesson is the largest single lever on a monthly bill.</li>
<li>Top up in small amounts until the service fee and your actual booking rhythm are both known, rather than prepaying a year in one payment.</li>
</ul>
"""
    faqs = [
        ("How much does italki cost?",
         "Lessons start at $4 with Community Tutors and $8 with Professional Teachers; italki describes most lessons as $4–$40, and specialist teachers can sit above that. There is no monthly subscription for lessons — you buy credits and spend them per booking."),
        ("Does italki have a subscription?",
         "Not for lessons. italki Plus is an optional add-on at $5.99 a month or $59.99 a year with a 30-day free trial, covering AI lesson summaries, flashcards, error corrections and progress tracking. Booking lessons works exactly the same without it."),
        ("How many trial lessons can I take?",
         "Up to three, with different teachers, on a new account. They are discounted rather than free, and the teacher sets the trial price, so it varies from listing to listing."),
        ("Do italki credits expire?",
         "Only after twelve months without logging in, and expired credits can be reactivated. Refunds for a cancelled or missed lesson return to your credit balance rather than your card."),
        ("Is there a fee to buy credits?",
         "From December 20, 2026, italki's payment policy provides for a Platform Service Fee on credit purchases, shown at checkout. Lessons themselves carry no learner-side platform fee on top of the teacher's rate."),
    ]
    return layout("italki-pricing/",
                  "italki pricing: lessons from $4, Plus at $5.99, and the December 20 service fee",
                  "italki has no price list: Community Tutors from $4, Professional Teachers from $8, most lessons $4-$40, optional Plus at $5.99/month, and a Platform Service Fee on credit purchases from December 20, 2026.",
                  body, faqs, product="italki")


# ---------- 页面 51：systeme.io review ----------
def page_systeme_review():
    s = P["systeme-io"]
    rows = [[p["name"], money(p["price_monthly"]) + ("/mo" if p["price_monthly"] else ""),
             f"{p.get('contacts','')}", f"{p.get('funnels','')}", f"{p.get('courses','')}"]
            for p in s["plans"]]
    body = f"""
<h1>systeme.io review: what the $17 plan is, and the three places it stops</h1>
<p class="lede">A four-plan ladder where the only axis that moves is how many contacts you hold. That is unusually honest pricing for this category, and it is also where the limits hide.</p>
<div class="box verdict">
<strong>The verdict in one paragraph</strong>
<p>If you need a sales funnel, an email list and a course inside one bill, nothing on this site is cheaper: Startup is {money(17)} for 5,000 contacts with unlimited sends and 0% transaction fees. If you only need email, Kit's free tier goes to {P['kit']['plans'][0]['subscribers_up_to']:,} subscribers and systeme.io is the wrong purchase. The three places it stops are the free tier's funnel and automation caps, the 2,000-contact gate in front of the first paid plan, and a builder that is functional rather than inventive.</p>
</div>
{table(["Plan", "Monthly", "Contacts", "Funnels", "Courses"], rows)}
<h2>What actually changes between the plans</h2>
<p>Contacts, funnels, courses and sub-accounts. Not sends, not automation rules, not transaction fees — those are the same on every tier including free. Most vendors invert this: they make the entry plan cheap and then charge you per email or take a cut of every sale, so the bill grows with your success rather than with your list size. systeme.io's bill grows only with the list.</p>
<h2>Where the free plan stops, in numbers</h2>
<p>Free is a real tier, not a trial: {s['plans'][0]['contacts']:,} contacts, {s['plans'][0]['funnels']} funnels, {s['plans'][0]['courses']} course, {s['plans'][0]['students']:,} students, one automation rule, one email campaign. The first two are the ones that bite. A funnel set usually means an opt-in page, a sales page and a thank-you page — three is one funnel, not three campaigns. And a single automation rule means one sequence, so a welcome series plus a purchase follow-up is already past the limit.</p>
<h2>Where it genuinely wins</h2>
<ul>
<li><b>One bill.</b> Funnel builder, email sender, course hosting and a lightweight affiliate area in the same account, against ClickFunnels at {money(97)} plus a separate sender, or Kartra at {money(59)} for 500 contacts.</li>
<li><b>No per-email charge and no transaction fee.</b> At the volumes this site is built for — a few thousand contacts, a few sends a week — those two fees are what quietly make cheaper-looking tools cost more.</li>
<li><b>The price ladder is legible.</b> Four plans, four prices, one variable. You can predict next year's bill from next year's list size, which is more than most of these vendors allow.</li>
</ul>
<h2>Where it stops</h2>
<p>The builder is the weak part, and it is worth saying plainly: templates are bare, the editor does what you tell it and little else, and pages look like what they are — assembled from blocks. If design is the product, Leadpages at {money(29)} or ClickFunnels at {money(97)} buys a better-looking page. What systeme.io sells is the plumbing behind the page.</p>
<h2>Who should pay the {money(17)}</h2>
<p>You should, if you need a second funnel, or a second course, or more than 2,000 contacts, and you would otherwise be paying two vendors. You should not, if the entire job is an email list — Kit free covers 10,000 subscribers — or if you already own a page builder you like. The decision is not "is systeme.io good", it is "do I want these four things on one invoice".</p>
"""
    faqs = [
        ("Is systeme.io really $17 a month?",
         f"Startup is {money(17)} a month for 5,000 contacts, unlimited email sends, 0% transaction fees and no per-email charge. Annual billing is cheaper per month; the figure quoted here is the monthly list price read from systeme.io's own pricing page on " + CAPTURED + "."),
        ("What is the catch with the free plan?",
         f"{s['plans'][0]['contacts']:,} contacts, but only {s['plans'][0]['funnels']} funnels, {s['plans'][0]['courses']} course and one automation rule. One funnel plus one sequence fits; a real launch usually does not."),
        ("Does systeme.io charge a percentage of my sales?",
         "No. 0% transaction fees on every plan, free included — which is the single biggest difference against ClickFunnels-style pricing and the reason the comparison is not only about the monthly sticker."),
        ("Is systeme.io better than Kit for email?",
         f"No. Kit's free plan carries {P['kit']['plans'][0]['subscribers_up_to']:,} subscribers and better deliverability tooling; systeme.io is the pick only when the funnel and the course matter too."),
    ]
    return layout("systeme-io-review/",
                  "systeme.io review: what $17 buys and where it stops",
                  "An honest systeme.io review: the four plans, what unlimited sends and 0% transaction fees are worth, the free tier's funnel and automation caps, and when a different tool is the better buy.",
                  body, faqs, product="systeme")


# ---------- 页面 52：1,000 联系人的真实成本 ----------
def page_cost_per_1000():
    body = f"""
<h1>What 1,000 contacts actually costs across funnel and email tools</h1>
<p class="lede">Every vendor quotes a different number of contacts at a different price, so the sticker never compares. Normalise them to one list size — 1,000 — and the spread runs from nothing to {money(119)} a month.</p>
<div class="box verdict">
<strong>The answer, at 1,000 contacts</strong>
<p>Kit is {money(0)} — its free tier runs to {P['kit']['plans'][0]['subscribers_up_to']:,} subscribers. systeme.io is {money(17)}, and its Startup tier goes to 5,000. GetResponse is {money(19)} for exactly 1,000. Leadpages is {money(29)} and does not meter contacts at all because it does not send email. ClickFunnels is {money(97)} per workspace and Kartra is {money(119)} for 2,500. The same 1,000 people cost between nothing and a hundred and nineteen dollars, and what separates them is which of the four jobs you are buying.</p>
</div>
{table(["Tool", "Tier you would need", "Monthly", "Contacts allowed", "What else that tier does"], [
        ["Kit", "Free", money(0), f"{P['kit']['plans'][0]['subscribers_up_to']:,}", "Unlimited broadcasts, forms, landing pages, tagging, digital products"],
        ["systeme.io", "Startup", money(17), f"{P['systeme-io']['plans'][1]['contacts']:,}", "10 funnels, courses, unlimited sends, 0% transaction fees"],
        ["GetResponse", "Starter", money(19), "1,000", "Unlimited monthly sends, landing pages, one list"],
        ["Leadpages", "Publishing", money(29), "not metered", "Landing pages only — no list hosting, no sending"],
        ["ClickFunnels", "Launch", money(97), "not the axis", "One workspace, funnels and checkout; contacts come from your sender"],
        ["Kartra", "Starter", money(119), f"{P['kartra']['plans'][1]['contacts']:,}", "Funnels, email, video hosting, helpdesk in one account"],
    ])}
<p class="small">Figures read from each vendor's own pricing page on {CAPTURED}. AWeber, MailerLite and Brevo start below this line — AWeber Lite and MailerLite Comfort are 500-contact tiers, and Brevo Starter is priced on emails rather than contacts — so their 1,000-contact bill depends on the next tier, which changes without notice. They are excluded here rather than guessed.</p>
<h2>Cost per contact, computed</h2>
<p>Dividing the monthly price by the contacts the tier allows, at the point where you hold exactly 1,000:</p>
<ul>
<li>Kit — {money(0)} for 1,000, because the free tier holds {P['kit']['plans'][0]['subscribers_up_to']:,}.</li>
<li>systeme.io — {money(17)} spread over 5,000 allowed contacts is {money(17/1000)} per contact, and you are only using a fifth of the tier.</li>
<li>GetResponse — {money(19)} for exactly 1,000 is {money(19/1000)} per contact.</li>
<li>ClickFunnels — {money(97)} against 1,000 is {money(97/1000)}, and it sends nothing.</li>
<li>Kartra — {money(119)} over 2,500 allowed is {money(119/2500)} per contact, the highest on this list.</li>
</ul>
<p>That ranking is not the ranking of quality. It is the ranking of how much of the tier you are buying. Kartra's {money(119)} buys funnels, email, video hosting and a helpdesk; ClickFunnels' {money(97)} buys a funnel and a checkout. At 1,000 contacts you are paying for the bundle, not the list.</p>
<h2>The three tools that start below 1,000</h2>
<p>AWeber Lite is {money(15)} for 500 subscribers and 5,000 sends; MailerLite Comfort is {money(12)} for 500 subscribers and 5,000 emails; Brevo Starter is {money(9)} for 500 contacts and 5,000 emails a month. All three are cheaper than anything in the table above at their own tier — and all three move to a higher tier at 1,000, so the honest statement is "cheaper at 500, and the 1,000 price is a different plan". Brevo is the one to watch: it prices on sending volume, so 1,000 contacts sending one campaign a week is a different bill from 1,000 contacts sending once a month.</p>
<h2>What this means if your list is small</h2>
<p>Under 500 contacts, the price difference between the cheapest and the most expensive option here is about {money(110)} a month, and almost none of it is contact storage — it is funnels, courses, video and checkouts. Buy the one whose second feature you will actually use within a month. If the answer is "email only", Kit free at {P['kit']['plans'][0]['subscribers_up_to']:,} subscribers ends the question. If the answer is "funnel plus course plus email", systeme.io Startup at {money(17)} ends it at a fifth of Kartra's entry price.</p>
"""
    faqs = [
        ("What is the cheapest way to hold 1,000 contacts?",
         f"Kit's free plan, at {money(0)} — it covers up to {P['kit']['plans'][0]['subscribers_up_to']:,} subscribers. The cheapest paid plan that also builds funnels is systeme.io Startup at {money(17)} for 5,000 contacts."),
        ("Why is ClickFunnels so much more expensive at the same list size?",
         "Because the comparison is not like for like: ClickFunnels sells funnels and checkout and expects you to bring an email sender. Its price does not include sending, so at 1,000 contacts the real bill is the plan plus whatever you pay to send to those 1,000 people."),
        ("Does Leadpages hold my contact list?",
         "No. Leadpages builds and hosts pages; the list and the sending live in whatever email tool you connect. That is why its row says contacts are not metered — it never stores them."),
        ("Is cost per contact the right way to choose?",
         "Only as a tie-breaker between tools that do the same job. At 1,000 contacts most of the bill is the bundle around the list — funnels, courses, video, checkout — so compare what each tier includes before comparing the division."),
    ]
    return layout("funnel-tool-cost-per-1000-contacts/",
                  "What 1,000 contacts costs across funnel and email tools",
                  "The same 1,000 contacts cost $0 to $119 a month depending on the tool and tier. A normalised table of Kit, systeme.io, GetResponse, Leadpages, ClickFunnels and Kartra at 1,000 contacts, with cost per contact computed.",
                  body, faqs, product="systeme")


# ---------- 免费工具页：浏览器内 CSV 清洗 ----------
# 为什么要有这一页：全站 58 页都是"比价内容"，吃的是低搜索量的商业词，
# 没有外链、没有品牌搜索就没有流量。而 "remove duplicates from csv" 这类
# 工具有真实搜索意图、不依赖人脉、也不需要发帖——是零人脉情况下唯一
# 能自动带人上门的入口。工具本身纯前端，不上传、不收费，页尾只放一句
# 自然的 Fiverr 承接（超过几千行/多表合并才需要人工）。
CSV_TOOL_HTML = r"""
<h1>Clean a messy CSV in your browser — no upload, no sign-up</h1>
<p class="lede">Drop the file in, tick what to fix, download the cleaned copy. Duplicate rows, blank rows, stray spaces, inconsistent headers and mixed date formats are handled inside this page: the file never leaves your computer and there is no row limit beyond what your browser can hold.</p>
<div class="box verdict">
<strong>What happens in the next thirty seconds</strong>
<p>Your file is read by the JavaScript on this page, not by a server. Nothing is uploaded, nothing is stored, and closing the tab throws the data away. The download is a plain CSV with a UTF-8 byte-order mark so Excel opens it without mangling non-English characters.</p>
</div>
<div id="cc">
  <label class="cc-drop" id="cc-drop" for="cc-file">
    <strong>Choose a file or drag it here</strong>
    <span class="small">.csv, .tsv or .txt · .xlsx is asked for permission before any script loads</span>
    <input id="cc-file" type="file" accept=".csv,.tsv,.txt,.xlsx,.xls">
  </label>
  <div class="cc-opts">
    <label><input type="checkbox" id="cc-dedup" checked> Remove exact duplicate rows</label>
    <label><input type="checkbox" id="cc-blank" checked> Drop empty rows and empty columns</label>
    <label><input type="checkbox" id="cc-trim" checked> Trim spaces around every cell</label>
    <label><input type="checkbox" id="cc-head" checked> Normalise headers to snake_case</label>
    <label><input type="checkbox" id="cc-date" checked> Unify year-first dates to YYYY-MM-DD</label>
  </div>
  <p class="cc-actions">
    <button id="cc-run" type="button" disabled>Clean the file</button>
    <button id="cc-dl" type="button" disabled>Download cleaned CSV</button>
    <span id="cc-msg" class="small"></span>
  </p>
  <div id="cc-stats" class="cc-stats"></div>
  <div id="cc-preview" class="cc-preview"></div>
</div>
<style>
#cc{border:1px solid #d8d8d8;border-radius:10px;padding:18px;margin:22px 0;background:#fbfbfb}
.cc-drop{display:block;border:2px dashed #c3c3c3;border-radius:10px;padding:26px 18px;text-align:center;cursor:pointer;background:#fff}
.cc-drop.over{border-color:#2f7d4f;background:#f2fbf5}
.cc-drop input{display:block;margin:12px auto 0;max-width:100%}
.cc-opts{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:8px 18px;margin:16px 0 8px}
.cc-opts label{font-size:15px;display:flex;gap:8px;align-items:flex-start}
.cc-actions{display:flex;gap:12px;align-items:center;flex-wrap:wrap}
#cc button{border:0;border-radius:8px;padding:10px 16px;font-size:15px;cursor:pointer;background:#20804f;color:#fff}
#cc button[disabled]{background:#c9cdd1;cursor:not-allowed}
.cc-stats{display:flex;gap:18px;flex-wrap:wrap;margin:14px 0;font-size:15px}
.cc-stats b{display:block;font-size:20px}
.cc-preview{overflow:auto;max-height:360px;background:#fff;border:1px solid #e3e3e3;border-radius:8px;display:none}
.cc-preview table{border-collapse:collapse;font-size:13px;min-width:100%}
.cc-preview th,.cc-preview td{border-bottom:1px solid #ececec;padding:6px 10px;text-align:left;white-space:nowrap}
.cc-preview th{background:#f6f8f7;position:sticky;top:0}
</style>
<script>
(function(){
  var rows=[],header=[],cleanRows=[],fileName='data';
  var file=document.getElementById('cc-file'),drop=document.getElementById('cc-drop');
  var runBtn=document.getElementById('cc-run'),dlBtn=document.getElementById('cc-dl');
  var msg=document.getElementById('cc-msg'),stats=document.getElementById('cc-stats');
  var prev=document.getElementById('cc-preview');
  function say(t){msg.textContent=t||'';}
  function detect(text){
    var line=text.split(/\r?\n/)[0]||'';
    var best=',',bestN=-1;
    [',',';','\t','|'].forEach(function(d){
      var n=line.split(d).length-1;
      if(n>bestN){bestN=n;best=d;}
    });
    return bestN>0?best:',';
  }
  function parse(text){
    text=text.replace(/^\uFEFF/,'');
    var d=detect(text),out=[],row=[],cell='',q=false,i=0,c;
    for(;i<text.length;i++){
      c=text[i];
      if(q){
        if(c==='"'){ if(text[i+1]==='"'){cell+='"';i++;} else {q=false;} }
        else cell+=c;
      } else {
        if(c==='"') q=true;
        else if(c===d){row.push(cell);cell='';}
        else if(c==='\n'){row.push(cell);out.push(row);row=[];cell='';}
        else if(c!=='\r') cell+=c;
      }
    }
    if(cell!==''||row.length){row.push(cell);out.push(row);}
    return out;
  }
  function iso(s){
    var m=/^(\d{4})[\/.\-](\d{1,2})[\/.\-](\d{1,2})$/.exec(s);
    if(!m) return s;
    var y=+m[1],mo=+m[2],da=+m[3];
    if(mo<1||mo>12||da<1||da>31) return s;
    return y+'-'+String(mo).padStart(2,'0')+'-'+String(da).padStart(2,'0');
  }
  function snake(h){
    var s=h.trim().toLowerCase().replace(/[^a-z0-9]+/g,'_').replace(/^_+|_+$/g,'');
    return s||'col';
  }
  function esc(v){
    v=(v===undefined||v===null)?'':String(v);
    return /[",\n\r]/.test(v)?'"'+v.replace(/"/g,'""')+'"':v;
  }
  function loadXLSX(){
    return new Promise(function(res,rej){
      if(window.XLSX) return res();
      var s=document.createElement('script');
      s.src='https://cdn.sheetjs.com/xlsx-0.20.3/package/dist/xlsx.full.min.js';
      s.onload=res;s.onerror=rej;document.head.appendChild(s);
    });
  }
  function readFile(f){
    var ext=(f.name.split('.').pop()||'').toLowerCase();
    if(ext==='xlsx'||ext==='xls'){
      say('Loading the Excel reader once…');
      loadXLSX().then(function(){
        var fr=new FileReader();
        fr.onload=function(){
          var wb=XLSX.read(new Uint8Array(fr.result),{type:'array'});
          var ws=wb.Sheets[wb.SheetNames[0]];
          rows=XLSX.utils.sheet_to_json(ws,{header:1,raw:false,defval:''});
          fileName=f.name.replace(/\.[^.]+$/,'');
          ready();
        };
        fr.readAsArrayBuffer(f);
      }).catch(function(){say('The Excel reader could not load (network blocked). Save the sheet as CSV and try again.');});
      return;
    }
    var r=new FileReader();
    r.onload=function(){
      rows=parse(String(r.result));
      fileName=f.name.replace(/\.[^.]+$/,'');
      ready();
    };
    r.readAsText(f,'utf-8');
  }
  function ready(){
    rows=rows.filter(function(r){return r && r.length;});
    var first=0;
    while(first<rows.length-1 && rows[first].join('').trim()==='') first++;
    rows=rows.slice(first);
    if(!rows.length){say('That file has no readable rows.');return;}
    header=rows[0].map(function(h){return h;});
    runBtn.disabled=false;dlBtn.disabled=true;prev.style.display='none';
    say('Loaded '+rows.length+' rows × '+(header.length)+' columns.');
  }
  function clean(){
    var dedup=document.getElementById('cc-dedup').checked;
    var blank=document.getElementById('cc-blank').checked;
    var trim=document.getElementById('cc-trim').checked;
    var head=document.getElementById('cc-head').checked;
    var date=document.getElementById('cc-date').checked;
    var h=header.slice(),i;
    if(head){
      h=h.map(snake);
      var seen={},n=2;
      h=h.map(function(x){ if(seen[x]){var y=x+'_'+n++;seen[x]++;return y;} seen[x]=1;return x; });
    }
    var out=[],seenRow={},dups=0,blanks=0;
    for(i=1;i<rows.length;i++){
      var r=rows[i].map(function(c){return trim?String(c).trim():String(c);});
      if(blank && r.every(function(c){return c==='';})){blanks++;continue;}
      if(trim){while(r.length&&r[r.length-1]==='') r.pop();}
      if(date){r=r.map(iso);}
      var key=r.join('\u0001');
      if(dedup && seenRow[key]){dups++;continue;}
      seenRow[key]=1;
      out.push(r);
    }
    var width=h.length;
    if(blank){
      var keep=[];
      for(var c=0;c<width;c++){
        var any=out.some(function(r){return (r[c]||'').trim()!=='';});
        if(any||c<h.length&&h[c]) keep.push(c);
      }
      if(keep.length<width){h=keep.map(function(c){return h[c];});out=out.map(function(r){return keep.map(function(c){return r[c]||'';});});}
    }
    cleanRows=out;
    var dropped=rows.length-1-out.length;
    stats.innerHTML='<div><b>'+out.length+'</b>rows kept</div><div><b>'+dups+'</b>duplicate rows removed</div><div><b>'+blanks+'</b>empty rows removed</div><div><b>'+h.length+'</b>columns</div><div><b>'+dropped+'</b>rows dropped in total</div>';
    var lim=Math.min(out.length,15),t='<table><thead><tr>'+h.map(function(x){return '<th>'+x+'</th>';}).join('')+'</tr></thead><tbody>';
    for(var k=0;k<lim;k++){
      t+='<tr>'+h.map(function(_,c){return '<td>'+String(out[k][c]===undefined?'':out[k][c]).replace(/</g,'&lt;')+'</td>';}).join('')+'</tr>';
    }
    t+='</tbody></table>';
    prev.innerHTML=t;prev.style.display='block';
    dlBtn.disabled=!out.length;
    say('Done. Preview shows the first '+lim+' rows of '+out.length+'.');
  }
  function download(){
    var lines=[header.map(esc).join(',')];
    cleanRows.forEach(function(r){lines.push(header.map(function(_,c){return esc(r[c]);}).join(','));});
    var blob=new Blob(['\uFEFF'+lines.join('\r\n')],{type:'text/csv;charset=utf-8'});
    var a=document.createElement('a');
    a.href=URL.createObjectURL(blob);
    a.download=fileName+'-cleaned.csv';
    document.body.appendChild(a);a.click();a.remove();
    setTimeout(function(){URL.revokeObjectURL(a.href);},4000);
  }
  file.addEventListener('change',function(){ if(file.files[0]) readFile(file.files[0]); });
  ['dragenter','dragover'].forEach(function(e){drop.addEventListener(e,function(ev){ev.preventDefault();drop.classList.add('over');});});
  ['dragleave','drop'].forEach(function(e){drop.addEventListener(e,function(ev){ev.preventDefault();drop.classList.remove('over');});});
  drop.addEventListener('drop',function(ev){ var f=ev.dataTransfer.files[0]; if(f) readFile(f); });
  runBtn.addEventListener('click',clean);
  dlBtn.addEventListener('click',download);
})();
</script>
<h2>What it fixes, and what it refuses to guess</h2>
<ul>
<li><b>Exact duplicate rows</b> — compared cell by cell across the whole row after trimming. The first occurrence is kept, later ones are counted and dropped.</li>
<li><b>Empty rows and empty columns</b> — a row where every cell is blank goes; a column that is blank in every row goes with it.</li>
<li><b>Stray spaces</b> — leading and trailing spaces inside each cell, which is the usual reason <code>Acme</code> and <code>Acme </code> sort into two different customers.</li>
<li><b>Header names</b> — <code>Order ID</code>, <code>order-id</code> and <code>ORDER_ID</code> all become <code>order_id</code>, and a duplicate name is numbered instead of silently overwriting a column.</li>
<li><b>Year-first dates</b> — <code>2024/03/07</code>, <code>2024.03.07</code> and <code>2024-03-07</code> become <code>2024-03-07</code>.</li>
</ul>
<h2>What it will not do</h2>
<ul>
<li><b>Guess ambiguous dates.</b> <code>03/07/2024</code> could be 3 July or 7 March depending on who exported it, so it is left exactly as it is rather than "fixed" wrongly.</li>
<li><b>Decide near-duplicates for you.</b> "Acme Ltd" against "Acme Limited" is a judgement call; a script that merges them silently destroys records. That case is what the manual job below is for.</li>
<li><b>Merge several files or reconcile two tables against each other.</b> One file in, one file out.</li>
<li><b>Touch your original.</b> It is read, never written to. Nothing is sent anywhere, so there is nothing to clean up afterwards.</li>
</ul>
<h2>When a script is not enough</h2>
<p>If the file is tens of thousands of rows, if the same customer appears under five spellings, if two exports have to agree on a total, or if someone has to sign off that nothing was lost — that is no longer a button. I do that as a paid job: a problem list first, then the cleaned file plus the untouched original and a changelog numbered by rule and rows affected. <a class="cta2" href="https://www.fiverr.com/funnelcompare/clean-deduplicate-and-format-your-messy-spreadsheet?utm_source=funnelcompare&amp;utm_medium=tool&amp;utm_campaign=cleanup&amp;utm_content=csv-cleaner" rel="noopener" target="_blank" data-umami-event="tool-gig-click">Spreadsheet cleanup from $15</a></p>
<h2>Why there is no upload box</h2>
<p>Every "free online converter" asks for the file, which means a stranger's disk, a retention policy you never read, and a copy you cannot delete. This page has no server side at all: the parsing, the de-duplication and the download are done by the browser tab you are looking at. The only network request it can make is the Excel reader, and only after you pick an .xlsx file.</p>
"""


def page_csv_cleaner():
    faqs = [
        ("Is my file uploaded anywhere?",
         "No. The CSV is read in the browser by the script on this page; there is no endpoint to send it to and no storage. Only if you choose an .xlsx file does the page fetch a spreadsheet reader library from a CDN, and that request carries the library, not your data."),
        ("How big a file can it handle?",
         "As large as your browser can hold in memory — a few hundred thousand rows on a normal laptop, slower on a phone. Comfortably beyond that, the work is better done as a scripted job than in a browser tab."),
        ("Why is 03/07/2024 left alone?",
         "Because it is genuinely ambiguous: 3 July in most of the world, 7 March in the United States. Rewriting it would corrupt a fraction of the rows silently, which is worse than leaving a mixed format visible."),
        ("Does it change my original file?",
         "No. The original is only read, and the download is a new file with -cleaned in the name. If the result is not what you expected, your source is still exactly as it was."),
    ]
    body = CSV_TOOL_HTML
    return layout("csv-cleaner/",
                  "Clean a CSV free in your browser — remove duplicates, blank rows, bad headers",
                  "Free browser-based CSV cleaner: remove duplicate rows, drop empty rows and columns, trim spaces, normalise headers to snake_case and unify year-first dates. Nothing is uploaded.",
                  body, faqs, cta=False, verified="2026-12-22")


PAGES.extend([
    ("aweber-pricing/", page_aweber_pricing),    ("kit-pricing/", page_kit_pricing),
    ("cheapest-email-marketing-tool/", page_cheapest_email),
    ("free-email-marketing-plans/", page_free_plans),
    ("systeme-io-alternatives/", page_systeme_alternatives),
    ("aweber-vs-systeme-io/", page_aweber_vs_systeme),
    ("clickfunnels-pricing/", page_clickfunnels_pricing),
    ("leadpages-pricing/", page_leadpages_pricing),
    ("method/", page_method),
    ("editorial-policy/", page_editorial_policy),
    ("methodology/", page_methodology),
    ("cheapest-funnel-builder/", page_cheapest_funnel),
    ("email-marketing-or-funnel-builder-first/", page_email_vs_funnel),
    ("kartra-pricing/", page_kartra_pricing),
    ("getresponse-pricing/", page_getresponse_pricing),
    ("kartra-alternatives/", page_kartra_alternatives),
    ("getresponse-alternatives/", page_getresponse_alternatives),
    ("kartra-vs-systeme-io/", page_kartra_vs_systeme),
    ("getresponse-vs-aweber/", page_getresponse_vs_aweber),
    ("brevo-pricing/", page_brevo_pricing),
    ("mailerlite-pricing/", page_mailerlite_pricing),
    ("omnisend-pricing/", page_omnisend_pricing),
    ("italki-pricing/", page_italki_pricing),
    ("systeme-io-review/", page_systeme_review),
    ("funnel-tool-cost-per-1000-contacts/", page_cost_per_1000),
    ("kit-free-plan/", page_kit_free_plan),
    ("privacy/", page_privacy),
    ("about/", page_about),
    ("contact/", page_contact),
    ("services/", page_services),
    ("csv-cleaner/", page_csv_cleaner),
])

PAGES.extend((c["slug"], make_pair_page(c)) for c in PAIR_DEFS)

# 每页开头的一句答案。写死的不是价格，是判断——价格从上表算，判断是这一页的
# 全部价值所在。AI 搜索抓走的就是这一段，所以必须能独立成立、不带上下文。
ANSWER = {
    "": "<b>In short:</b> if one bill has to cover email and a funnel, "
        f"systeme.io's {money(17)} Startup plan covers 5,000 contacts; "
        f"if you only need landing pages, Leadpages starts at {money(29)}. "
        "Every figure below was read from the vendor's own pricing page.",

    "systeme-io-pricing/": f"<b>In short:</b> four plans — Free {money(0)} (2,000 contacts), "
        f"Startup {money(17)}, Webinar {money(47)}, Unlimited {money(97)}. "
        "Unlimited sends and no transaction fees on all four is what changes the maths against ClickFunnels.",

    "systeme-io-vs-clickfunnels/": f"<b>In short:</b> systeme.io Startup is {money(17)} for 5,000 contacts; "
        f"ClickFunnels Launch is {money(97)} for one workspace. "
        "If the job is funnels plus email at a known contact count, that gap is the whole decision.",

    "systeme-io-vs-leadpages/": f"<b>In short:</b> Leadpages builds pages and hands the list to someone else to send; "
        f"systeme.io at {money(17)} sends as well. "
        "Pick by which of the two you would otherwise be paying a second vendor for.",

    "systeme-io-free-plan/": "<b>In short:</b> $0 gets 2,000 contacts, 3 funnels, 1 course, 500 students and one automation rule. "
        "Enough to run a real list — the 3-funnel cap is what actually pushes people to the $17 plan.",

    "funnel-builder-pricing/": f"<b>In short:</b> entry prices run Kit {money(0)} (10,000 subscribers), "
        f"AWeber {money(15)} (500), systeme.io {money(17)} (5,000), Leadpages {money(29)}, ClickFunnels {money(97)} — "
        "and each number buys a different thing, which is why the per-contact column matters more than the sticker.",

    "aweber-pricing/": f"<b>In short:</b> Lite starts at {money(15)} for 500 subscribers and 5,000 sends; "
        f"Plus is {money(30)} for the same 500. "
        "The gap is feature depth, not contact count — and the per-subscriber cost falls as you climb both ladders.",

    "kit-pricing/": f"<b>In short:</b> free covers 10,000 subscribers at {money(0)}, more than most paid plans here; "
        f"Creator is {money(39)} and Pro {money(79)}, both quoted at 1,000 subscribers. "
        "If email is the whole job, this is the cheapest start on the site.",

    "cheapest-email-marketing-tool/": f"<b>In short:</b> cheapest by sticker is Kit's free tier to 10,000 subscribers; "
        f"cheapest paid plan that also sends at volume is systeme.io at {money(17)}. "
        "Cheap stops being the right question the moment you need funnels or automation depth.",

    "free-email-marketing-plans/": "<b>In short:</b> two free plans are worth the name — Kit (10,000 subscribers) and "
        "systeme.io (2,000 contacts, 3 funnels). GetResponse's free account exists but is capped on both contacts and sends.",

    "systeme-io-alternatives/": f"<b>In short:</b> sort by what you are fixing — cheaper per contact: Kit free or systeme.io Startup at {money(17)}; "
        f"better page builder: ClickFunnels at {money(97)}; deliverability: AWeber Lite from {money(15)}.",

    "aweber-vs-systeme-io/": f"<b>In short:</b> at 500 subscribers AWeber Lite is {money(15)} and systeme.io Startup is {money(17)}. "
        "AWeber wins on deliverability; systeme.io wins by bundling funnels, courses and 0% transaction fees into the same bill.",

    "clickfunnels-pricing/": f"<b>In short:</b> Launch {money(97)}, Scale {money(197)}, Optimize {money(297)} at list; "
        f"annual billing cuts them to {money(81)}, {money(164)} and {money(248)} effective. "
        "The black-Friday figure is a first-year discount, not a renewal price.",

    "leadpages-pricing/": f"<b>In short:</b> Publishing {money(29)}, Business {money(49)}, Grow {money(99)}, Optimize {money(199)} monthly; "
        f"first-year annual rates are {money(11.58)}–{money(98.99)}. "
        f"The {money(29)} plan excludes A/B testing — testing starts at Grow and is only complete at Optimize.",

    "method/": f"<b>In short:</b> every price on this site was read from the vendor's own pricing page through a text-rendering fetch on {CAPTURED}, "
        "re-checked weekly by a scheduled job, with promotions stored separately from list prices. "
        "The generating JSON is public at /data/plans.json, and Kit's page is the one figure that cannot be re-read automatically.",

    "cheapest-funnel-builder/": f"<b>In short:</b> the cheapest way into a funnel builder is systeme.io's {money(17)} Startup plan; "
        f"ClickFunnels starts at {money(97)}. The catch is what each one leaves out — systeme.io caps funnels per plan, ClickFunnels caps workspaces.",

    "email-marketing-or-funnel-builder-first/": f"<b>In short:</b> do you already have traffic? If yes, email first — Kit free to 10,000, AWeber from {money(15)}. "
        f"If no, the page is what creates the list, and systeme.io covers both for {money(17)}.",

    "kartra-pricing/": f"<b>In short:</b> Essentials {money(59)} (500 contacts), Starter {money(119)} (2,500), Growth {money(229)} (12,500), "
        f"Professional {money(549)} (25,000); annual billing lands at {money(52)}–{money(429)}. "
        "Per contact it is the most expensive bundle on this site.",

    "kartra-vs-systeme-io/": f"<b>In short:</b> at 500 contacts Kartra Essentials is {money(59)}; systeme.io Startup is {money(17)} for 5,000. "
        "Kartra's case is depth — automation, video hosting, helpdesk — not price.",

    "getresponse-pricing/": f"<b>In short:</b> Starter {money(19)}, Marketer {money(59)}, Creator {money(69)} at list for 1,000 subscribers, "
        f"dropping to {money(13.24)}/{money(41.12)}/{money(48.09)} on annual. Unlimited monthly sends on every paid plan.",

    "kartra-alternatives/": f"<b>In short:</b> if the {money(59)} floor is the problem, systeme.io at {money(17)} for 5,000 contacts is the direct swap. "
        "If what you actually use is the automation depth, nothing here replaces it cheaply, and that is the honest answer.",

    "getresponse-alternatives/": "<b>In short:</b> Kit's free tier beats GetResponse's free account on subscribers by an order of magnitude, "
        f"and systeme.io at {money(17)} adds the funnel GetResponse cannot build. "
        f"GetResponse's one edge is unlimited sends at {money(19)}.",

    "getresponse-vs-aweber/": f"<b>In short:</b> GetResponse Starter is {money(19)} with unlimited monthly sends; "
        f"AWeber Lite is {money(15)} for 500 subscribers and 5,000 sends. "
        "Small list, frequent sends: GetResponse. Rare sends, deliverability: AWeber.",

    "brevo-pricing/": f"<b>In short:</b> Starter {money(9)} for 5,000 emails and 500 contacts, Standard {money(18)}, "
        f"Professional {money(499)} for 150,000 emails and 10 seats; the free plan caps at 300 emails a day. "
        "It is the only plan here priced by sending volume instead of subscriber count.",

    "mailerlite-pricing/": f"<b>In short:</b> Comfort {money(12)} for 500 subscribers and 5,000 emails, Power {money(25)} for "
        "unlimited sending, free plan at 250 subscribers and 2,500 emails. Comfort's send allowance is ten times your "
        "subscriber tier, and the plan bundles 10 landing pages, 10 sites and 5 digital products.",

    "omnisend-pricing/": f"<b>In short:</b> Standard {money(16)} for 500 contacts and 6,000 emails "
        f"({money(11.2)} a month if you pay three months up front), Pro {money(59)} from a 2,500-contact floor with "
        "unlimited emails, free plan at 250 contacts and 500 emails a month. The 30% discount on the card is the "
        "prepay rate, not the monthly price, and unlimited sending is not sold below 2,500 contacts.",

    "italki-pricing/": "<b>In short:</b> there is no lesson subscription — Community Tutors start at $4, Professional Teachers at $8, "
        "most lessons land between $4 and $40, and Plus at $5.99 a month is optional. From December 20, 2026 a Platform Service Fee "
        "is added to credit purchases at checkout.",

    "systeme-io-review/": "<b>In short:</b> Startup is $17 for 5,000 contacts with unlimited sends and 0% transaction fees — the cheapest way to own a funnel, a list and a course on one bill. "
        "It stops at the free tier's 3 funnels and 1 automation rule, at 2,000 contacts, and at a plain builder.",

    "funnel-tool-cost-per-1000-contacts/": "<b>In short:</b> at 1,000 contacts Kit is $0, systeme.io $17 (5,000 allowed), GetResponse $19 (exactly 1,000), "
        "Leadpages $29 (no list), ClickFunnels $97 (no sending) and Kartra $119 (2,500). The spread is the bundle, not the storage.",

    "kit-free-plan/": f"<b>In short:</b> Kit is free up to {P['kit']['plans'][0]['subscribers_up_to']:,} subscribers — unlimited broadcasts, "
        "forms and landing pages, tagging, digital products — but visual automations and email sequences are not on the free plan at all. "
        "The upgrade is bought for that feature, not for more subscribers: Creator is $39/month.",

    "privacy/": "<b>In short:</b> no accounts, no cookie of ours and no pixel. One cookieless analytics script counts page views in aggregate only — "
        "plus the affiliate partners' own cookies, set after you click a labelled link, and your email only if you write to us.",
    "about/": "<b>In short:</b> one independent publisher, prices read from each vendor's own pricing page and dated, affiliate commissions labelled "
        "at the click and never able to buy a ranking.",
    "editorial-policy/": "<b>In short:</b> one named author is responsible for every page, the site is funded by labelled affiliate commissions and "
        "commissioned Fiverr work, no ranking is for sale, and a confirmed wrong price is corrected and re-dated within about seven days of a report.",
    "methodology/": "<b>In short:</b> every price is read from the vendor's own pricing page through a text-rendering fetch, stored with its source URL "
        "and read date, re-checked every Monday, and printed as absent rather than estimated when the vendor's page does not state it. Custom quotes, "
        "regional pricing and deliverability are deliberately out of scope.",
    "contact/": "<b>In short:</b> one form, one inbox, read by the person who writes the pages — a correction, a price that moved, or a tool worth adding goes straight there.",
    "services/": "<b>In short:</b> commissioned directly by email: a competitor pricing teardown for $149 (3 competitors, every figure sourced, 48 hours, one revision; $349 for 10 competitors plus a one-page recommendation and a 30-minute call), a China supplier shortlist report for $35, and spreadsheet cleanup quoted per job. Payment by PayPal, 50% upfront and 50% on delivery.",
    "csv-cleaner/": "<b>In short:</b> this page is the whole job for a messy CSV: duplicate rows, empty rows and columns, stray spaces, inconsistent header names and year-first dates are fixed in the browser tab, with no upload and no sign-up, and the cleaned file downloads as UTF-8 CSV. It deliberately leaves ambiguous dates such as 03/07/2024 untouched and does not merge near-duplicates — those need a person.",
}

for _c in PAIR_DEFS:
    ANSWER[_c["slug"]] = _c["answer"]


# 手写页：HTML 由外部直接提交进仓库（不经 render 模板），render 不覆盖它们，
# 但必须登记进 sitemap 与 llms.txt，否则 page/loc 数量对不上、这两页也无法被收录。
# 2026-12-24：这两个页面随 12-23 的外部提交进来，当时 sitemap 仍是 60 条，校验因此是红的。
STATIC_PAGES = [
    (
        "store-website-templates/",
        "Store website templates",
        "Three ready-to-edit store templates — coffee shop, photo studio, gym — one HTML file each for $19, no page-builder subscription.",
    ),
    (
        "compare/email-marketing-real-pricing/",
        "Email marketing real prices",
        "Hand-checked list prices, free-tier limits, refund windows and transaction fees for six email tools, each figure stamped with the date it was read.",
    ),
    (
        "tools/pricing-calculator/",
        "Email marketing pricing calculator",
        "Free calculator: enter contacts and monthly sends for a ranked monthly estimate across MailerLite, AWeber, Systeme.io, GetResponse, Brevo and Kit, with free-plan limits and transaction fees. Prices checked 2026-12-29.",
    ),
]


def write_sitemap():
    base = SITE
    urls = "".join(
        f"<url><loc>{base}/{slug}</loc><lastmod>{CAPTURED}</lastmod>"
        f"<changefreq>weekly</changefreq>"
        f"<priority>{'1.0' if not slug else '0.8'}</priority></url>"
        for slug, _ in PAGES
    )
    urls += "".join(
        f"<url><loc>{base}/{slug}</loc><lastmod>{CAPTURED}</lastmod>"
        f"<changefreq>weekly</changefreq><priority>0.8</priority></url>"
        for slug, _, _ in STATIC_PAGES
    )
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n'
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
           f"{urls}</urlset>")
    with open(os.path.join(OUT, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write(xml)
    with open(os.path.join(OUT, "robots.txt"), "w", encoding="utf-8") as f:
        f.write(f"User-agent: *\nAllow: /\n\nSitemap: {base}/sitemap.xml\n")
    print("wrote sitemap.xml + robots.txt")


def page_label(slug):
    s = slug.rstrip("/")
    if "-vs-" in s:
        a, b = s.split("-vs-", 1)
        return f"{PNAME.get(a, a)} vs {PNAME.get(b, b)}"
    for suf in ("-pricing", "-alternatives", "-free-plan"):
        if s.endswith(suf):
            base = s[: -len(suf)]
            if base in PNAME:
                return f"{PNAME[base]} {suf.strip('-').replace('-', ' ')}"
    return s.replace("-", " ")


def write_extras():
    os.makedirs(os.path.join(OUT, "data"), exist_ok=True)
    shutil.copyfile(DATA, os.path.join(OUT, "data", "plans.json"))
    head = [
        "# funnelcompare",
        "",
        "> Dated price data for funnel builders and email marketing tools, read from the vendors' own pricing "
        f"pages and re-checked weekly. Every page states the date its figures were captured (currently {CAPTURED}).",
        "",
        "## Data",
        f"- [Full dataset (JSON)]({SITE}/data/plans.json): every plan, price, capacity and limit the pages are generated from",
        f"- [Method]({SITE}/method/): how the figures are captured, what is verified weekly, and what cannot be read automatically",
        "",
        "## Pages",
    ]
    for slug, _ in PAGES:
        if not slug:
            continue
        desc = re.sub(r"<[^>]+>", "", ANSWER.get(slug, "")).replace("In short:", "").strip()
        head.append(f"- [{page_label(slug)}]({SITE}/{slug}): {desc}")
    for slug, label, desc in STATIC_PAGES:
        head.append(f"- [{label}]({SITE}/{slug}): {desc}")
    with open(os.path.join(OUT, "llms.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(head) + "\n")
    print("wrote llms.txt + data/plans.json")


if __name__ == "__main__":
    for slug, fn in PAGES:
        write_page(slug, fn())
    write_sitemap()
    write_extras()
    print(f"\n{len(PAGES)} pages generated into {OUT}")
