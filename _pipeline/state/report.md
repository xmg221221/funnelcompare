# 定价巡检 · 2026-12-07T17:54:46Z

- systeme — 无变化
- clickfunnels — 无变化
- leadpages — **价格点有变化**；新增价格 $11.58, $19.58, $59, $98.99, $138.99, $234.98, $319, $707.97, $1,187.92；消失价格 无
- aweber — **价格点有变化**；新增价格 $12.49, $19.99；消失价格 $12.50
- kit — 被反爬拦截（正文只有 307 字节），需人工打开页面看一眼
- kartra — 无变化
- getresponse — 无变化
- brevo — 页面内容有细微变动，价格点未变，不计变更
- mailerlite — 页面内容有细微变动，价格点未变，不计变更

## 需要人工确认

以下厂商的定价页里价格点真的变了。核对官方页面后，手工改 `_pipeline/data/plans.json`，再让流水线重跑一次即可。
- leadpages → https://www.leadpages.com/pricing
- aweber → https://www.aweber.com/pricing.htm

## 页面有变动但价格点没变（不用处理）

- brevo → https://www.brevo.com/pricing/
- mailerlite → https://www.mailerlite.com/pricing

## 本次没拿干净的

- kit — 反爬拦截，值得手点一次；连续多周如此就换来源
