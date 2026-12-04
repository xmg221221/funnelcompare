"""判断这次巡检值不值得开一个 issue。

两条门槛：报告必须是本次跑出来的（否则抓取失败会把上周结论再发一遍），
且确实有厂商定价页发生了变化。有则退出码 0，供 workflow 里 if 使用。
"""
import datetime
import json
import os
import sys

STATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "state")
PATH = os.path.join(STATE, "changed.json")

if not os.path.exists(PATH):
    print("没有巡检结果")
    sys.exit(1)

with open(PATH, encoding="utf-8") as f:
    data = json.load(f)

today = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
if not str(data.get("checked", "")).startswith(today):
    print("报告不是本次生成的，跳过")
    sys.exit(1)

changed = data.get("changed", [])
if not changed:
    print("全部无变化")
    sys.exit(1)

print("本周有变更：%s" % ", ".join(changed))
sys.exit(0)
