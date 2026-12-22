"""Build the H2 independent-holdout workbook from the committed JSON evidence."""
from __future__ import annotations
import json
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
ROOT = Path(__file__).resolve().parents[2]
S = json.loads((ROOT / "evals/formal_results/live_impact_holdout_summary.json").read_text(encoding="utf-8"))
R = json.loads((ROOT / "evals/agent_insight/live_impact_holdout_results.json").read_text(encoding="utf-8"))
OUT = ROOT / "docs/H2独立留出验证结果.xlsx"
NAVY, BLUE, TEAL, AMBER, PALE, WHITE = "14213D", "155EEF", "0F766E", "B45309", "F2F6FC", "FFFFFF"
thin = Side(style="thin", color="D9E2EC")
border = Border(left=thin, right=thin, top=thin, bottom=thin)
def header(ws, row, labels):
    for c, v in enumerate(labels, 1):
        cell = ws.cell(row, c, v); cell.font = Font(bold=True, color=WHITE, name="Microsoft YaHei", size=10)
        cell.fill = PatternFill("solid", fgColor=NAVY); cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True); cell.border = border
    ws.row_dimensions[row].height = 28
def title(ws, text, note):
    ws["A1"] = text; ws["A1"].font = Font(bold=True, size=16, color=NAVY, name="Microsoft YaHei")
    ws["A2"] = note; ws["A2"].font = Font(size=10, color="667085", name="Microsoft YaHei")
    ws.merge_cells("A1:H1"); ws.merge_cells("A2:H2")
wb = Workbook(); ws = wb.active; ws.title = "H2总览"; ws.sheet_view.showGridLines = False
title(ws, "H2 独立留出验证：100 道新题 × 4 个新场景", "冻结检测器后真实调用 500 次有效请求；新题/新修订在调用前提交；规则未看完 H2 后调整。")
ws["A4"] = "总体（400 对）"; ws["A4"].font = Font(bold=True, size=12, color=NAVY); ws.merge_cells("A4:H4")
o=S["overall"]; rows=[("指标","数值"),("配对","400（100 题 × 4 场景）"),("预期受影响",80),("高风险候选",81),("TP / FP / FN / TN","80 / 1 / 0 / 319"),("Precision",f'{o["precision"]*100:.2f}%'),("Recall",f'{o["recall"]*100:.2f}%'),("F1",f'{o["f1"]*100:.2f}%'),("Wilson 95% Precision","93.33%–99.78%"),("Wilson 95% Recall","95.42%–100%"),("题簇 bootstrap 95% Precision","96.05%–100%（20,000 次，seed 42）"),("有效模型调用","500（100 基线 + 400 新版）；另有 5 次 HTTP 502 重试后成功"),("Token","基线 156,714 + 新版 655,220 = 811,934；高风险新版 152,483；潜在省 76.73%（502,737）"),("耗时","基线 408.36 秒 + 新版 2,011.30 秒 = 2,419.66 秒")]
for i,(k,v) in enumerate(rows,5):
    a=ws.cell(i,1,k); b=ws.cell(i,2,v); a.border=b.border=border; a.font=Font(bold=True,name="Microsoft YaHei",size=10); b.font=Font(name="Microsoft YaHei",size=10); a.fill=PatternFill("solid",fgColor=PALE); ws.merge_cells(start_row=i,start_column=2,end_row=i,end_column=8)
ws["A21"]="分场景"; ws["A21"].font=Font(bold=True,size=12,color=NAVY); ws.merge_cells("A21:H21")
cols=["场景","预期受影响","高风险","TP","FP","FN","Precision","Recall","新版 Token","高风险新版 Token"]
for i,v in enumerate(cols,1): pass
# use 10 columns for scenario table
header(ws,22,cols)
for ri,s in enumerate(S["scenarios"],23):
    vals=[s["id"],s["expected_affected"],s["high_flagged"],s["true_positive"],s["false_positive"],s["false_negative"],s["precision"]*100/100,s["recall"],s["new_tokens"],s["high_new_tokens"]]
    for ci,v in enumerate(vals,1):
        c=ws.cell(ri,ci,s["precision"] if ci==7 else v); c.border=border; c.alignment=Alignment(horizontal="center" if ci>1 else "left"); c.font=Font(name="Microsoft YaHei",size=10); c.fill=PatternFill("solid",fgColor=WHITE if ri%2 else PALE)
    ws.cell(ri,7).number_format = "0.00%"; ws.cell(ri,8).number_format="0%"
ws["A29"]="口径与边界"; ws["A29"].font=Font(bold=True,size=12,color=NAVY); ws.merge_cells("A29:H29")
notes=[f'唯一 FP：H2-M21@R5（{S["quality_audit"]["false_positive_review"]["note"]}）', '80 个真阳性全部为 citation_changed + retrieval_changed；R4–R7 不包含删档/新增证据/冲突正例。', '质量：基线有答案 80/80 正确；无答案 19/20 拒答（H2-D25 错答）；受影响新版 76/80 生成、4 题保守不足；无答案场景对 77/80 拒答。', '限制：单人作者标注、单模型单轮；数据集 frozen_sha256=72d1c579…0d33；另有 5 次 502 重试。实际全量生成，节省为推算。']
for i,n in enumerate(notes,30):
    ws.cell(i,1,n); ws.merge_cells(start_row=i,start_column=1,end_row=i,end_column=8); ws.cell(i,1).alignment=Alignment(wrap_text=True,vertical="top"); ws.cell(i,1).font=Font(name="Microsoft YaHei",size=10,color="344054")
ws.column_dimensions["A"].width=28
for col in "BCDEFGHIJ": ws.column_dimensions[col].width=18
# details
wd=wb.create_sheet("H2逐题400"); title(wd,"H2 逐题明细：100 题 × R4–R7","同一条记录保留旧/新回答、引用摘要、Token、耗时、影响判定与预期标签；原始文件见 live_impact_holdout_results.json。")
cols2=["ID","场景","问题","预期受影响","高风险","原因","新版状态","新版回答"]
header(wd,4,cols2); ri=5
for q in R["records"]:
    for sid in ["R4","R5","R6","R7"]:
        c=q["scenarios"][sid]; vals=[q["id"],sid,q["question"],"是" if c["expected_impact"] else "否","high" if c["impact"]["priority"]=="high" else c["impact"]["priority"],", ".join(c["impact"]["reasons"]) or "—",c["new_response"]["answer_status"],c["new_response"]["answer"]]
        for ci,v in enumerate(vals,1):
            cell=wd.cell(ri,ci,v); cell.border=border; cell.alignment=Alignment(wrap_text=ci in (3,8),vertical="top"); cell.font=Font(name="Microsoft YaHei",size=9)
        ri+=1
for col,w in {"A":13,"B":8,"C":45,"D":12,"E":10,"F":30,"G":18,"H":70}.items(): wd.column_dimensions[col].width=w
wd.freeze_panes="C5"; wd.auto_filter.ref=f"A4:H{ri-1}"
wb.save(OUT); print("saved",OUT,OUT.stat().st_size,"bytes; rows",ri-5)
