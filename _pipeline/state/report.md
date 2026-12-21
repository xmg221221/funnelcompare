# 定价巡检 · 2026-12-21T13:50:25Z

- systeme — 页面内容有细微变动，价格点未变，不计变更
- clickfunnels — 无变化
- leadpages — 页面内容有细微变动，价格点未变，不计变更
- aweber — **价格点有变化**；新增价格 $12.50；消失价格 $12.49, $19.99
- kit — 被反爬拦截（正文只有 335 字节），需人工打开页面看一眼
- kartra — 无变化
- getresponse — 无变化
- brevo — 页面内容有细微变动，价格点未变，不计变更
- mailerlite — 页面内容有细微变动，价格点未变，不计变更
- omnisend — 首次建档，107 个价格点

## 需要人工确认

以下厂商的定价页里价格点真的变了。核对官方页面后，手工改 `_pipeline/data/plans.json`，再让流水线重跑一次即可。
- aweber → https://www.aweber.com/pricing.htm

## 页面有变动但价格点没变（不用处理）

- systeme → https://systeme.io/pricing
- leadpages → https://www.leadpages.com/pricing
- brevo → https://www.brevo.com/pricing/
- mailerlite → https://www.mailerlite.com/pricing

## 本次没拿干净的

- kit — 反爬拦截，值得手点一次；连续多周如此就换来源
