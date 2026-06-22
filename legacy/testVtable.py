from __future__ import annotations
from datetime import datetime
from functools import wraps
import inspect
import re
from pathlib import Path
from typing import cast, Any
from DrissionPage import Chromium, ChromiumOptions
from DrissionPage._functions.elements import ChromiumElementsList
from DrissionPage._units.listener import DataPacket
from DrissionPage.common import Actions
from DrissionPage.errors import ElementNotFoundError
from DrissionPage.items import ChromiumElement, ChromiumFrame, ChromiumTab
from loguru import logger
from rich import print
from config.log_config import setup_logging
from vtable_helper_advance import VTableHelper, WindowsClipboard

# ════════════════════ 初始化日志 ════════════════════
SCREENSHOT_DIR: Path = Path("log")
"""截图保存目录，断言失败时自动保存带时间戳的截图到此目录。"""

setup_logging(level="DEBUG", log_dir=SCREENSHOT_DIR)

# ════════════════════ 配置（换项目时修改这里） ════════════════════
TARGET_URL = "https://demo17-scm.hoolinks.com/scm-static/scm-admin/scm-admin/#/"
IFRAME_SELECTOR = 'css:div[role="tabpanel"][aria-hidden="false"] iframe'
TABLE_SELECTOR = ".vtable"
patt = re.compile(r"^\d$")
# ══════════════════════════════════════════════════════


# ════════════════════ 筛选辅助函数 ════════════════════
def catch_network_package(func):
    """
    装饰器：包裹点击方法或页面操作，动态监听指定的 URL 并开启重试机制。
    支持在调用被装饰方法时：
    1. 通过 kwargs 传入 url，如: func(..., url="api/xxx")
    2. 如果被装饰函数不接收 url 参数，可直接通过最后一个 positional 参数传入，如: click_search_button("api/xxx")
    自动识别 self.iframe_tab 或 tab 级别监听器。
    """

    @wraps(func)
    def wrapper(*args, **kwargs):
        # 1. 尝试从 kwargs 中提取 url
        url = kwargs.pop("url", None)

        # 2. 计算原函数能接收的最多 positional arguments 数量
        sig = inspect.signature(func)
        max_positional = sum(
            1
            for param in sig.parameters.values()
            if param.kind
            in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
        )
        has_var_positional = any(
            param.kind == inspect.Parameter.VAR_POSITIONAL for param in sig.parameters.values()
        )

        # 3. 如果没在 kwargs 中指定 url，并且传入的 args 数量超过了原函数能接受的数量，
        # 则认为最后一个 args 是 url 参数
        if url is None:
            if not has_var_positional and len(args) > max_positional:
                url = args[-1]
                args = args[:-1]
            else:
                url = "api/gateway/getRecordsByUserAndScene"

        # 4. 获取用于监听的 target 对象（支持 Page 实例的 self.iframe_tab，VTableHelper 的 self.tab，或全局函数的 tab 参数）
        first_arg = args[0]
        if hasattr(first_arg, "iframe_tab"):
            listener_target = first_arg.iframe_tab
        elif hasattr(first_arg, "tab"):
            listener_target = first_arg.tab
        else:
            listener_target = first_arg

        for _ in range(20):
            # 开启网络监听
            listener_target.listen.start(url, method="POST")

            # 执行原方法
            func(*args, **kwargs)

            ret = cast(DataPacket, listener_target.listen.wait(1, timeout=15))

            body = {}
            if ret and hasattr(ret, "response") and ret.response:
                raw_body = ret.response.body
                if isinstance(raw_body, str):
                    import json

                    try:
                        body = json.loads(raw_body)
                    except Exception:
                        pass
                elif isinstance(raw_body, dict):
                    body = raw_body

            if ret and body.get("ok", True):
                logger.success("VTable/页面更新成功")
                listener_target.listen.stop()
                return body.get("data")
            else:
                logger.warning("   ⚠️ 更新未成功，重新尝试...")
                listener_target.listen.stop()
                if hasattr(listener_target, "wait"):
                    listener_target.wait(0.3)
                else:
                    import time

                    time.sleep(0.3)
                continue
        logger.error("   ❌ 更新未成功")
        return False

    return wrapper


def _screenshot_path(label: str = "") -> Path:
    """生成带时间戳的截图路径。"""
    ts = datetime.now().strftime("%Y-%m-%d_%H-%M-%S_%f")[:23]  # 精确到毫秒
    filename = f"screenshot_{ts}"
    if label:
        # 清理文件名中的非法字符
        safe_label = "".join(c if c.isalnum() or c in "_-" else "_" for c in label)[:40]
        filename += f"_{safe_label}"
    return SCREENSHOT_DIR / f"{filename}.png"


def take_screenshot(tab: ChromiumTab, label: str = "") -> Path:
    """截取当前标签页全屏截图，保存到 log/ 目录。

    Parameters
    ----------
    tab : ChromiumTab
        浏览器标签页对象。
    label : str
        可选的描述标签，会附加到文件名中。

    Returns
    -------
    Path
        截图文件的路径。
    """
    path = _screenshot_path(label)
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    tab.get_screenshot(str(path))
    logger.info("📸 截图已保存: {}", path)
    return path


def get_filterMap(data):
    ret = {}
    filter_list = []

    def madeDic(fieldName, fieldCode, options) -> Any:
        tmp = {}
        for item in options:
            tmp[item["label"]] = item["value"]
        tmp["fieldCode"] = fieldCode
        ret[fieldName] = tmp

    for record in data:
        filter_list.append(
            (record.get("fieldName"), record.get("fieldCode"), record.get("componentType"))
        )
        if record["dataSourceConfig"] is None:
            continue
        if record.get("dataSourceConfig", {}).get("options"):
            madeDic(
                record["fieldName"],
                record["fieldCode"],
                record["dataSourceConfig"]["options"],
            )
    return ret, filter_list


def switch_menu(
    tab: ChromiumTab, menu_first_text: str, menu_second_text: str
) -> tuple[ChromiumFrame | None, dict | None, list | None]:
    """
    切换菜单，包括一级菜单和二级菜单，并返回 iframe 中的 tab。

    Parameters
    ----------
    tab : ChromiumTab
        浏览器标签页对象。
    menu_first_text : str
        一级菜单的名称。
    menu_second_text : str
        二级菜单的名称。

    Returns
    -------
    ChromiumFrame
        iframe 中的 tab。
    """

    dataPackage = tab_secondLayout(
        tab,
        menu_first_text,
        menu_second_text,
        use_search=True,
    )
    filter_map, filter_list = get_filterMap(dataPackage)
    iframe_tab = tab.get_frame(IFRAME_SELECTOR, timeout=2)

    if iframe_tab:
        logger.info(f"   ✅ {menu_second_text}切换成功")
        model_button = iframe_tab.ele("t:div@@class=page-query", timeout=5).ele(
            "xpath://button[@class='ant-btn ant-dropdown-trigger ant-btn-sm']", timeout=2
        )
        while True:
            iframe_tab.actions.move_to(model_button).click().wait(0.1)
            if iframe_tab.wait.ele_displayed(
                "xpath://li[text()='内联模式']", timeout=1, raise_err=False
            ):
                iframe_tab.actions.move_to(
                    iframe_tab.ele("xpath://li[text()='内联模式']", timeout=3)
                ).click()
                break
            else:
                break
        if iframe_tab.wait.ele_displayed("t:button@|text():展开", timeout=2, raise_err=False):
            iframe_tab.ele("t:button@|text():展开", timeout=2).click(
                by_js=True, timeout=1, wait_stop=True
            )
            logger.info("   ✅切换至内联模式")
        return iframe_tab, filter_map, filter_list
    else:
        logger.error("   ❌ 菜单切换失败")
        return None, None, None


def refresh_vtable(helper: VTableHelper, timeout: float = 15.0) -> bool:
    """
    刷新表格，挂载 window._vtable，等待表格加载完成（带轮询重试逻辑，以应对渲染延迟）。
    """
    import time

    start_time = time.time()
    while time.time() - start_time < timeout:
        try:
            if helper.refresh(table_selector=TABLE_SELECTOR):
                logger.success("   ✅ refresh() 成功")
                return True
        except Exception:
            pass
        time.sleep(0.5)
    logger.error("   ❌ refresh() 失败，超时未就绪")
    return False


class QueryPage:
    def __init__(
        self,
        tab: ChromiumTab,
        iframe_tab: ChromiumFrame,
        helper: VTableHelper,
        filter_map: dict[str, dict[str, str]],
    ):
        self.tab = tab
        self.iframe_tab = iframe_tab
        self.helper: VTableHelper = helper
        self.filter_map: dict[str, dict[str, str]] = filter_map

    # 根据筛选字段名  获取  筛选条件行
    def get_filter_row(self, filter_name: str) -> ChromiumElement:
        """根据筛选字段名，定位到该筛选条件所在的整行 ant-row。"""
        xpath = (
            'xpath://div[contains(@class,"ant-select-selection-selected-value")'
            f' and text()="{filter_name}"]'
            '/ancestor::div[contains(@class,"ant-row")][1]'
        )
        return self.iframe_tab.ele(xpath, timeout=3)

    # 获取筛选条件  运算符选择框（第2列
    def get_operator_select(self, row: ChromiumElement) -> list[str]:
        """获取筛选条件行中的运算符选择框（第2列 ant-col-8）。"""
        # 1. 确保之前没有残留的可见下拉菜单
        self.iframe_tab.wait.ele_hidden(
            'xpath://div[contains(@class,"ant-select-dropdown")'
            ' and not(contains(@class,"ant-select-dropdown-hidden"))]',
            timeout=2,
            raise_err=False,
        )
        operator_select = row.ele(
            'xpath:.//div[contains(@class,"ant-col-8")][2]'
            '//div[contains(@class,"ant-select-selection")]',
            timeout=3,
        )
        operator_select.click()
        self.iframe_tab.wait.ele_displayed(
            'xpath://div[contains(@class,"ant-select-dropdown")'
            ' and not(contains(@class,"ant-select-dropdown-hidden"))]'
            '//li[contains(@class,"ant-select-dropdown-menu-item")]',
            timeout=3,
        )
        operators = self.get_visible_dropdown_options()
        operator_select.click()

        # 2. 等待下拉菜单完全关闭
        self.iframe_tab.wait.ele_hidden(
            'xpath://div[contains(@class,"ant-select-dropdown")'
            ' and not(contains(@class,"ant-select-dropdown-hidden"))]',
            timeout=2,
            raise_err=False,
        )

        logger.info(
            f"可供选择的操作符有: {operators}",
        )
        return operators

    # 获取筛选条件  值选择框（第3列
    def get_value_select(self, row: ChromiumElement) -> list[str]:
        """获取筛选条件行中的值选择框（第3列 ant-col-8）。"""
        # 1. 确保之前没有残留的可见下拉菜单
        self.iframe_tab.wait.ele_hidden(
            'xpath://div[contains(@class,"ant-select-dropdown")'
            ' and not(contains(@class,"ant-select-dropdown-hidden"))]',
            timeout=2,
            raise_err=False,
        )
        value_select = row.ele(
            'xpath:.//div[contains(@class,"ant-col-8")][3]'
            '//div[contains(@class,"ant-select-selection")]',
            timeout=3,
        )
        value_select.click().wait(0.5)
        self.iframe_tab.wait.ele_displayed(
            'xpath://div[contains(@class,"ant-select-dropdown")'
            ' and not(contains(@class,"ant-select-dropdown-hidden"))]'
            '//li[contains(@class,"ant-select-dropdown-menu-item")]',
            timeout=3,
        )
        values = self.get_visible_dropdown_options()
        value_select.click()

        # 2. 等待下拉菜单完全关闭
        self.iframe_tab.wait.ele_hidden(
            'xpath://div[contains(@class,"ant-select-dropdown")'
            ' and not(contains(@class,"ant-select-dropdown-hidden"))]',
            timeout=2,
            raise_err=False,
        )

        logger.info(f"可供选择的值有: {values}")
        return values

    def get_visible_dropdown_options(self) -> list[str]:
        """获取当前可见（未隐藏）的下拉选项中的所有文本值。"""
        option_eles = cast(
            list[ChromiumElement],
            self.iframe_tab.eles(
                'xpath://div[contains(@class,"ant-select-dropdown")'
                ' and not(contains(@class,"ant-select-dropdown-hidden"))]'
                '//li[contains(@class,"ant-select-dropdown-menu-item")]',
                timeout=2,
            ),
        )
        return [ele.text.strip() for ele in option_eles if ele.text.strip()]

    def select_visible_dropdown_option(self, ac: Actions, content: str) -> None:
        """在当前可见的下拉菜单中选择指定文本的选项。"""
        option_eles = self.iframe_tab.eles(
            'xpath://div[contains(@class,"ant-select-dropdown")'
            ' and not(contains(@class,"ant-select-dropdown-hidden"))]'
            '//li[contains(@class,"ant-select-dropdown-menu-item")]'
        )
        for ele in option_eles:
            if ele.text.strip() == content:
                ac.move_to(ele, duration=0.1).click()
                return
        raise ElementNotFoundError(f"未能在下拉菜单中找到选项: {content}")

    @catch_network_package
    def click_search_button(self) -> None:
        """点击查询按钮（蓝色搜索图标按钮）。"""
        search_btn = self.iframe_tab.ele(
            'xpath://button[contains(@class,"ant-btn-primary")'
            ' and contains(@class,"ant-btn-icon-only")]'
            '//i[contains(@class,"anticon-search")]'
        )
        search_btn.click()

    def get_difference_colums(self):
        """
        获取筛选字段和VTable列名的差集
        Parameters
        ----------
        iframe_tab : ChromiumTab
            浏览器标签页对象。
        helper : VTableHelper
            VTableHelper对象。
        Returns
        -------
        tuple[list, list]
            返回两个列表的差集，第一个列表为筛选字段比VTable多的元素，第二个列表为VTable比筛选字段多的元素
        """
        all_filters = self.iframe_tab.eles('xpath:.//div[@class="ant-col-8"][1]').get.texts()
        vtable_headers = list(self.helper.get_column_headers().keys())[:-1]

        if filter_more := set(all_filters) - set(vtable_headers):
            logger.warning(f"筛选字段{len(all_filters)}个，比VTable多：{list(filter_more)}")
        if vtable_more := set(vtable_headers) - set(all_filters):
            logger.warning(f"VTable{len(vtable_headers)}个，比筛选字段多：{list(vtable_more)}")

    def get_difference_values(self, query_name, allowed_values):
        """
        获取两个列表的差集
        Parameters
        ----------
        allowed_values : list
            允许的值列表。
        vtable_values : list
            VTable的值列表。
        Returns
        -------
        tuple[list, list]
            返回两个列表的差集，第一个列表为允许的值比VTable多的元素，第二个列表为VTable比允许的值多的元素
        """
        vtable_values = list(set(self.helper.get_column_values(query_name)[1:]))
        if not allowed_values or not vtable_values:
            return
        diff1, diff2 = (
            set(allowed_values) - set(vtable_values),
            set(vtable_values) - set(allowed_values),
        )

        if diff1:
            logger.warning(f"筛选条件允许的值{len(diff1)}个，比VTable多：{diff1}")
        if diff2:
            logger.warning(f"VTable{len(diff2)}个，比筛选条件允许的值多：{diff2}")

    def validate_byOperator(
        self, query_name: str, operator: str, value: str, ret: bool | dict[str, str]
    ):
        """
        校验筛选条件
            Parameters
            ----------
            query_name : str
                查询条件的名称。
            operator : str
                查询条件的操作符。
            value : str
                查询条件的值。
        """
        pass_count = 0
        fail_count = 0
        if ret is False:
            take_screenshot(self.tab, f"{query_name}_{operator}_{value}")
            fail_count += 1
            return

        # 检查是否无数据（暂无数据提示出现，或者 VTable 元素隐藏/不存在）
        is_empty = False
        if self.iframe_tab.ele("text:暂无数据", timeout=0.5):
            is_empty = True
        elif self.iframe_tab.ele("css:.ant-empty", timeout=0.5):
            is_empty = True
        else:
            vtable_ele = self.iframe_tab.ele(f"css:{TABLE_SELECTOR}", timeout=0.5)
            if not vtable_ele or not vtable_ele.states.is_displayed:
                is_empty = True

        if is_empty:
            logger.success(f"  ✅ 通过 | [{operator}] {value} | 表格无数据（符合预期）")
            return

        try:
            column_values = self.helper.get_column_values(query_name)
            data_rows = column_values[1:]  # 跳过表头
            print(data_rows[:5])
            total_rows = len(data_rows)

            # ── 等于 ──
            if operator == "等于":
                bad_rows = [
                    (i + 2, v)
                    for i, v in enumerate(data_rows)
                    if (
                        v != self.filter_map.get(query_name, {}).get(value)
                        if patt.match(v)
                        else v != value
                    )
                ]
                if bad_rows:
                    first_bad = bad_rows[0]
                    msg = (
                        f"[等于] 期望全列为 [{value}]，"
                        f"共 {total_rows} 行，{len(bad_rows)} 行不符。"
                        f"首处异常: 第 {first_bad[0]} 行值为 [{first_bad[1]}]"
                    )
                    take_screenshot(self.tab, f"等于_不符_{value}")
                    logger.error("  ❌ {}", msg)
                    print(data_rows[:10])
                    fail_count += 1
                    # input("   按 Enter 继续...")
                else:
                    logger.success(
                        "  ✅ 通过 | [等于] {} | 共 {} 行全部匹配",
                        value,
                        total_rows,
                    )
                    pass_count += 1

            # ── 包含 ──
            elif operator == "包含":
                bad_rows = [(i + 2, v) for i, v in enumerate(data_rows) if v not in value]
                if bad_rows:
                    first_bad = bad_rows[0]
                    msg = (
                        f"[包含] 期望每行包含 [{value}]，"
                        f"共 {total_rows} 行，{len(bad_rows)} 行不包含。"
                        f"首处异常: 第 {first_bad[0]} 行值为 [{first_bad[1]}]"
                    )
                    take_screenshot(self.tab, f"包含_不符_{value}")
                    logger.error("  ❌ {}", msg)
                    fail_count += 1
                    # input("   按 Enter 继续...")

                else:
                    logger.success(
                        "  ✅ 通过 | [包含] {} | 共 {} 行全部包含",
                        value,
                        total_rows,
                    )
                    pass_count += 1

            # ── 不等于 ──
            elif operator == "不等于":
                bad_rows = [
                    (i + 2, v)
                    for i, v in enumerate(data_rows)
                    if (
                        v == self.filter_map.get(query_name, {}).get(value)
                        if patt.match(v)
                        else v == value
                    )
                ]
                if bad_rows:
                    first_bad = bad_rows[0]
                    msg = (
                        f"[不等于] 期望不含 [{value}]，"
                        f"共 {total_rows} 行，{len(bad_rows)} 行却等于该值。"
                        f"首处异常: 第 {first_bad[0]} 行"
                    )
                    take_screenshot(self.tab, f"不等于_异常_{value}")
                    logger.error("  ❌ {}", msg)
                    fail_count += 1
                else:
                    logger.success(
                        "  ✅ 通过 | [不等于] {} | 共 {} 行均不相等",
                        value,
                        total_rows,
                    )
                    pass_count += 1

        except Exception as e:
            logger.error("  💥 执行异常: {}", e)
            take_screenshot(
                self.tab,
                f"异常_{query_name}_{operator}_{value}",
            )
            fail_count += 1

    def validate_isEmpty(self, query_name: str, operator_text: str, ret: bool | dict[str, str]):
        """
        校验为空、不为空
        Parameters
        ----------
        query_name : str
            查询条件的名称。
        operator : str
            查询条件的操作符。
        value : str
            查询条件的值。
        """
        fail_count = 0
        pass_count = 0
        if operator_text == "为空":
            value_text = "IS_NULL"
        else:
            value_text = "IS_NOT_NULL"
        if ret is False:
            take_screenshot(self.tab, f"{query_name}_{operator_text}_{value_text}")
            fail_count += 1
            return fail_count

        # 检查是否无数据（暂无数据提示出现，或者 VTable 元素隐藏/不存在）
        is_empty = False
        if self.iframe_tab.ele("text:暂无数据", timeout=0.5):
            is_empty = True
        elif self.iframe_tab.ele("css:.ant-empty", timeout=0.5):
            is_empty = True
        else:
            vtable_ele = self.iframe_tab.ele(f"css:{TABLE_SELECTOR}", timeout=0.5)
            if not vtable_ele or not vtable_ele.states.is_displayed:
                is_empty = True

        if is_empty:
            if operator_text == "为空":
                logger.success("  ✅ 通过 | [为空] 表格无数据行（符合预期）")
                pass_count += 1
            else:
                logger.success("  ✅ 通过 | [不为空] 共 0 行均无空值")
                pass_count += 1
            return fail_count

        try:
            column_values = self.helper.get_column_values(query_name)
            data_rows = column_values[1:]  # 跳过表头
            print(data_rows[:5])
            total_rows = len(data_rows)
            # ── 为空 ──
            if operator_text == "为空":
                if total_rows > 0:
                    msg = f"[为空] 期望表格无数据行，实际有 {total_rows} 行"
                    take_screenshot(self.tab, f"为空_非空_{total_rows}行")
                    logger.error("  ❌ {}", msg)
                    fail_count += 1
                else:
                    logger.success("  ✅ 通过 | [为空] 表格无数据行（符合预期）")
                    pass_count += 1

            # ── 不为空 ──
            elif operator_text == "不为空":
                empty_rows = [i + 2 for i, v in enumerate(data_rows) if v == ""]
                if empty_rows:
                    msg = (
                        f"[不为空] 期望无空值，共 {total_rows} 行，"
                        f"{len(empty_rows)} 行为空。首处: 第 {empty_rows[0]} 行"
                    )
                    take_screenshot(self.tab, "不为空_有空值")
                    logger.error("  ❌ {}", msg)
                    fail_count += 1
                else:
                    logger.success(
                        "  ✅ 通过 | [不为空] 共 {} 行均无空值",
                        total_rows,
                    )
                    pass_count += 1
        except Exception as e:
            logger.error("  💥 执行异常: {}", e)
            take_screenshot(
                self.tab,
                f"异常_{query_name}_{operator_text}",
            )
            fail_count += 1

    def add_query_byDrop(
        self,
        query_name: str,
        query_condition: dict[str, str | list[str] | None] = {},
        is_search: bool = False,
    ):
        """
        添加下拉查询条件
            Parameters
            ----------
            query_name : str
                查询条件的名称。
            query_condition : dict[str, str | list[str]]
                查询条件的条件，键为查询操作符，值为查询值（可以是字符串或字符串列表）。
            is_search : bool
                是否搜索。
        """
        try:
            row = self.get_filter_row(query_name)
            allowed_operators = self.get_operator_select(row)
            allowed_values = self.get_value_select(row)
            self.get_difference_colums()
            self.get_difference_values(query_name, allowed_values)

            # 定位选择框元素以便后续点击展开下拉菜单
            operator_select_ele = row.ele(
                'xpath:.//div[contains(@class,"ant-col-8")][2]'
                '//div[contains(@class,"ant-select-selection")]',
                timeout=3,
            )
            value_select_ele = row.ele(
                'xpath:.//div[contains(@class,"ant-col-8")][3]'
                '//div[contains(@class,"ant-select-selection")]',
                timeout=3,
            )

        except ElementNotFoundError as e:
            logger.error("   ❌ 筛选字段 {} 未找到: {}", query_name, e)
            return

        for operator, val in query_condition.items():
            # 1. 验证并选择操作符
            if operator not in allowed_operators:
                logger.warning(f"   ⚠️ 操作符 {operator} 不在可选列表中: {allowed_operators}")
            # 循环确保操作符下拉框成功展开
            for _ in range(3):
                operator_select_ele.click()
                if self.iframe_tab.wait.ele_displayed(
                    'xpath://div[contains(@class,"ant-select-dropdown")'
                    ' and not(contains(@class,"ant-select-dropdown-hidden"))]'
                    '//li[contains(@class,"ant-select-dropdown-menu-item")]',
                    timeout=1.5,
                    raise_err=False,
                ):
                    break
                logger.warning("   ⚠️ 操作符下拉列表未展开，尝试重新点击...")
            self.select_visible_dropdown_option(self.iframe_tab.actions, operator)
            self.iframe_tab.wait.ele_hidden(
                'xpath://div[contains(@class,"ant-select-dropdown")'
                ' and not(contains(@class,"ant-select-dropdown-hidden"))]',
                timeout=2,
                raise_err=False,
            )
            if operator in ["为空", "不为空"]:
                if is_search:
                    ret = self.click_search_button(url="hoolinks.com/api/gateway")
                    self.validate_isEmpty(query_name, operator, ret)
                self.iframe_tab.wait(1)
                continue

            # 2. 验证并选择值 (去重以防止重复选择产生UI异常)
            val_list = [val] if isinstance(val, str) else val or allowed_values
            seen = set()
            val_list = [x for x in val_list if not (x in seen or seen.add(x))]

            for v in val_list:
                if v not in allowed_values:
                    logger.warning(f"   ⚠️ 值 {v} 不在可选列表中: {allowed_values}")
                    continue

                # 循环确保值下拉框成功展开
                for _ in range(3):
                    value_select_ele.click()
                    if self.iframe_tab.wait.ele_displayed(
                        'xpath://div[contains(@class,"ant-select-dropdown")'
                        ' and not(contains(@class,"ant-select-dropdown-hidden"))]'
                        '//li[contains(@class,"ant-select-dropdown-menu-item")]',
                        timeout=1.5,
                        raise_err=False,
                    ):
                        break
                    logger.warning("   ⚠️ 值下拉列表未展开，尝试重新点击...")
                    self.iframe_tab.wait(0.2)

                # 如果下拉框是可搜索的，输入搜索文本以过滤（防止长列表虚拟滚动导致元素未加载）
                try:
                    search_input = value_select_ele.ele(
                        "css:input.ant-select-search__field", timeout=0.5
                    )
                    if search_input:
                        search_input.input(v, clear=True)
                        self.iframe_tab.wait(0.2)
                except Exception:
                    pass

                self.select_visible_dropdown_option(self.iframe_tab.actions, v)
                self.iframe_tab.wait.ele_hidden(
                    'xpath://div[contains(@class,"ant-select-dropdown")'
                    ' and not(contains(@class,"ant-select-dropdown-hidden"))]',
                    timeout=2,
                    raise_err=False,
                )
                if is_search:
                    ret = self.click_search_button(url="hoolinks.com/api/gateway")
                    self.validate_byOperator(query_name, operator, v, ret)

        self.iframe_tab.ele("t:button@|text():重置", timeout=1).click(by_js=True, timeout=1)

    def filter_select_all_combinations(
        self,
        query_name: str,
        is_search: bool = False,
    ):
        """
        遍历筛选字段的所有组合（每个字段的所有可选值）
        """
        try:
            row = self.get_filter_row(query_name)
            allowed_operators = self.get_operator_select(row)
        except ElementNotFoundError as e:
            logger.error("   ❌ 筛选字段 {} 未找到: {}", query_name, e)
            return

        # 1. 生产所有操作符对应值为 None 的字典
        query_condition = dict.fromkeys(allowed_operators)

        # 2. 直接复用现有的 add_query_byDrop 执行完整遍历与校验
        self.add_query_byDrop(query_name, query_condition, is_search)


@catch_network_package
def tab_secondLayout(
    tab: ChromiumTab, menu_first_text: str, menu_second_text: str, use_search: bool = True
):
    """
    切换二级标签页
    Parameters
    ----------
    tab : ChromiumTab
        浏览器标签页对象。
    menu_second_text : str
        二级标签页名称。
    """
    if tab.wait.ele_displayed(
        f"t:span@@class=ant-dropdown-trigger@@text()={menu_second_text}", timeout=0.5
    ):
        cast(
            ChromiumElement,
            tab.ele(f"t:span@@class=ant-dropdown-trigger@@text()={menu_second_text}").next(index=1),
        ).click(by_js=True, timeout=1)

    if use_search:
        if tab.wait.ele_displayed(
            cast(
                ChromiumElement,
                tab.ele("t:span@@class=ant-select-selection__clear", index=1, timeout=2),
            ),
            timeout=0.5,
        ):
            tab.actions.click(
                cast(
                    ChromiumElement,
                    tab.ele("t:span@@class=ant-select-selection__clear", index=1, timeout=2),
                )
            )

        # cast(
        #     ChromiumElement,
        #     tab.ele("t:div@@class=ant-select-selection__placeholder@@text():到达菜单").parent(1),
        # ).ele("t:input@@class=ant-select-search__field").wait(0.2).input("物料申请单\n", clear=True)

        tab.actions.move_to(
            cast(
                ChromiumElement,
                tab.ele("t:div@@class=ant-select-selection__placeholder@@text():到达菜单")
                .parent(1)
                .ele("t:input@@class=ant-select-search__field"),
            )
        ).click().type(f"{menu_second_text}", 0.1)
        tab.actions.move_to(
            cast(
                ChromiumElement,
                tab.ele(f'xpath://li[text()="{menu_second_text}"]', timeout=10),
            )
        ).click()

    else:
        if tab.wait.ele_displayed(
            f"t:span@@class=ant-dropdown-trigger@@text()={menu_second_text}", timeout=1
        ):
            cast(
                ChromiumElement,
                tab.ele(f"t:span@@class=ant-dropdown-trigger@@text()={menu_second_text}").next(
                    index=1
                ),
            ).click(by_js=True, timeout=1)

        menu_first_level = cast(
            ChromiumElement,
            tab.ele(
                f'xpath://div[contains(@class, "ant-menu-submenu-title") and .//*[text()="{menu_first_text}"]]',
                timeout=1,
            ),
        )

        if menu_first_level.attr("aria-expanded") == "true":
            logger.info(f"   ✅ {menu_first_text}已展开")
        else:
            logger.info(f"   ❌ {menu_first_text}未展开")
            tab.actions.move_to(menu_first_level).click()

        menu_second_level = cast(ChromiumElement, menu_first_level.next("t:ul")).ele(
            f"t:li@@text()={menu_second_text}", timeout=3
        )
        menu_second_level.click(by_js=True, timeout=3)


def test():
    logger.info("🚀 启动浏览器...")
    co = ChromiumOptions(ini_path="./config/dp_configs.ini")
    browser = Chromium(addr_or_opts=co)
    tab = cast(ChromiumTab, browser.latest_tab)

    helper = VTableHelper(
        tab,
        iframe_selector=IFRAME_SELECTOR,
        show_trail=False,
    )
    logger.info("=" * 60)
    menu_first_text = "库存管理"
    menu_second_text = "调拨订单"

    iframe_tab, filter_map, filter_list = switch_menu(tab, menu_first_text, menu_second_text)

    if iframe_tab and filter_map:
        iframe_tab.actions.show_trail(True)
        logger.info("   🧪 测试 1: refresh() — 挂载 window._vtable")
        if not refresh_vtable(helper):
            return None
    else:
        return None
    query = QueryPage(tab, iframe_tab, helper, filter_map)

    # filter_name = "商品分类"
    # query.add_query_byDrop(filter_name, {"等于": None}, True)
    print(filter_list)
    if filter_list:
        for filter_name in filter_list:
            query.filter_select_all_combinations(filter_name[0], True)
        iframe_tab.actions.show_trail(False)


if __name__ == "__main__":
    test()
