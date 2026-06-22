"""
Excel 测试用例生成模板
=====================

使用方式：
1. 修改顶部 4 个可配置变量为实际项目值
2. 在 `test_cases` 列表中填入实际用例数据（每行 18 字段，与 HEADERS_18 顺序一致）
3. 直接执行：python excel_template.py
   或在持久 Python kernel 中执行整个脚本

输出：
- 当前目录下生成 `测试用例_{MODULE_NAME}_{YYYY-MM-DD}.xlsx`
- 含 2 个 Sheet：测试用例（主）+ 测试数据（3 个子表）
"""

# ============================================================
# 可配置变量 — Phase 4 执行时按实际项目修改
# ============================================================
ENTERPRISE_PREFIX = "NB"                  # 企业名称缩写，用例编号前缀
DEFAULT_AUTHOR    = "Hooplus1ce"          # 默认编写人
MODULE_NAME       = "采购管理_物料申请单"  # 按实际模块名调整，用于文件命名
OUTPUT_DIR        = "."                   # 输出目录，可改为绝对路径
# ============================================================

import os
import sys
from datetime import date

# 依赖检查与自动安装
try:
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
except ImportError:
    import subprocess
    result = subprocess.run(
        [sys.executable, "-m", "uv", "pip", "install", "openpyxl"],
        capture_output=True, text=True
    )
    if result.returncode != 0:
        subprocess.run(
            [sys.executable, "-m", "uv", "pip", "install", "openpyxl", "--system"],
            check=True
        )
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

wb = openpyxl.Workbook()

# ===================== Sheet 1: 测试用例 =====================
ws1 = wb.active
ws1.title = "测试用例"

# 列顺序严格对齐参考 skill §9.2:
# A 用例编号 | B 用例标题 | C 优先级 | D 验证点 | E 一级模块 | F 二级模块
# G 测试类型 | H 功能 | I 前置条件 | J 测试步骤 | K 测试数据 | L 预期结果
# M 测试结果 | N 执行人 | O 执行时间 | P 编写人 | Q 编写时间 | R 备注
HEADERS_18 = [
    "用例编号", "用例标题", "优先级", "验证点",
    "一级模块", "二级模块", "测试类型", "功能",
    "前置条件", "测试步骤", "测试数据", "预期结果",
    "测试结果", "执行人", "执行时间", "编写人", "编写时间", "备注"
]
ws1.append(HEADERS_18)

header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
header_font = Font(bold=True, color="FFFFFF", size=11, name="微软雅黑")
thin_border = Border(
    left=Side(style="thin"),  right=Side(style="thin"),
    top=Side(style="thin"),   bottom=Side(style="thin")
)

for cell in ws1[1]:
    cell.fill      = header_fill
    cell.font      = header_font
    cell.alignment = Alignment(horizontal="center", vertical="center")
    cell.border    = thin_border

PRIORITY_STYLES = {
    "P0": (PatternFill(start_color="FFD2D2", end_color="FFD2D2", fill_type="solid"),
           Font(bold=True, color="9C0006", size=10)),
    "P1": (PatternFill(start_color="FFE8D0", end_color="FFE8D0", fill_type="solid"),
           Font(bold=True, color="9C6500", size=10)),
    "P2": (PatternFill(start_color="FFF5C0", end_color="FFF5C0", fill_type="solid"),
           Font(bold=True, color="806000", size=10)),
    "P3": (PatternFill(start_color="DCE6F1", end_color="DCE6F1", fill_type="solid"),
           Font(bold=True, color="1F497D", size=10)),
}

def apply_priority_style(cell):
    style = PRIORITY_STYLES.get(cell.value)
    if style:
        cell.fill, cell.font = style

# ============================================================
# test_cases — AI 在 Phase 4 填入实际用例数据
# 格式：每行 18 个字段，对应 HEADERS_18 顺序：
# [用例编号, 用例标题, 优先级, 验证点, 一级模块, 二级模块, 测试类型, 功能,
#  前置条件, 测试步骤, 测试数据, 预期结果,
#  测试结果, 执行人, 执行时间, 编写人, 编写时间, 备注]
# 多行内容用 \n 连接，导出后自动换行显示
# ============================================================
test_cases = [
    # 示例（实际使用时替换为真实数据）：
    # [
    #     f"{ENTERPRISE_PREFIX}_RKSHR_001",          # 用例编号
    #     "正常收货流程—完整填写必填项提交成功",        # 用例标题
    #     "P1",                                       # 优先级
    #     "填写全部必填字段后提交，单据状态变为已完成且库存正确增加",  # 验证点
    #     "仓储管理", "入库收货", "功能测试", "新增",   # 一级模块~功能
    #     "1. 仓库WH001已启用\n2. 供应商SUP001已激活\n3. 物料MT001已录入\n4. 采购单PO20260618-001剩余量=100",  # 前置条件
    #     "1. 登录系统，进入「仓储管理→入库收货」\n2. 点击「新建」\n3. 选择仓库WH001\n4. 选择供应商SUP001\n5. 添加物料MT001，数量100\n6. 关联采购单PO20260618-001\n7. 点击「提交」",  # 测试步骤
    #     "仓库编码:WH001\n供应商编码:SUP001\n物料编码:MT001\n收货数量:100\n采购单号:PO20260618-001\n采购单剩余量:100",  # 测试数据
    #     "1. 页面显示「操作成功」\n2. 收货单状态变为「已完成」\n3. MT001在WH001库存增加100\n4. 采购单剩余未到货量变为0\n5. 操作日志记录提交人和时间",  # 预期结果
    #     "", "", "", DEFAULT_AUTHOR, date.today().isoformat(), ""  # 测试结果~备注
    # ],
]

for row_data in test_cases:
    ws1.append(row_data)
    row_idx = ws1.max_row
    for cell_idx, cell in enumerate(ws1[row_idx], 1):
        cell.border = thin_border
        if cell_idx in (2, 4, 9, 10, 11, 12):  # B/D/I/J/K/L 列左对齐（多行文本列）
            cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
        else:
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

# 列宽对齐参考 skill §9.2 最小列宽
COL_WIDTHS = [18, 42, 12, 42, 18, 18, 18, 12, 42, 42, 42, 42, 10, 10, 12, 12, 12, 0]
for i, w in enumerate(COL_WIDTHS, 1):
    ws1.column_dimensions[chr(64 + i)].width = w

ws1.freeze_panes = "E2"  # 冻结前 4 列（A~D）和首行

# ===================== Sheet 2: 测试数据 =====================
ws2 = wb.create_sheet(title="测试数据")

section_fill = PatternFill(start_color="D9E2F3", end_color="D9E2F3", fill_type="solid")
section_font = Font(bold=True, size=11, name="微软雅黑")
header2_font = Font(bold=True, size=10,  name="微软雅黑")

def write_section(ws, start_row, title, headers, data_rows):
    col_count = len(headers)
    title_cell = ws.cell(row=start_row, column=1, value=title)
    title_cell.font      = section_font
    title_cell.fill      = section_fill
    title_cell.alignment = Alignment(vertical="center")
    ws.merge_cells(start_row=start_row, start_column=1,
                   end_row=start_row,   end_column=col_count)
    for c in range(1, col_count + 1):
        cell = ws.cell(row=start_row, column=c)
        cell.fill   = section_fill
        cell.border = thin_border
    hdr_row = start_row + 1
    for c, h in enumerate(headers, 1):
        cell = ws.cell(row=hdr_row, column=c, value=h)
        cell.font      = header2_font
        cell.border    = thin_border
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for r_offset, row_data in enumerate(data_rows, 1):
        for c_idx, val in enumerate(row_data, 1):
            cell = ws.cell(row=hdr_row + r_offset, column=c_idx, value=val)
            cell.border    = thin_border
            cell.alignment = Alignment(vertical="center", wrap_text=True)
    return hdr_row + 1 + len(data_rows) + 2

row = 1
row = write_section(ws2, row,
    "3.1 测试数据配置",
    ["序号", "系统编号", "一级模块", "二级模块", "功能",
     "用例标题", "优先级", "测试类型", "编写人", "编写日期"],
    []
)
row = write_section(ws2, row,
    "3.2 预置基础字段定义",
    ["字段名称", "字段类型", "对应示例数据", "输入格式", "说明"],
    []
)
row = write_section(ws2, row,
    "3.3 测试用例输入设计数据对照表",
    ["用例临时编号", "测试字段", "输入数据值", "字段类型", "预期校验与拦截结果"],
    []
)

# ===================== 保存文件 =====================
filename = f"测试用例_{MODULE_NAME}_{date.today().isoformat()}.xlsx"
os.makedirs(OUTPUT_DIR, exist_ok=True)
filepath = os.path.join(OUTPUT_DIR, filename)

try:
    wb.save(filepath)
    print(f"✅ 已生成: {os.path.abspath(filepath)}")
except PermissionError:
    fallback = os.path.join(".", filename)
    wb.save(fallback)
    print(f"⚠️  写入 {OUTPUT_DIR} 权限不足，已降级保存至: {os.path.abspath(fallback)}")
