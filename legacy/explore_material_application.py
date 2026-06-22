"""
Phase 1 探索脚本 — 采购管理-物料申请单 自由探索分析
1) 通过 set_LoginAuth 自动登录注入 Cookie
2) 进入 物料申请单 菜单
3) 切换内联模式 + 展开筛选条件
4) 绑定 VTable 实例，导出列、筛选、按钮、状态分布
"""

import json
import time
from loguru import logger
from set_LoginAuth import (
    get_active_tab,
    set_tab_cookies,
    go_to_tab,
    get_active_iframe,
    expand_operation,
    click_search_button,
    is_loading_complete,
    get_loaded_vtable,
    load_vtable_data,
)
from fast_vtable_helper import FastVTableHelper


def collect_top_buttons(iframe) -> list[str]:
    """采集页面顶部操作按钮文字"""
    js = """
    return [...document.querySelectorAll('button')]
        .map(b => (b.innerText || '').trim())
        .filter(t => t && t.length <= 12);
    """
    return iframe.run_js(js) or []


def collect_filter_fields(iframe) -> list[dict]:
    """采集已展开的筛选字段（字段名 + 当前运算符 + 占位符）"""
    js = """
    const rows = document.querySelectorAll('.legions-pro-quick-filter-row .ant-col-xs-24');
    return [...rows].map(row => {
      const selects = row.querySelectorAll('.ant-select-selection-selected-value');
      const input = row.querySelector('input');
      return {
        field: selects[0] ? selects[0].title : '',
        op:    selects[1] ? selects[1].title : '',
        placeholder: input ? input.placeholder : ''
      };
    }).filter(f => f.field || f.op);
    """
    return iframe.run_js(js) or []


def collect_columns(iframe) -> list[dict]:
    """采集 VTable 全部列定义（title/field/editor/cellType）"""
    js = """
    return (window._vtable.columns || []).map(c => ({
      title: c.title,
      field: c.field,
      editor: c.editor ? (c.editor.type || 'string') : null,
      cellType: c.cellType || null,
      width: c.width || null
    }));
    """
    return iframe.run_js(js) or []


def analyze_records(iframe) -> dict:
    """读取 records 并分析关键字段分布"""
    js = """
    const r = window._vtable.records || [];
    const dist = {};
    const collect = (key) => {
      const m = {};
      r.forEach(rec => {
        const v = (rec[key] != null && rec[key] !== '') ? String(rec[key]) : '(空)';
        m[v] = (m[v] || 0) + 1;
      });
      return m;
    };
    return {
      total: r.length,
      first: r[0] || null,
      keys:  r[0] ? Object.keys(r[0]) : [],
      sample3: r.slice(0, 3),
    };
    """
    try:
        return iframe.run_js(js) or {}
    except Exception as e:
        logger.warning(f"records 读取失败: {e}")
        return {}


def main():
    logger.info("===== Phase 1 物料申请单探索开始 =====")
    tab = get_active_tab()
    tab = set_tab_cookies(tab)
    time.sleep(1)

    # 进入 物料申请单 菜单
    go_to_tab(tab, "物料申请单")
    time.sleep(2)

    iframe = get_active_iframe(tab)
    if not iframe:
        logger.error("未能进入物料申请单 iframe")
        return

    # 切换内联模式 + 展开筛选条件
    expand_operation(iframe)
    time.sleep(1.0)

    # 采集顶部操作按钮
    btns = collect_top_buttons(iframe)
    print("\n[1] 顶部按钮：")
    print(json.dumps(btns, ensure_ascii=False, indent=2))

    # 采集筛选字段
    filters = collect_filter_fields(iframe)
    print(f"\n[2] 筛选字段（{len(filters)}）：")
    for f in filters:
        print(f"   - {f['field']:14s} 运算符={f['op']:8s} 占位={f['placeholder']}")

    # 触发查询，加载 VTable 数据
    click_search_button(iframe)
    is_loaded = is_loading_complete(iframe)
    if not is_loaded:
        logger.warning("VTable 加载超时")

    vtable = FastVTableHelper()
    vtable = get_loaded_vtable(vtable, iframe)
    if vtable:
        load_vtable_data(vtable, is_loaded)

        # 采集列定义
        cols = collect_columns(iframe)
        print(f"\n[3] VTable 列定义（{len(cols)}）：")
        for c in cols:
            tag = []
            if c.get("editor"):
                tag.append(f"📝{c['editor']}")
            if c.get("cellType"):
                tag.append(f"[{c['cellType']}]")
            print(f"   - {c['title']:14s} field={c['field']:30s} {' '.join(tag)}")

        # 分析数据样本
        rec_info = analyze_records(iframe)
        print("\n[4] 数据样本：")
        print(f"   总记录: {rec_info.get('total')}")
        print(f"   字段key: {rec_info.get('keys')}")
        sample = rec_info.get("sample3", [])
        for i, rec in enumerate(sample, 1):
            print(f"   样本{i}: {json.dumps(rec, ensure_ascii=False)[:300]}")

        # 落盘原始字段，供后续 Phase 2 用例设计
        with open("material_app_meta.json", "w", encoding="utf-8") as f:
            json.dump(
                {
                    "buttons": btns,
                    "filters": filters,
                    "columns": cols,
                    "sample": rec_info,
                },
                f,
                ensure_ascii=False,
                indent=2,
            )
        logger.info("元数据已保存到 material_app_meta.json")

    logger.info("===== Phase 1 探索完成 =====")


if __name__ == "__main__":
    main()
