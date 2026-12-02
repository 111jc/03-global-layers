"""Refresh the short result paragraph from released tables."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
d=json.loads((ROOT/"evidence/pilot/tables/summary.json").read_text(encoding="utf-8"))
r=next(v for v in d["core"] if v["baseline"]=="recent")
status=d["status"]["recent"]["final"]
label={"insufficient":"整体优势证据不足","meaningful_gain":"达到预注册优势门槛","degradation":"达到预注册退化判据"}[status]
if status=="insufficient" and r["acc_lo"]>.05:
    label="检索获益，整体优势证据不足"
text=(f"**小试结论为{label}。** 四步继续训练后，双时点布局在远距检索上为 {100*r['acc_method']:.2f}%，"
      f"最近时点为 {100*r['acc_baseline']:.2f}%。差为 {100*r['acc_diff']:+.2f} 个百分点"
      f"（95% 配对区间 [{100*r['acc_lo']:+.2f}, {100*r['acc_hi']:+.2f}]）。"
      f"PG-19 尾段 NLL 差为 {r['nll_diff']:+.4f} nat/token（95% 区间 [{r['nll_lo']:+.4f}, {r['nll_hi']:+.4f}]）。"
      f"盲测含 48 道独立题目与 12 本书；每个布局每个种子训练 2,048 个输入 token。")
p=ROOT/"README.md"
before,rest=p.read_text(encoding="utf-8").split("<!-- RESULT_START -->")
_,after=rest.split("<!-- RESULT_END -->")
p.write_text(before+"<!-- RESULT_START -->\n"+text+"\n<!-- RESULT_END -->"+after,encoding="utf-8")
