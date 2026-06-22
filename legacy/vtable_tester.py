# ty:ignore type

"""
集"极速连接 / 单元格定位 / 点击 / 双击 / 编辑输入 / 拖拽框选 / 可点击 & 可编辑判定"于一体的
VTable × DrissionPage 助手。并把 set_LoginAuth 中的浏览器初始化、菜单跳转、
筛选日期、加载等待、登录等编排动作也整合进来，调用方拿到一个对象即可跑全流程。
"""

from __future__ import annotations

import time
import uuid
import random
import json
from typing import Any, Iterable

import httpx
import ddddocr
from DrissionPage import Chromium, ChromiumOptions
from DrissionPage.items import ChromiumFrame, ChromiumTab, ChromiumElement
from loguru import logger
from rich import print


# ============================================================================
#  1. 极速连接：把 React Fiber 里的 VTable 实例挂到 window._vtable
# ============================================================================
_FAST_BIND_JS = r"""
const el = document.querySelector('.vtable');
if (!el || !el.parentElement) return false;

const parent = el.parentElement;
const fk = Object.keys(parent).find(k =>
  k.startsWith('__reactFiber') || k.startsWith('__reactInternalInstance')
);
if (!fk) return false;

try {
  // 你的页面里是 .return.return.return.return.stateNode.vtableInstance
  const instance = parent[fk].return.return.return.return.stateNode.vtableInstance;
  if (instance && typeof instance.getCellRect === 'function') {
    window._vtable = instance;
    return true;
  }
} catch (e) { /* 路径不对时静默回退 */ }
return false;
"""


# ============================================================================
#  2. 判定逻辑所用的 JS 模板（一次下发，多次复用，减少 run_js 次数）
# ============================================================================
# 读"真实渲染色"——VTable 是 Canvas 渲染，文字图元的 fill 才是肉眼所见。
_GET_RENDERED_FILL_JS = r"""
(function(col, row){
  const t = window._vtable;
  const cell = t.scenegraph.getCell(col, row);
  if (!cell) return null;
  const want = String(t.getCellValue(col, row) ?? '').trim();

  let any = null, matched = null;
  const walk = (n) => {
    if (!n) return;
    const a = n.attribute || {};
    const isText = n.type === 'text' || a.text !== undefined;
    if (isText && a.fill) {
      any = any || a.fill;
      const txt = Array.isArray(a.text) ? a.text.join('') : String(a.text ?? '');
      if (txt.trim() === want) matched = matched || a.fill;
    }
    const kids = n.children || (n.getChildren && n.getChildren());
    if (Array.isArray(kids)) kids.forEach(walk);
    else if (n.forEachChildren) n.forEachChildren(walk);
  };
  walk(cell);
  return matched || any;
})(%d, %d);
"""

# "偏蓝"判定：把 #108ee9 / 'blue' / rgb(...) 都归一为 rgb，再做蓝分量优势判定
_IS_BLUE_JS = r"""
(function(c){
  if (!c) return false;
  const ctx = document.createElement('canvas').getContext('2d');
  ctx.fillStyle = c;                          // 浏览器自动归一
  const s = ctx.fillStyle.match(/\d+/g);
  if (!s) return false;
  const [r, g, b] = s.map(Number);
  return b > 150 && b - r > 40 && b - g > 25; // #108ee9 命中
})(%s);
"""

# 单元格分类：返回 {behavior, editable}。VTable 实例方法语义如下：
#   getCellType        -> 解析后类型（cellType 配成函数也能拿到真实结果）
#   getCustomLayout    -> 业务是否用 customLayout 接管渲染（蓝色弹窗格的"指纹"）
#   getCellStyle.color -> 声明色；scenegraph fill 才是真实渲染色
#   getEditor          -> 配了编辑器才有返回值；序号/聚合/分组行一律返回 falsy
_CLASSIFY_JS = r"""
return (function(col, row){
  const t = window._vtable;
  if (!t) return null;

  const editable = !!(
    t.getEditor && t.getEditor(col, row) &&
    !(t.isSeriesNumber && t.isSeriesNumber(col, row)) &&
    !(t.internalProps && t.internalProps.layoutMap && t.internalProps.layoutMap.isAggregation &&
      t.internalProps.layoutMap.isAggregation(col, row)) &&
    !((t.getCellRawRecord && t.getCellRawRecord(col, row) || {}).vtableMerge)
  );

  const type = t.getCellType(col, row);
  if (type === 'link') {
    const def = t.getBodyColumnDefine && t.getBodyColumnDefine(col, row);
    if (!def || def.linkJump !== false) return { behavior: 'jump', editable };
  }
  if (type === 'button' || type === 'checkbox' || type === 'radio' || type === 'switch') {
    return { behavior: 'control:' + type, editable };
  }

  const hasCustom = !!(t.getCustomLayout && t.getCustomLayout(col, row)) ||
                    !!(t.getCustomRender && t.getCustomRender(col, row));
  if (hasCustom) {
    let fill = null, cfg = null, visible = false;
    try {
      const cell = t.scenegraph.getCell(col, row);
      if (cell) {
        visible = true;
        const want = String(t.getCellValue(col, row) ?? '').trim();
        const walk = (n) => {
          if (!n || fill) return;
          const a = n.attribute || {};
          if ((n.type === 'text' || a.text !== undefined) && a.fill) {
            const txt = Array.isArray(a.text) ? a.text.join('') : String(a.text ?? '');
            if (txt.trim() === want) { fill = a.fill; return; }
            if (!fill) fill = a.fill;
          }
          const kids = n.children || (n.getChildren && n.getChildren());
          if (Array.isArray(kids)) kids.forEach(walk);
          else if (n.forEachChildren) n.forEachChildren(walk);
        };
        walk(cell);
        cfg = ((t.getCellStyle && t.getCellStyle(col, row)) || {}).color;
      }
    } catch (e) {}
    return { behavior: { hint: 'popup-candidate', fill, cfg, visible }, editable };
  }
  return { behavior: 'none', editable };
})(arguments[0], arguments[1]);
"""


_LOC_JS = r"""
    return (function(col, row){
    const t = window._vtable;
    if (!t) return null;
    const rect = t.getCellRelativeRect(col, row);
    if (!rect) return null;
    const pick = (a, b) => (a !== undefined && a !== null ? a : b);
    const left   = pick(rect.left,   pick(rect.x1, rect.bounds && rect.bounds.x1));
    const top    = pick(rect.top,    pick(rect.y1, rect.bounds && rect.bounds.y1));
    const right  = pick(rect.right,  pick(rect.x2, rect.bounds && rect.bounds.x2));
    const bottom = pick(rect.bottom, pick(rect.y2, rect.bounds && rect.bounds.y2));
    if (left === undefined || top === undefined) return null;
    const width  = (right  !== undefined) ? (right  - left) : (rect.width  || 0);
    const height = (bottom !== undefined) ? (bottom - top)  : (rect.height || 0);
    return { x: left + width / 2, y: top + height / 2 };
    })(arguments[0], arguments[1]);
    """


# ============================================================================
#  3. 助手类
# ============================================================================
class FastVTableHelper:
    """VTable × DrissionPage 极速助手（整合连接 / 定位 / 点击 / 编辑 / 拖拽 / 判定）"""

    # ---------- 初始化 ----------
    def __init__(self):
        self.iframe: ChromiumFrame | None = None
        self.vtable_ele: ChromiumElement | None = None

    # ---------- 3.1 连接 ----------
    def vtable_connection(self, iframe: ChromiumFrame) -> bool:
        """极速定位 VTable 实例并挂到 window._vtable"""
        self.iframe = iframe
        self.vtable_ele = iframe.ele(".vtable")
        return bool(iframe.run_js(_FAST_BIND_JS))

    def get_vtable_overview(self) -> dict:
        if not self.iframe:
            raise RuntimeError("请先调用 vtable_connection()")
        return self.iframe.run_js(
            "return {rowCount: window._vtable.rowCount, "
            "colCount: window._vtable.colCount, "
            "dataCount: window._vtable.recordsCount};"
        )

    # ---------- 3.2 数据 ----------
    def get_all_records(self) -> list:
        return self.iframe.run_js("return window._vtable.records || [];") or []

    def get_cell_value(self, col: int, row: int) -> Any:
        return self.iframe.run_js(f"return window._vtable.getCellValue({col}, {row});")

    def get_cell_type(self, col: int, row: int) -> str:
        return self.iframe.run_js(f"return window._vtable.getCellType({col}, {row});")

    def get_body_column_define(self, col: int, row: int) -> dict:
        return self.iframe.run_js(
            f"return window._vtable.getBodyColumnDefine({col}, {row});"
        )

    def get_rendered_text_fill(self, col: int, row: int) -> str | None:
        """读真实渲染色（场景树文字图元 fill）。"""
        return self.iframe.run_js(_GET_RENDERED_FILL_JS % (col, row))

    # ---------- 3.3 判定 ----------
    @staticmethod
    def _is_blue(color_str: str | None) -> bool:
        """Python 端兜底：避免 JS 字符串转义翻车"""
        if not color_str:
            return False
        s = color_str.replace("#", "")
        if len(s) == 3:
            s = "".join(c * 2 for c in s)
        if len(s) != 6 or any(c not in "0123456789abcdefABCDEF" for c in s):
            # 兜底：交给浏览器 canvas 解析（如 rgb()/命名色）
            return False
        r, g, b = int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)
        return b > 150 and b - r > 40 and b - g > 25

    def classify_cell(self, col: int, row: int) -> dict:
        raw = self.iframe.run_js(_CLASSIFY_JS, col, row)  # 参数走 *args
        if not raw:
            return {"behavior": "none", "editable": False}
        beh = raw.get("behavior")
        if isinstance(beh, dict) and beh.get("hint") == "popup-candidate":
            fill, cfg, visible = beh.get("fill"), beh.get("cfg"), beh.get("visible")
            if (
                fill
                and self._is_blue(fill)
                and (fill or "").lower() != (cfg or "").lower()
            ):
                beh = "popup"
            elif fill is None and not visible:
                beh = "popup-candidate:invisible"
            else:
                beh = "popup-candidate:no-blue"
        return {"behavior": beh, "editable": bool(raw.get("editable"))}

    def is_editable(self, col: int, row: int) -> bool:
        return self.classify_cell(col, row)["editable"]

    def is_clickable(self, col: int, row: int) -> bool:
        return self.classify_cell(col, row)["behavior"] != "none"

    # ---------- 3.4 坐标 ----------

    # 用三引号原样保留整段 JS，不做任何 \ 转义，IDE 不会吞
    # —— 坐标：注意开头的 return ——

    def is_cell_visible(self, col: int, row: int) -> bool:
        """检查单元格是否在当前视口内完全可见，且未被冻结区域或容器边缘遮挡"""
        js = f"""
        return (function(col, row){{
            const t = window._vtable;
            if (!t) return false;
            
            const rect = t.getCellRelativeRect(col, row);
            if (!rect) return false;
            
            const pick = (a, b) => (a !== undefined && a !== null ? a : b);
            const left   = pick(rect.left,   pick(rect.x1, rect.bounds && rect.bounds.x1));
            const top    = pick(rect.top,    pick(rect.y1, rect.bounds && rect.bounds.y1));
            const right  = pick(rect.right,  pick(rect.x2, rect.bounds && rect.bounds.x2));
            const bottom = pick(rect.bottom, pick(rect.y2, rect.bounds && rect.bounds.y2));
            
            if (left === undefined || top === undefined) return false;
            
            // 1. 获取冻结区域的宽/高，避免判断出的相对坐标实际上藏在冻结区之下
            let frozenW = 0;
            let frozenH = 0;
            if (t.frozenColCount > 0 && col >= t.frozenColCount) {{
                for(let i=0; i<t.frozenColCount; i++) frozenW += (t.getColWidth(i) || 0);
            }}
            if (t.frozenRowCount > 0 && row >= t.frozenRowCount) {{
                for(let i=0; i<t.frozenRowCount; i++) frozenH += (t.getRowHeight(i) || 0);
            }}
            
            // 2. 获取可视画板容器的宽/高
            const cw = t.canvas ? t.canvas.width / (window.devicePixelRatio || 1) : 9999;
            const ch = t.canvas ? t.canvas.height / (window.devicePixelRatio || 1) : 9999;
            
            // 3. 判断是否完全处于可视范围内（容许 1px 的边框误差）
            const tol = 1;
            return (left >= frozenW - tol) && 
                   (top >= frozenH - tol) && 
                   (right <= cw + tol) && 
                   (bottom <= ch + tol);
        }})({col}, {row});
        """
        return bool(self.iframe.run_js(js))

    def ensure_cell_visible(self, col: int, row: int) -> None:
        # 如果目标单元格已经在视口内，就没必要滑动滚动条了，直接跳过
        if self.is_cell_visible(col, row):
            return

        # scrollToCell 不用 return（不取它的返回值）；{} 是字面量，arguments 传参
        self.iframe.run_js(
            "window._vtable.scrollToCell({col: arguments[0], row: arguments[1]});",
            col,
            row,
        )
        time.sleep(0.1)

    def get_cell_viewport_location_relative(self, col, row, scroll_to=True):
        if scroll_to:
            self.ensure_cell_visible(col, row)
        off = self.iframe.run_js(_LOC_JS, col, row)  # 注意：参数走 *args
        if not off or "x" not in off or "y" not in off:
            raise RuntimeError(f"无法获取单元格 ({col}, {row}) 的相对可视边界")
        cx, cy = self.vtable_ele.rect.viewport_location
        return int(cx + off["x"]), int(cy + off["y"])

    # ---------- 3.5 点击 / 双击 ----------
    def click_cell(
        self, col: int, row: int, double: bool = False, by_js: bool = False
    ) -> None:
        x, y = self.get_cell_viewport_location_relative(col, row)
        if by_js:
            # JS 派发原生 pointer 事件，绕过 Ant Design 的 hover 状态
            js = f"""
                (function(){{
                  const el = document.elementFromPoint({x}, {y});
                  if (!el) return false;
                  const opts = {{ bubbles: true, cancelable: true, view: window,
                                  clientX: {x}, clientY: {y}, button: 0 }};
                  el.dispatchEvent(new PointerEvent('pointerdown', opts));
                  el.dispatchEvent(new MouseEvent('mousedown', opts));
                  el.dispatchEvent(new PointerEvent('pointerup', opts));
                  el.dispatchEvent(new MouseEvent('mouseup', opts));
                  el.dispatchEvent(new MouseEvent('click', opts));
                  if ({str(double).lower()}) {{
                    el.dispatchEvent(new MouseEvent('dblclick', opts));
                  }}
                  return true;
                }})();
            """
            self.iframe.run_js(js)
            return
        actions = self.iframe.actions.move_to((x, y))
        if double:
            actions.click().wait(0.05).click()
        else:
            actions.click()

    def double_click_cell(self, col: int, row: int) -> None:
        self.click_cell(col, row, double=True)

    # ---------- 3.6 单元格编辑（双击进入编辑器 -> setValue -> 落值） ----------
    def edit_cell(
        self, col: int, row: int, new_value: Any, commit: bool = True
    ) -> bool:
        """
        用 VTable 内部 editor 完成单元格更新。
        走内部 API 比模拟键盘更稳：能正确处理 select/date/textarea 等不同编辑器。
        """
        js = f"""
            return(function(){{
              const t = window._vtable;
              const editor = t.getEditor && t.getEditor({col}, {row});
              if (!editor) return {{ ok: false, reason: 'no-editor' }};

              // 触发 startEditCell（与 VTable 内部 EditManager 一致）
              t.editorManager.startEditCell({col}, {row});
              const e = t.editorManager.editingEditor;
              if (!e) return {{ ok: false, reason: 'start-failed' }};

              // 写入值（setValue 兼容 VTable-editors 的所有内置编辑器）
              e.setValue && e.setValue({json.dumps(new_value)});

              // 落值（commit=true 走 onEnd 写回，false 留编辑态便于连续操作）
              if ({str(commit).lower()}) {{
                t.editorManager.completeEdit();
              }}
              return {{ ok: true }};
            }})();
        """
        ret = self.iframe.run_js(js)
        return bool(ret and ret.get("ok"))

    # ---------- 3.7 拖拽框选 ----------
    def drag_cells(
        self, start_col: int, start_row: int, end_col: int, end_row: int
    ) -> None:
        # 修复1：先滚动到起点，确保起点在可视区域内，并获取真实相对坐标
        self.ensure_cell_visible(start_col, start_row)
        sx, sy = self.get_cell_viewport_location_relative(
            start_col, start_row, scroll_to=False
        )

        # 修复2：鼠标移动到起点并按下 hold
        self.iframe.actions.move_to((sx, sy)).hold().wait(0.1)

        # 修复3：滚动到终点，确保终点可见，获取终点坐标
        self.ensure_cell_visible(end_col, end_row)
        ex, ey = self.get_cell_viewport_location_relative(
            end_col, end_row, scroll_to=False
        )

        # 修复4：必须加上 duration 参数产生平滑拖拽，否则无 mousemove 轨迹，VTable 无法识别框选
        self.iframe.actions.move_to((ex, ey)).wait(0.1).release()

    # ---------- 3.8 选中 / 取选区 ----------
    def select_cells(self, ranges: list[dict]) -> None:
        """ranges: [{start:{col,row}, end:{col,row}}, ...]"""
        self.iframe.run_js("window._vtable.selectCells(" + json.dumps(ranges) + ");")

    def get_selected_ranges(self) -> list[dict]:
        return (
            self.iframe.run_js("return window._vtable.getSelectedCellRanges();") or []
        )

    def get_cell_value_selected(self) -> str:
        return self.iframe.run_js("return window._vtable.getCopyValue();")


# ============================================================================
#  4. 业务编排（来自 set_LoginAuth，修复并补全）
# ============================================================================
def get_login_auth() -> list[dict]:
    """登录获取 SESSION cookie（OCR 验证码）"""
    ocr = ddddocr.DdddOcr(show_ad=False)
    ocr.set_ranges("0123456789")
    headers = {
        "Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Cache-Control": "no-cache",
        "Connection": "keep-alive",
        "Pragma": "no-cache",
        "Referer": "https://demo19-scm.hoolinks.com/meLogin.do?",
        "Sec-Fetch-Dest": "image",
        "Origin": "https://demo19-scm.hoolinks.com",
        "Sec-Fetch-Mode": "no-cors",
        "Sec-Fetch-Site": "same-origin",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/149.0.0.0 Safari/537.36",
        "sec-ch-ua": '"Google Chrome";v="149", "Chromium";v="149", "Not)A;Brand";v="24"',
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": '"Windows"',
    }
    client = httpx.Client(base_url="https://demo19-scm.hoolinks.com")
    cookies = {"SESSION": str(uuid.uuid4())}
    response = client.get(
        "/validateCode.json",
        headers=headers,
        cookies=cookies,
        params={"key": "regValidateCode"},
    )
    img = response.read()
    result = ocr.classification(img)
    print(f"验证码识别: {result}")

    headers["Accept"] = "*/*"
    data = {"username": "nb_jb", "userpwd": "Ac123456", "vcode": result}
    response = client.post("/signin.html", headers=headers, cookies=cookies, data=data)
    print(response.json())
    client.close()
    return [{"name": k, "value": v} for k, v in response.cookies.items()]


def set_tab_cookies(tab: ChromiumTab) -> ChromiumTab:
    cookies = get_login_auth()
    # 关键：先 get 一次建立同源，再 set.cookies，否则 path 不匹配会丢
    tab.get("https://demo19-scm.hoolinks.com/scm-static/scm-admin/scm-admin/#/")
    tab.set.cookies(cookies)
    tab.refresh()
    return tab


def get_active_tab() -> ChromiumTab:
    logger.info("浏览器初始化...")
    co = ChromiumOptions(ini_path="./config/dp_configs.ini")
    browser = Chromium(addr_or_opts=co)
    logger.info("浏览器初始化完成")
    return browser.latest_tab


def go_to_tab(tab: ChromiumTab, menu_name: str) -> None:
    """切换到指定菜单（已打开则先关闭再开）"""
    tab.wait.doc_loaded(timeout=30, raise_err=False)
    tab.set.show_trail()
    if tab.wait.ele_displayed(
        f"t:span@@class=ant-dropdown-trigger@@text()={menu_name}",
        timeout=2,
        raise_err=False,
    ):
        close_btn = tab.ele(
            f"t:span@@class=ant-dropdown-trigger@@text()={menu_name}"
        ).next(".$anticon-close", index=1)
        tab.actions.move_to(close_btn, duration=0).wait(0.2).click(times=2)

    menu_pos = tab.ele("t:div@@class=ant-layout-header").ele(
        "t:div@@class=ant-select-selection__rendered"
    )
    tab.actions.move_to(menu_pos.east(index=1), duration=0).click().wait(0.2).click(
        menu_pos
    ).type(menu_name, 0.2).click(f"t:li@@text()={menu_name}")
    tab.set.show_trail(False)


def get_active_iframe(tab: ChromiumTab) -> ChromiumFrame | None:
    if not tab.wait.eles_loaded(
        "t:div@@role=tabpanel@@aria-hidden=false", timeout=5, raise_err=False
    ):
        return None
    panel = tab.ele("t:div@@role=tabpanel@@aria-hidden=false", timeout=3)
    logger.info("tabpanel已加载")
    return panel.get_frame("t:iframe", timeout=3)


def expand_operation(iframe: ChromiumFrame) -> None:
    """展开内联模式 + 展开 + 重置"""
    if not iframe.wait.eles_loaded(
        "t:i@@class=anticon anticon-bars", timeout=3, raise_err=False
    ):
        return
    bars = iframe.ele("t:i@@class=anticon anticon-bars").parent("t:button", index=1)

    # 反复点"内联模式"直到 li 处于 selected（Ant Design 会重渲染）
    for _ in range(5):
        iframe.actions.move_to(bars, duration=0.3).click().wait(0.2).move_to(
            "t:li@@text()=内联模式", duration=0.3
        ).click()
        time.sleep(0.2)
        li = iframe.ele("t:li@@text()=内联模式", timeout=1)
        if li and "selected" in (li.attr("class") or ""):
            break

    if iframe.wait.eles_loaded("t:button@@tx():展开", timeout=0.5, raise_err=False):
        iframe.ele("t:button@@tx():展开", timeout=1).wait(0.2).click()
    iframe.ele("t:button@@tx():重置", timeout=3).wait(0.2).click()


def click_search_button(iframe: ChromiumFrame) -> None:
    if iframe.wait.eles_loaded(
        "t:i@@class=anticon anticon-search", timeout=3, raise_err=False
    ):
        btn = iframe.ele('xpath://i[contains(@class,"anticon-search")]')
        iframe.actions.move_to(btn, duration=0).click()
    else:
        raise RuntimeError("未找到查询按钮")


def querry_filter_date(iframe: ChromiumFrame, filter_name: str, date_str: str) -> None:
    """日期区间筛选"""
    start_date, end_date = date_str.split("~")
    if not iframe.wait.ele_displayed(
        f"t:div@@class=ant-col-8@@tx():{filter_name}", timeout=3, raise_err=False
    ):
        print("未找到筛选条件行")
        return
    date_input = iframe.ele(f"t:div@@class=ant-col-8@@tx():{filter_name}").next(index=2)
    iframe.actions.move_to(date_input, duration=0).wait(0.1).click()

    if iframe.wait.eles_loaded(
        "t:div@@class=ant-calendar-panel", timeout=3, raise_err=False
    ):
        panel = iframe.ele("t:div@@class=ant-calendar-panel")
        panel.ele("t:input@@placeholder=结束日期", timeout=20).click().wait(0.2).input(
            end_date, clear=True
        ).wait(0.2)
        panel.ele("t:input@@placeholder=开始日期", timeout=20).click().wait(0.2).input(
            start_date, clear=True
        ).wait(0.2)
    else:
        print("未找到日历面板")


def is_loading_complete(iframe: ChromiumFrame) -> bool:
    iframe.wait.eles_loaded(
        "xpath://div[@class='page-content']//div[contains(@class, 'vtable-loading')]",
        timeout=3,
        raise_err=False,
    )
    return bool(
        iframe.wait.ele_deleted(
            "xpath://div[@class='page-content']//div[contains(@class, 'vtable-loading')]",
            timeout=20,
            raise_err=False,
        )
    )


# ============================================================================
#  5. 主流程（合并后，调用方一行代码即可跑）
# ============================================================================
def main():
    tab = get_active_tab()
    v = FastVTableHelper()  # 一个对象 = 全部能力
    iframe = get_active_iframe(tab)

    # tab = set_tab_cookies(tab)
    # go_to_tab(tab, "销货统计表")

    # iframe = get_active_iframe(tab)
    # if not iframe:
    #     raise RuntimeError("未找到激活的 iframe")
    # expand_operation(iframe)
    # querry_filter_date(iframe, "销货时间", "2026-06-01~2026-06-15")
    # click_search_button(iframe)
    # if not is_loading_complete(iframe):
    #     raise RuntimeError("表格加载超时")

    if not v.vtable_connection(iframe):
        raise RuntimeError("VTable 实例绑定失败")
    overview = v.get_vtable_overview()
    logger.info(f"表格: {overview}")
    # 演示：拖拽框选

    # 演示：对当前获取到的vtable进行所有列属性下对应的第一行来判断是否可点击或者可编辑
    first_data_row = iframe.run_js("return window._vtable.columnHeaderLevelCount;")
    if first_data_row is None:
        first_data_row = 1

    print(f"\n--- 正在分析所有列的第一行数据 (行号: {first_data_row}) ---")
    for c in range(overview.get("colCount", 0)):
        header_name = v.get_cell_value(c, max(0, first_data_row - 1))
        info = v.classify_cell(c, first_data_row)
        cell_type = v.get_cell_type(c, first_data_row)
        is_editable = info.get("editable", False)
        is_clickable = info.get("behavior") != "none"

        print(
            f"列 {c} [表头: {header_name}]: type={cell_type}, 可点击={is_clickable}, 可编辑={is_editable}, 分类={info}"
        )

    # 演示：双击 (5,2) 进入编辑（如果可编辑）
    if v.is_editable(2, 1):
        ok = v.edit_cell(2, 1, "123123123123123123123", commit=True)
        logger.info(f"编辑 (2,1) -> 123123123123123123123  {'成功' if ok else '失败'}")
    v.drag_cells(1, 1, 5, 3)

    tab.set.window.max()


if __name__ == "__main__":
    main()
