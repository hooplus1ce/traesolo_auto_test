"""
VTable 通用操作助手库 (支持虚拟滚动)

基于 DrissionPage + React Fiber 逆向，提供原子级虚拟表格操作。
包含独立的 Windows 剪贴板工具类，可复用于其他自动化场景。

使用示例:
    from vtable_helper import VTableHelper, WindowsClipboard

    # 1. 剪贴板工具复用
    WindowsClipboard.clear()
    text = WindowsClipboard.get_text()

    # 2. 表格操作
    helper = VTableHelper(tab, iframe_selector='css:iframe')
    helper.refresh()

    # 虚拟滚动场景：分块获取 1000 行数据（避免跨屏选区失效）
    data = helper.get_range_values_virtual(0, 0, 5, 1000, chunk_size=50)
"""

from __future__ import annotations

import sys
import time
import logging
import ctypes
import ctypes.wintypes
import contextlib
from typing import Optional, List, Tuple, Generator

if sys.platform != "win32":
    raise ImportError(
        "VTableHelper 及 WindowsClipboard 依赖 Win32 API，仅可在 Windows 下使用。"
    )

logger = logging.getLogger(__name__)


# ==================== 剪贴板通用工具类 ====================


class ClipboardError(RuntimeError):
    """剪贴板操作异常"""


class WindowsClipboard:
    """
    Windows 剪贴板通用工具类。
    使用 ctypes 直调 Win32 API，避免依赖第三方库（如 pyperclip）。
    """

    CF_UNICODETEXT = 13

    _user32 = ctypes.windll.user32
    _kernel32 = ctypes.windll.kernel32

    # 显式声明函数签名，防止 64 位系统下句柄/指针截断
    _user32.OpenClipboard.argtypes = [ctypes.wintypes.HWND]
    _user32.OpenClipboard.restype = ctypes.wintypes.BOOL
    _user32.CloseClipboard.argtypes = []
    _user32.CloseClipboard.restype = ctypes.wintypes.BOOL
    _user32.EmptyClipboard.argtypes = []
    _user32.EmptyClipboard.restype = ctypes.wintypes.BOOL
    _user32.IsClipboardFormatAvailable.argtypes = [ctypes.wintypes.UINT]
    _user32.IsClipboardFormatAvailable.restype = ctypes.wintypes.BOOL
    _user32.GetClipboardData.argtypes = [ctypes.wintypes.UINT]
    _user32.GetClipboardData.restype = ctypes.wintypes.HANDLE

    _kernel32.GlobalLock.argtypes = [ctypes.wintypes.HGLOBAL]
    _kernel32.GlobalLock.restype = ctypes.wintypes.LPVOID
    _kernel32.GlobalUnlock.argtypes = [ctypes.wintypes.HGLOBAL]
    _kernel32.GlobalUnlock.restype = ctypes.wintypes.BOOL

    @classmethod
    @contextlib.contextmanager
    def open(
        cls, max_retries: int = 10, delay: float = 0.05
    ) -> Generator[bool, None, None]:
        """上下文管理器：带重试机制的安全打开/关闭剪贴板。"""
        opened = False
        for _ in range(max_retries):
            if cls._user32.OpenClipboard(0):
                opened = True
                break
            time.sleep(delay)

        try:
            yield opened
        finally:
            if opened:
                cls._user32.CloseClipboard()

    @classmethod
    def clear(cls) -> None:
        """清空剪贴板（常用作复制前的哨兵）。"""
        with cls.open() as is_open:
            if is_open:
                cls._user32.EmptyClipboard()

    @classmethod
    def get_text(cls) -> str:
        """同步获取剪贴板中的 Unicode 文本。"""
        with cls.open() as is_open:
            if not is_open:
                raise ClipboardError("无法打开剪贴板，可能被其他进程占用。")
            if not cls._user32.IsClipboardFormatAvailable(cls.CF_UNICODETEXT):
                return ""

            h = cls._user32.GetClipboardData(cls.CF_UNICODETEXT)
            if not h:
                return ""

            p = cls._kernel32.GlobalLock(h)
            if not p:
                return ""
            try:
                return ctypes.wstring_at(p).replace("\r\n", "\n")
            finally:
                cls._kernel32.GlobalUnlock(h)

    @classmethod
    def wait_for_text(cls, timeout: float = 2.0, interval: float = 0.05) -> bool:
        """轮询等待剪贴板出现非空文本。"""
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                if cls.get_text():
                    return True
            except ClipboardError:
                pass
            time.sleep(interval)
        return False


# ==================== VTable 操作助手 ====================


class VTableHelper:
    """通用虚拟表格原子操作助手（深度支持虚拟滚动）。"""

    # 类级常量
    BFS_MAX_ITERATIONS = 5000
    DOUBLE_CLICK_INTERVAL = 0.03

    def __init__(
        self,
        tab,
        iframe_selector: Optional[str] = None,
        show_trail: bool = False,
        scroll_delay: float = 0.15,
        action_delay: float = 0.10,
        render_wait: bool = True,
        timeout: float = 15.0,
    ):
        """
        Parameters
        ----------
        render_wait : bool
            是否在滚动后等待 requestAnimationFrame 以确保虚拟 DOM 渲染完成。
        """
        self.tab = tab
        self.table_selector: str = ""
        self.iframe_selector = iframe_selector
        self.scroll_delay = scroll_delay
        self.action_delay = action_delay
        self.render_wait = render_wait
        self.timeout = timeout

        self._iframe = None
        self._vtable_ele = None
        self._ready: bool = False  # refresh() 成功后置 True
        self.show_trail = show_trail

    # ---------- 实例与上下文管理 ----------

    def refresh(
        self, table_selector: str = "", timeout: Optional[float] = None
    ) -> bool:
        """刷新 window._vtable 实例。切换标签页或重载后必须调用。"""
        if table_selector != "":
            self.table_selector = table_selector
        if timeout is not None:
            self.timeout = timeout
        t = self.timeout if timeout is None else timeout
        ctx = self._resolve_context(t, show_trail=self.show_trail)

        self._vtable_ele = ctx.ele(f"css: {self.table_selector}", timeout=t)
        if not self._vtable_ele:
            raise RuntimeError(f"未找到表格元素: {self.table_selector}")

        self._ready: bool = self._bfs_detect(t)  # 内部已挂载 window._vtable
        logger.debug("VTable 实例已挂载")
        return self._ready

    def _resolve_context(self, timeout: float, show_trail: bool = False):
        if self.iframe_selector:
            try:
                self._iframe = self.tab.get_frame(self.iframe_selector, timeout=timeout)
                if show_trail:
                    self._iframe.actions.show_trail()
                return self._iframe
            except Exception as e:
                raise RuntimeError(
                    f"未能找到指定的 iframe: {self.iframe_selector}"
                ) from e
        self._iframe = None
        return self.tab

    @property
    def ctx(self):
        return self._iframe or self.tab

    def _ensure_instance(self) -> None:
        if not self._ready:
            raise RuntimeError("VTable 实例未初始化，请先调用 refresh()。")

    # ---------- VTable 实例快速直连 ----------

    def _bfs_detect(self, timeout: float) -> bool:
        """快速定位 VTable 实例（固定 Fiber 路径直连，秒级绑定）。

        利用已知的 React Fiber 绝对路径直接获取实例，替代传统 BFS 全树扫描。
        动态提取随机 FiberKey，沿固定层级：
            parent[fk].return.return.return.return.stateNode.vtableInstance
        直达目标，并直接挂载到 window._vtable。
        """
        safe_sel = self.table_selector.replace("\\", "\\\\").replace("'", "\\'")
        print(safe_sel)
        js = f"""
        function __vtable_fast_bind__() {{
            const el = document.querySelector('{safe_sel}');
            if (!el || !el.parentElement) return false;

            const parent = el.parentElement;
            const fk = Object.keys(parent).find(
                k => k.startsWith('__reactFiber') || k.startsWith('__reactInternalInstance')
            );
            if (!fk) return false;

            try {{
                const instance = parent[fk].return.return.return.return.stateNode.vtableInstance;
                if (instance && typeof instance.getCellRect === 'function') {{
                    window._vtable = instance;
                    return {{
                        success: true,
                        colCount: instance.colCount,
                        rowCount: instance.rowCount
                    }};
                }}
            }} catch(e) {{}}
            return false;
        }}
        return __vtable_fast_bind__();
        """
        result = self.ctx.run_js(js)
        if not result or not result.get("success"):
            # 快速路径失败，降级为 BFS 全树扫描
            logger.warning("快速直连失败，降级为 BFS 全树扫描...")
            return self._bfs_detect_fallback(timeout)

        logger.info(
            "✨ VTable 极速连接成功 | colCount=%s rowCount=%s",
            result.get("colCount"),
            result.get("rowCount"),
        )
        return result.get("rowCount") != 1

    def _bfs_detect_fallback(self, timeout: float) -> bool:
        """BFS 全树扫描降级方案（当快速直连路径失效时使用）。"""
        safe_sel = self.table_selector.replace("\\", "\\\\").replace("'", "\\'")
        max_iter = self.BFS_MAX_ITERATIONS

        js = f"""
        function __vtable_bfs_detect__() {{
            const el = document.querySelector('{safe_sel}');
            if (!el) return 'ERROR: 未找到目标选择器';

            let fiberKey = null, currDom = el;
            let domPath = "document.querySelector('{safe_sel}')";

            while (currDom) {{
                fiberKey = Object.getOwnPropertyNames(currDom).find(
                    k => k.startsWith('__reactInternalInstance') || k.startsWith('__reactFiber')
                );
                if (fiberKey) break;
                currDom = currDom.parentElement;
                if (currDom) domPath += '.parentElement';
            }}
            if (!fiberKey) return 'ERROR: 未检测到 React Fiber';

            const queue = [{{ node: currDom[fiberKey], path: domPath + '["' + fiberKey + '"]' }}];
            const visited = new Set();
            let head = 0, it = 0;

            const isTable = obj => (
                obj && typeof obj === 'object' && (
                    typeof obj.getCellRect === 'function' ||
                    typeof obj.getCellRelativeRect === 'function' ||
                    typeof obj.scrollToCell === 'function'
                )
            );

            const inspect = (obj, path) => {{
                if (!obj || typeof obj !== 'object') return null;
                const common = ['vtableInstance','tableInstance','gridInstance','vtable',
                                'grid','instance','_vtable','chartInstance','table'];
                for (const k of common) {{
                    try {{
                        if (obj[k] && isTable(obj[k])) {{
                            window._vtable = obj[k];
                            return path + '.' + k;
                        }}
                    }} catch(e) {{}}
                }}
                let props;
                try {{ props = Object.getOwnPropertyNames(obj); }} catch(e) {{ return null; }}
                for (const k of props) {{
                    if (common.includes(k)) continue;
                    try {{
                        if (obj[k] && isTable(obj[k])) {{
                            window._vtable = obj[k];
                            return path + '.' + k;
                        }}
                    }} catch(e) {{}}
                }}
                return null;
            }};

            while (head < queue.length && it < {max_iter}) {{
                it++;
                const cur = queue[head++];
                const node = cur.node, path = cur.path;
                if (!node || visited.has(node)) continue;
                visited.add(node);

                if (node.stateNode) {{
                    if (isTable(node.stateNode)) {{
                        window._vtable = node.stateNode;
                        return 'SUCCESS:' + path + '.stateNode';
                    }}
                    const r = inspect(node.stateNode, path + '.stateNode');
                    if (r) return 'SUCCESS:' + r;
                }}
                if (node.memoizedProps) {{
                    const r = inspect(node.memoizedProps, path + '.memoizedProps');
                    if (r) return 'SUCCESS:' + r;
                }}
                if (node.memoizedState) {{
                    const r = inspect(node.memoizedState, path + '.memoizedState');
                    if (r) return 'SUCCESS:' + r;
                }}
                if (node.child)   queue.push({{ node: node.child,   path: path + '.child'   }});
                if (node.sibling) queue.push({{ node: node.sibling, path: path + '.sibling' }});
                if (node.return)  queue.push({{ node: node.return,  path: path + '.return'  }});
            }}
            return 'FAILED: 全树扫描完毕，未找到实例';
        }}
        return __vtable_bfs_detect__();
        """
        result = self.ctx.run_js(js)
        if result is None:
            raise RuntimeError(
                "BFS 降级扫描返回 None，可能是 JS 执行异常或页面未就绪。"
            )
        if isinstance(result, str) and result.startswith("SUCCESS:"):
            logger.info("✨ BFS 降级扫描成功")
            return True
        raise RuntimeError(f"VTable 实例探测失败（含降级）: {result}")

    # ---------- 滚动与渲染等待 (虚拟滚动核心) ----------

    def _wait_render(self) -> None:
        """等待浏览器完成下一帧渲染，确保虚拟 DOM 更新完毕。"""
        if not self.render_wait:
            return
        # 注入 JS 等待 requestAnimationFrame，比纯 time.sleep 更精准
        js = """
        function __wait_render__() {
            return new Promise(resolve => requestAnimationFrame(resolve));
        }
        return __wait_render__();
        """
        try:
            self.ctx.run_js(js)
        except Exception:
            time.sleep(self.scroll_delay)  # 降级方案

    def scroll_to_cell(self, col: int, row: int) -> None:
        """滚动表格使指定单元格进入可见区域，并等待渲染。"""
        self._ensure_instance()
        self.ctx.run_js(
            f"window._vtable.scrollToCell({{ col: {int(col - 2 if col >= 2 else 0)}, row: {int(row)} }});"
        )
        self._wait_render()
        time.sleep(0.05)  # 补充微小延迟以应对物理滚动惯性

    def scroll_to_top(self) -> None:
        """滚动到表格顶部。"""
        self.scroll_to_cell(0, 0)

    def scroll_to_bottom(self) -> None:
        """滚动到表格底部（需 VTable 实例支持 rowCount 属性或方法）。"""
        self._ensure_instance()
        row_count = self.get_recordsCount()
        if row_count > 0:
            self.scroll_to_cell(0, row_count - 1)
        else:
            # 降级：模拟 End 键或大数值滚动
            self.ctx.run_js("window._vtable.scrollToCell({ col: 0, row: 999999 });")
            self._wait_render()

    # ---------- 坐标与点击 ----------

    def get_cell_location(
        self, col: int, row: int, scroll_to: bool = True
    ) -> Tuple[int, int]:
        """获取单元格在浏览器视口中的绝对坐标 (x, y)。"""
        self._ensure_instance()
        if scroll_to:
            self.scroll_to_cell(col, row)

        js = f"""
        function __vtable_get_offset__() {{
            let rect = window._vtable.getCellRelativeRect({int(col)}, {int(row)});
            if (!rect) return null;
            let b = rect.bounds ? rect.bounds : rect;
            return {{ x: b.x1 + (b.x2 - b.x1) / 2, y: b.y1 + (b.y2 - b.y1) / 2 }};
        }}
        return __vtable_get_offset__();
        """
        offset = self.ctx.run_js(js)
        if not offset:
            raise RuntimeError(
                f"无法获取单元格 ({col}, {row}) 的相对边界，可能不在可视区内。"
            )

        canvas_x, canvas_y = self._vtable_ele.rect.viewport_location
        return int(canvas_x + offset["x"]), int(canvas_y + offset["y"])

    def click_cell(self, col: int, row: int, scroll_to: bool = True) -> None:
        x, y = self.get_cell_location(col, row, scroll_to)
        self.ctx.actions.move_to((x, y)).click().wait(self.action_delay)

    def double_click_cell(self, col: int, row: int, scroll_to: bool = True) -> None:
        x, y = self.get_cell_location(col, row, scroll_to)
        (
            self.ctx.actions.move_to((x, y))
            .click()
            .wait(self.DOUBLE_CLICK_INTERVAL)
            .click()
            .wait(self.action_delay)
        )

    def right_click_cell(self, col: int, row: int, scroll_to: bool = True) -> None:
        x, y = self.get_cell_location(col, row, scroll_to)
        self.ctx.actions.move_to((x, y)).rclick().wait(self.action_delay)

    # ---------- 选区与取值 ----------

    def select_range(
        self, start_col: int, start_row: int, end_col: int, end_row: int
    ) -> None:
        """选择单元格范围（点击起点 → Shift+点击终点）。仅限可视区域内使用。"""
        self.click_cell(start_col, start_row, scroll_to=True)
        x, y = self.get_cell_location(end_col, end_row, scroll_to=True)
        (
            self.ctx.actions.move_to((x, y))
            .key_down("shift")
            .click()
            .key_up("shift")
            .wait(self.action_delay)
        )

    def _copy_selection(self) -> None:
        """执行 Ctrl+C 并等待剪贴板更新。"""
        WindowsClipboard.clear()
        (
            self.ctx.actions.key_down("ctrl")
            .key_down("c")
            .key_up("c")
            .key_up("ctrl")
            .wait(0.05)
        )

        if not WindowsClipboard.wait_for_text(timeout=2.0):
            logger.warning("剪贴板未更新，Ctrl+C 可能未生效或选区为空。")

    def get_cell_value(self, col: int, row: int) -> str:
        self.click_cell(col, row)
        self._copy_selection()
        return WindowsClipboard.get_text().strip()

    def get_column_values(self, col_name: str) -> List[str]:
        """获取指定列的所有值。"""
        currentState = self.get_column_headers()
        col_index = currentState[col_name]
        values = []
        self.ctx.run_js(f"window._vtable.selectCol({col_index - 1});")
        self.click_cell(col_index, 0)
        self._copy_selection()
        text = WindowsClipboard.get_text()
        if text:
            values = [line for line in text.rstrip("\n").split("\n")]
        return values

    def get_range_values(
        self, start_col: int, start_row: int, end_col: int, end_row: int
    ) -> List[List[str]]:
        """获取可视区域内的范围值。若跨度过大导致虚拟 DOM 未渲染，请使用 get_range_values_virtual。"""
        self.select_range(start_col, start_row, end_col, end_row)
        self._copy_selection()
        text = WindowsClipboard.get_text()
        if not text:
            return []
        return [line.split("\t") for line in text.rstrip("\n").split("\n")]

    # ---------- 虚拟滚动专属：分块读取 ----------

    def get_range_values_virtual(
        self,
        start_col: int,
        start_row: int,
        end_col: int,
        end_row: int,
        chunk_size: int = 50,
    ) -> List[List[str]]:
        """
        【虚拟滚动核心方法】分块获取大范围数据。
        解决虚拟表格中“跨屏 Shift+Click 选区失效”或“复制不全”的问题。
        通过自动分块滚动、复制、拼接，实现海量数据的稳定抓取。
        """
        self._ensure_instance()
        all_data = []

        current_row = start_row
        while current_row <= end_row:
            chunk_end_row = min(current_row + chunk_size - 1, end_row)

            # 1. 滚动到当前块的起始行，确保其进入可视区
            self.scroll_to_cell(start_col, current_row)

            # 2. 选中当前块
            self.select_range(start_col, current_row, end_col, chunk_end_row)

            # 3. 复制并解析
            self._copy_selection()
            text = WindowsClipboard.get_text()
            if text:
                chunk_data = [
                    line.split("\t") for line in text.rstrip("\n").split("\n")
                ]
                all_data.extend(chunk_data)

            current_row = chunk_end_row + 1
            logger.debug(
                f"虚拟分块读取进度: {current_row - start_row} / {end_row - start_row + 1}"
            )

        return all_data

    # ---------- 辅助属性 ----------

    def get_col_count(self) -> int:
        self._ensure_instance()
        return int(
            self.ctx.run_js(
                "return window._vtable.colCount ?? window._vtable.getColumnCount?.() ?? -1;"
            )
            or -1
        )

    def get_recordsCount(self) -> int:
        self._ensure_instance()
        return int(self.ctx.run_js("return window._vtable.recordsCount;") or -1)

    def get_column_headers(self) -> dict:
        """
        Returns a dictionary mapping column header names (titles) to their corresponding column index.
        e.g., {'系统单号': 2, '销售单号': 3, ...}
        """
        js_get_headers = """
            let columns = window._vtable.options.columns;
            let colCount = columns.length;
            let headers = {};
            for (let col = 0; col < colCount; col++) {
                headers[columns[col].title] = col;
            }
            headers["currentStatePos"] = window._vtable.stateManager.select.cellPos;
            return headers;
        """
        return self.ctx.run_js(js_get_headers)
