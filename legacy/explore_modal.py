"""Phase 1 - 弹窗 DOM 探查（先打开'添加物料申请单'，扫描所有可能容器）"""
import json
import time
from set_LoginAuth import get_active_tab, get_active_iframe

JS_OPEN = """
[...document.querySelectorAll('button')].forEach(b => {
  if (b.innerText.trim() === '添加物料申请单') b.click();
});
"""

JS_SCAN = """
function dump(root) {
  const out = [];
  // 通用 form-item
  root.querySelectorAll('.ant-form-item, .ant-row .ant-col').forEach(it => {
    const lab = it.querySelector('label, .ant-form-item-label');
    if (!lab) return;
    const txt = (lab.innerText || lab.textContent || '').trim();
    if (!txt || txt.length > 12) return;
    const req = !!it.querySelector('.ant-form-item-required');
    const inp = it.querySelector('input, textarea, .ant-select-selection-selected-value');
    out.push({label: txt, required: req, placeholder: inp ? (inp.placeholder || inp.title || '') : ''});
  });
  return out;
}
const r1 = dump(document);
const modals = document.querySelectorAll('.ant-modal-body, .ant-drawer-body');
const r2 = [];
modals.forEach(m => r2.push(...dump(m)));
return {
  modalsCount: modals.length,
  globalLabels: r1.slice(0, 60),
  modalLabels:  r2.slice(0, 60),
  modalText:    [...modals].map(m => (m.innerText || '').slice(0, 800))
};
"""

def main():
    tab = get_active_tab()
    iframe = get_active_iframe(tab)
    if not iframe:
        print("无 iframe"); return
    iframe.run_js(JS_OPEN)
    time.sleep(2)
    res_iframe = iframe.run_js(JS_SCAN) or {}
    res_main   = tab.run_js(JS_SCAN) or {}
    print("=== iframe 层 ===")
    print(json.dumps(res_iframe, ensure_ascii=False, indent=2)[:3000])
    print("\n=== main 层 ===")
    print(json.dumps(res_main, ensure_ascii=False, indent=2)[:3000])

    # 关闭弹窗
    iframe.run_js("""
    const c = document.querySelector('.ant-modal-close, .ant-drawer-close');
    if (c) c.click();
    """)


if __name__ == "__main__":
    main()
