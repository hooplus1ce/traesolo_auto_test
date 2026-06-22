"""
Phase 1 - 深度补采：
1) 审批状态枚举（点击审批状态运算符=等于的下拉框）
2) 商品采购方式枚举
3) 点击"添加物料申请单"按钮，采集弹窗表单字段
4) 状态分布统计
"""

import json
import time
from loguru import logger
from set_LoginAuth import (
    get_active_tab,
    get_active_iframe,
)


JS_DISTRIBUTION = """
const r = window._vtable.records || [];
const f = (k) => {
  const m = {};
  r.forEach(rec => {
    const v = (rec[k] != null && rec[k] !== '') ? String(rec[k]) : '(空)';
    m[v] = (m[v] || 0) + 1;
  });
  return m;
};
return {
  approvalStatusText: f('approvalStatusText'),
  purchaseWayText:   f('purchaseWayText'),
  contractWorkType:  f('contractWorkType'),
  unit:              f('unit'),
  warehouseName:     f('warehouseName'),
};
"""


JS_GET_FORM_FIELDS = """
// 采集弹窗表单字段（label + 必填 + 输入提示）
const items = document.querySelectorAll('.ant-modal .ant-form-item, .ant-drawer .ant-form-item');
return [...items].map(it => {
  const labelEl = it.querySelector('.ant-form-item-label label, label');
  const required = !!it.querySelector('.ant-form-item-required, [required]');
  const input = it.querySelector('input, textarea, .ant-select-selection-selected-value');
  return {
    label: labelEl ? (labelEl.innerText || labelEl.textContent || '').trim() : '',
    required,
    placeholder: input ? (input.placeholder || input.title || '') : ''
  };
}).filter(f => f.label);
"""


def main():
    tab = get_active_tab()
    iframe = get_active_iframe(tab)
    if not iframe:
        logger.error("未能获得 iframe，请确保物料申请单页面已打开")
        return

    # 1) 数据分布
    dist = iframe.run_js(JS_DISTRIBUTION) or {}
    print("\n[A] 关键字段分布：")
    print(json.dumps(dist, ensure_ascii=False, indent=2))

    # 2) 点击"添加物料申请单"按钮，弹出表单
    iframe.run_js("""
    [...document.querySelectorAll('button')].forEach(b => {
      if (b.innerText.trim() === '添加物料申请单') b.click();
    });
    """)
    time.sleep(2)

    # 在父 tab 上检查模态/抽屉是否在主 document
    add_form_iframe = iframe.run_js(JS_GET_FORM_FIELDS) or []
    add_form_main = tab.run_js(JS_GET_FORM_FIELDS) or []
    add_form = add_form_iframe if add_form_iframe else add_form_main

    print(f"\n[B] 添加物料申请单 弹窗字段（{len(add_form)}）：")
    for f in add_form:
        flag = "★必填" if f.get("required") else ""
        print(f"   - {f['label']:14s} {flag} 占位={f['placeholder']}")

    # 截图保存
    try:
        tab.get_screenshot(path=".", name="add_material_app_modal.png", full_page=True)
        logger.info("弹窗截图已保存：add_material_app_modal.png")
    except Exception as e:
        logger.warning(f"截图失败：{e}")

    # 关闭弹窗
    iframe.run_js("""
    const close = document.querySelector('.ant-modal-close, .ant-drawer-close');
    if (close) close.click();
    [...document.querySelectorAll('button')].forEach(b => {
      const t = b.innerText.trim();
      if (t === '取消' || t === '关闭') b.click();
    });
    """)
    time.sleep(1)

    # 落盘
    with open("material_app_meta_ext.json", "w", encoding="utf-8") as fp:
        json.dump(
            {"distribution": dist, "add_form_fields": add_form},
            fp,
            ensure_ascii=False,
            indent=2,
        )
    logger.info("已保存 material_app_meta_ext.json")


if __name__ == "__main__":
    main()
