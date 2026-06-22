from __future__ import annotations

import time
from datetime import datetime
from pathlib import Path
from typing import Any, List, cast

import httpx
from config.log_config import setup_logging
from DrissionPage import Chromium, ChromiumOptions
from DrissionPage._functions.elements import ChromiumElementsList
from DrissionPage._units.listener import DataPacket
from DrissionPage.common import Actions
from DrissionPage.errors import ElementNotFoundError
from DrissionPage.items import ChromiumElement, ChromiumFrame, ChromiumTab
from loguru import logger
from rich import print
from vtable_helper_advance import VTableHelper, WindowsClipboard

# ════════════════════ 初始化日志 ════════════════════
SCREENSHOT_DIR: Path = Path("log")
"""截图保存目录，断言失败时自动保存带时间戳的截图到此目录。"""

setup_logging(level="DEBUG", log_dir=SCREENSHOT_DIR)

# ════════════════════ 配置（换项目时修改这里） ════════════════════
TARGET_URL = "https://demo17-scm.hoolinks.com/scm-static/scm-admin/scm-admin/#/"
IFRAME_SELECTOR = 'css:div[role="tabpanel"][aria-hidden="false"] iframe'
TABLE_SELECTOR = ".vtable"
# ══════════════════════════════════════════════════════


def get_filterMap():
    headers = {
        "Accept": "*/*",
        "Accept-Language": "zh-CN,zh;q=0.9,en-US;q=0.8,en;q=0.7",
        "Cache-Control": "no-cache",
        "Connection": "keep-alive",
        "Content-Type": "application/json",
        "Origin": "https://demo17-scm.hoolinks.com",
        "Referer": "https://demo17-scm.hoolinks.com/",
        "Sec-Fetch-Dest": "empty",
        "Sec-Fetch-Mode": "cors",
        "Sec-Fetch-Site": "same-site",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/148.0.0.0 Safari/537.36",
        "Cookie": "SESSION=4aef55e5-d9a7-46f5-a6a5-958bb109535c; HL-Access-Token=ODlhMjZkZDYtNTA2Yy00NTIyLWI3OWMtZDQ3NTQyNzZiNmQ5; UCTOKEN=ODlhMjZkZDYtNTA2Yy00NTIyLWI3OWMtZDQ3NTQyNzZiNmQ5; SYSSOURCE=SCM; UCTOKEN=ODlhMjZkZDYtNTA2Yy00NTIyLWI3OWMtZDQ3NTQyNzZiNmQ5; HL-Access-Token=ODlhMjZkZDYtNTA2Yy00NTIyLWI3OWMtZDQ3NTQyNzZiNmQ5",
        "HL-Access-Token": "ODlhMjZkZDYtNTA2Yy00NTIyLWI3OWMtZDQ3NTQyNzZiNmQ5",
        "sec-ch-ua": '"Chromium";v="148", "Google Chrome";v="148", "Not/A)Brand";v="99"',
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": '"Windows"',
    }
    url = "https://demo17-api.hoolinks.com//scmpsm/base/sys_query_component_field_config/page"
    data = {
        "current": 1,
        "size": 200,
        "sceneCode": "psm_purchase_application_order_list",
    }
    response = httpx.post(url, headers=headers, json=data).json()
    ret = {}

    def madeDic(fieldName, fieldCode, options) -> Any:
        tmp = {}
        for item in options:
            tmp[item["label"]] = item["value"]
        tmp["fieldCode"] = fieldCode
        ret[fieldName] = tmp

    filter_list = []
    if response["ok"]:
        records = response["data"]["records"]
        for record in records:
            filter_list.append(
                (
                    record.get("fieldName"),
                    record.get("fieldCode"),
                    record.get("componentType"),
                )
            )
            if record["dataSourceConfig"] is None:
                continue
            if record.get("dataSourceConfig", {}).get("options"):
                madeDic(
                    record["fieldName"],
                    record["fieldCode"],
                    record["dataSourceConfig"]["options"],
                )
    else:
        print(response["msg"])
        return None
    return ret, filter_list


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


class DropdownSelector:
    def __init__(
        self, tab: ChromiumTab, iframe_tab: ChromiumFrame, helper: VTableHelper
    ):
        self.tab = tab
        self.iframe_tab = iframe_tab
        self.helper = helper

    # ════════════════════ 筛选辅助函数 ════════════════════
    def get_filter_row(self, filter_name: str) -> ChromiumElement:
        """根据筛选字段名，定位到该筛选条件所在的整行 ant-row。"""
        xpath = (
            'xpath://div[contains(@class,"ant-select-selection-selected-value")'
            f' and text()="{filter_name}"]'
            '/ancestor::div[contains(@class,"ant-row")][1]'
        )
        return self.iframe_tab.ele(xpath, timeout=3)

    def get_operator_select(self, row: ChromiumElement) -> ChromiumElement:
        """获取筛选条件行中的运算符选择框（第2列 ant-col-8）。"""
        return row.ele(
            'xpath:.//div[contains(@class,"ant-col-8")][2]'
            '//div[contains(@class,"ant-select-selection")]',
            timeout=3,
        )

    def get_value_select(self, row: ChromiumElement) -> ChromiumElement:
        """获取筛选条件行中的值选择框（第3列 ant-col-8）。"""
        return row.ele(
            'xpath:.//div[contains(@class,"ant-col-8")][3]'
            '//div[contains(@class,"ant-select-selection")]'
        )

    def get_visible_dropdown_options(self) -> List[str]:
        """获取当前可见（未隐藏）的下拉选项中的所有文本值。"""
        time.sleep(1)
        option_eles = cast(
            list[ChromiumElement],
            self.iframe_tab.eles(
                'xpath://div[contains(@class,"ant-select-dropdown")'
                ' and not(contains(@class,"ant-select-dropdown-hidden"))]'
                '//li[contains(@class,"ant-select-dropdown-menu-item")]'
            ),
        )
        return [ele.text.strip() for ele in option_eles if ele.text.strip()]

    def select_visible_dropdown_option(self, ac: Actions, option_text: str) -> None:
        """在当前可见的下拉菜单中选择指定文本的选项。"""
        option = self.iframe_tab.ele(
            'xpath://div[contains(@class,"ant-select-dropdown")'
            ' and not(contains(@class,"ant-select-dropdown-hidden"))]'
            f'//li[contains(@class,"ant-select-dropdown-menu-item")'
            f' and text()="{option_text}"]'
        )
        ac.move_to(option, duration=0.1).click()

    def click_search_button(self) -> None:
        """点击查询按钮（蓝色搜索图标按钮）。"""
        search_btn = self.iframe_tab.ele(
            'xpath://button[contains(@class,"ant-btn-primary")'
            ' and contains(@class,"ant-btn-icon-only")]'
            '//i[contains(@class,"anticon-search")]'
        )
        search_btn.click()

    def wait_vtable_update(
        self, filter_name: str, value_text: str, filter_map: dict, timeout: float = 30.0
    ) -> bool:
        """等待 VTable 内部数据更新完成。"""
        for _ in range(20):
            self.iframe_tab.listen.start("hoolinks.com/api/gateway", method="POST")
            self.click_search_button()

            ret = cast(
                DataPacket, self.iframe_tab.listen.wait(1, timeout=min(timeout, 10))
            )

            if flag := value_text in str(ret.request.postData):
                pass
            else:
                if map_name := filter_map.get(filter_name):
                    for item in ret.request.postData.get("conditions", []):
                        if item.get("fieldCode") != map_name.get("fieldCode"):
                            continue
                        if map_name.get(value_text, "") == item.get("value"):
                            flag = True
                            break
                else:
                    logger.error("   ❌ 网络出现波动货接口字段异常！")
                    flag = False

            if ret.response.body.get("ok", False) and flag:
                logger.success("VTable 更新成功")
                self.iframe_tab.listen.stop()
                return True
            else:
                logger.warning("   ⚠️ VTable 未更新成功，重新尝试...")
                self.iframe_tab.listen.stop()
                time.sleep(0.5)
                continue
        logger.warning("   ❌ VTable 未更新成功，超时")
        return False

    # ════════════════════ 核心遍历逻辑 ════════════════════

    def filter_select_all_combinations(
        self,
        filter_name: str,
        filter_map: dict,
    ) -> None:
        """双层循环遍历指定筛选条件的所有运算符和状态值组合。"""
        sep = "─" * 60
        logger.info("\n{}", sep)
        logger.info("🔍 开始遍历筛选条件: [{}]", filter_name)

        try:
            row = self.get_filter_row(filter_name)
            operator_select = self.get_operator_select(row)
            value_select = self.get_value_select(row)

        except ElementNotFoundError as e:
            logger.error("   ❌ 筛选字段 {} 未找到: {}", filter_name, e)
            return

        # 收集所有可选的运算符
        operator_select.click()
        self.iframe_tab.wait.ele_displayed(
            'xpath://div[contains(@class,"ant-select-dropdown")'
            ' and not(contains(@class,"ant-select-dropdown-hidden"))]'
            '//li[contains(@class,"ant-select-dropdown-menu-item")]',
            timeout=3,
        )
        operators = self.get_visible_dropdown_options()
        operator_select.click()
        logger.info("📋 运算符: {}", operators)

        # 收集所有可选的状态值
        value_select.click()
        self.iframe_tab.wait.ele_displayed(
            'xpath://div[contains(@class,"ant-select-dropdown")'
            ' and not(contains(@class,"ant-select-dropdown-hidden"))]'
            '//li[contains(@class,"ant-select-dropdown-menu-item")]'
        )
        values = self.get_visible_dropdown_options()
        logger.info("  📋 状态值: {}", values)

        pass_count = 0
        fail_count = 0

        for operator_text in operators:
            logger.info("\n  {} 运算符 [{}] {}", sep[:20], operator_text, sep[:20])

            ac = self.iframe_tab.actions.move_to(operator_select, duration=0.1).click()
            self.iframe_tab.wait.ele_displayed(
                'xpath://div[contains(@class,"ant-select-dropdown")'
                ' and not(contains(@class,"ant-select-dropdown-hidden"))]'
                '//li[contains(@class,"ant-select-dropdown-menu-item")]',
                timeout=3,
            )
            self.select_visible_dropdown_option(ac, operator_text)
            time.sleep(0.2)
            if operator_text in ["为空", "不为空"]:
                if operator_text == "为空":
                    value_text = "IS_NULL"
                else:
                    value_text = "IS_NOT_NULL"
                flag_update = self.wait_vtable_update(
                    filter_name, value_text, filter_map
                )
                if not flag_update:
                    take_screenshot(
                        self.tab, f"{filter_name}_{operator_text}_{value_text}"
                    )
                    fail_count += 1
                    continue

                try:
                    column_values = self.helper.get_column_values(filter_name)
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
                            logger.success(
                                "  ✅ 通过 | [为空] 表格无数据行（符合预期）"
                            )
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
                        f"异常_{filter_name}_{operator_text}",
                    )
                    fail_count += 1
                finally:
                    ac = self.iframe_tab.actions.move_to(
                        operator_select, duration=0.1
                    ).click()
                    self.iframe_tab.wait.ele_displayed(
                        'xpath://div[contains(@class,"ant-select-dropdown")'
                        ' and not(contains(@class,"ant-select-dropdown-hidden"))]'
                        '//li[contains(@class,"ant-select-dropdown-menu-item")]',
                        timeout=3,
                    )
                    self.select_visible_dropdown_option(ac, "等于")
                    continue

            for value_text in values:
                logger.info(
                    "  ▶ 筛选: [{}] {} [{}]",
                    filter_name,
                    operator_text,
                    value_text,
                )

                ac = self.iframe_tab.actions.move_to(value_select, duration=0.1).click()
                self.iframe_tab.wait.ele_displayed(
                    'xpath://div[contains(@class,"ant-select-dropdown")'
                    ' and not(contains(@class,"ant-select-dropdown-hidden"))]'
                    '//li[contains(@class,"ant-select-dropdown-menu-item")]'
                )
                value_select.input(value_text)
                self.select_visible_dropdown_option(ac, value_text)
                time.sleep(0.2)

                flag_update = self.wait_vtable_update(
                    filter_name, value_text, filter_map
                )
                if not flag_update:
                    take_screenshot(
                        self.tab, f"{filter_name}_{operator_text}_{value_text}"
                    )
                    fail_count += 1
                    continue

                try:
                    column_values = self.helper.get_column_values(filter_name)
                    data_rows = column_values[1:]  # 跳过表头
                    print(data_rows[:5])
                    total_rows = len(data_rows)

                    # ── 等于 ──
                    if operator_text == "等于":
                        bad_rows = [
                            (i + 2, v)
                            for i, v in enumerate(data_rows)
                            if v != value_text
                        ]
                        if bad_rows:
                            first_bad = bad_rows[0]
                            msg = (
                                f"[等于] 期望全列为 [{value_text}]，"
                                f"共 {total_rows} 行，{len(bad_rows)} 行不符。"
                                f"首处异常: 第 {first_bad[0]} 行值为 [{first_bad[1]}]"
                            )
                            take_screenshot(self.tab, f"等于_不符_{value_text}")
                            logger.error("  ❌ {}", msg)
                            print(data_rows[:10])
                            fail_count += 1
                            # input("   按 Enter 继续...")
                        else:
                            logger.success(
                                "  ✅ 通过 | [等于] {} | 共 {} 行全部匹配",
                                value_text,
                                total_rows,
                            )
                            pass_count += 1

                    # ── 包含 ──
                    elif operator_text == "包含":
                        bad_rows = [
                            (i + 2, v)
                            for i, v in enumerate(data_rows)
                            if value_text not in v
                        ]
                        if bad_rows:
                            first_bad = bad_rows[0]
                            msg = (
                                f"[包含] 期望每行包含 [{value_text}]，"
                                f"共 {total_rows} 行，{len(bad_rows)} 行不包含。"
                                f"首处异常: 第 {first_bad[0]} 行值为 [{first_bad[1]}]"
                            )
                            take_screenshot(self.tab, f"包含_不符_{value_text}")
                            logger.error("  ❌ {}", msg)
                            fail_count += 1
                            # input("   按 Enter 继续...")

                        else:
                            logger.success(
                                "  ✅ 通过 | [包含] {} | 共 {} 行全部包含",
                                value_text,
                                total_rows,
                            )
                            pass_count += 1

                    # ── 不等于 ──
                    elif operator_text == "不等于":
                        bad_rows = [
                            (i + 2, v)
                            for i, v in enumerate(data_rows)
                            if v == value_text
                        ]
                        if bad_rows:
                            first_bad = bad_rows[0]
                            msg = (
                                f"[不等于] 期望不含 [{value_text}]，"
                                f"共 {total_rows} 行，{len(bad_rows)} 行却等于该值。"
                                f"首处异常: 第 {first_bad[0]} 行"
                            )
                            take_screenshot(self.tab, f"不等于_异常_{value_text}")
                            logger.error("  ❌ {}", msg)
                            fail_count += 1
                        else:
                            logger.success(
                                "  ✅ 通过 | [不等于] {} | 共 {} 行均不相等",
                                value_text,
                                total_rows,
                            )
                            pass_count += 1

                except Exception as e:
                    logger.error("  💥 执行异常: {}", e)
                    take_screenshot(
                        self.tab,
                        f"异常_{filter_name}_{operator_text}_{value_text}",
                    )
                    fail_count += 1

        logger.info("\n{}", sep)
        logger.info(
            "🏁 筛选条件 [{}] 遍历完成 | ✅ {} 通过  ❌ {} 失败",
            filter_name,
            pass_count,
            fail_count,
        )
        logger.info("{}\n", sep)
        self.iframe_tab.actions.move_to(value_select).move_to(
            value_select.child("xpath://span[1]")
        ).click()


class DateRangeSelector:
    """
    :param IFRAME:
    :param CONDITTION:
    :param DATE_STR: Example->2026/05/01~2026/05/31
    """

    MONTH_ZH_MAP = {
        1: "一月",
        2: "二月",
        3: "三月",
        4: "四月",
        5: "五月",
        6: "六月",
        7: "七月",
        8: "八月",
        9: "九月",
        10: "十月",
        11: "十一月",
        12: "十二月",
    }

    DATE_LEFT_PART = "t:div@@class=ant-calendar-range-part ant-calendar-range-left"
    DATE_RIGHT_PART = "t:div@@class=ant-calendar-range-part ant-calendar-range-right"
    YEAR_SELECT = "t:a@@class=ant-calendar-year-select"
    YEAR_CLICK = "t:a@@class=ant-calendar-year-panel-year@@text()={}"
    MONTH_SELECT = "t:a@@class=ant-calendar-month-select"
    MONTH_CLICK = "t:a@@class=ant-calendar-month-panel-month@@text()={}"
    DAY_CLICK = "t:td@@title={}"
    CONDITTION = "t:div@@class=ant-col-8@@tx()={}"

    def __init__(self, tab: ChromiumTab, IFRAME: ChromiumFrame, helper: VTableHelper):
        self.tab = tab
        self.iframe = IFRAME
        self.ac = self.iframe.actions
        self.ac.show_trail(True)
        self.helper = helper

    def start(self, condition: str, DATE_STR: str):
        # 1. 解析日期
        left_date, right_date = DATE_STR.split("~")
        left_year, left_month, left_day = left_date.split("/")
        right_year, right_month, right_day = right_date.split("/")
        self.iframe("t:button@@text()=重置").wait.has_rect(timeout=2).click()
        # 2. 点击条件展开日历
        date_button = cast(
            ChromiumElement,
            self.iframe.ele(self.CONDITTION.format(condition), timeout=2).next(
                index=-1, timeout=2
            ),
        )("t:span@@class=ant-calendar-picker", timeout=2).wait.has_rect(timeout=2)
        self.ac.move_to(date_button).click()

        month_minus = self.iframe(
            "xpath://div[@class='ant-calendar-range-part ant-calendar-range-right']//a[last()]"
        ).text

        # 3. 获取左侧面板
        left_part = self.iframe.ele(self.DATE_LEFT_PART).wait.displayed(timeout=3)

        # 4. 获取右侧面板
        right_part = self.iframe.ele(self.DATE_RIGHT_PART).wait.displayed(timeout=3)

        # 5. 核心逻辑：判断是否同年同月
        is_same_month = (left_year == right_year) and (
            int(left_month) == int(right_month)
        )
        if is_same_month:
            if int(left_month) < int(month_minus[:-1]):
                # 1. 切换左侧面板到目标年月
                self._switch_ym(left_part, left_year, left_month)
                # 【情况 A：同年同月】在同一个面板连续点击两次
                self.ac.move_to(
                    left_part.ele(self.DAY_CLICK.format(left_date)), duration=0
                ).click().wait(0.3)
                self.ac.move_to(
                    left_part.ele(self.DAY_CLICK.format(right_date)), duration=0
                ).click()
            else:
                # 1. 切换右侧面板到目标年月
                self._switch_ym(right_part, right_year, right_month)
                # 【情况 A：同年同月】在同一个面板连续点击两次
                self.ac.move_to(
                    right_part.ele(self.DAY_CLICK.format(left_date)), duration=0
                ).click().wait(0.3)
                self.ac.move_to(
                    right_part.ele(self.DAY_CLICK.format(right_date)), duration=0
                ).click()
        else:
            if int(left_month) < int(month_minus[:-1]):
                # 1. 切换左侧面板到目标年月
                self._switch_ym(left_part, left_year, left_month)

                # 【情况 B：跨月/跨年】分别操作左右面板
                self.ac.move_to(
                    left_part.ele(self.DAY_CLICK.format(left_date)), duration=0
                ).click().wait(0.3)

                # 右侧面板也需要先切换到目标年月，否则可能找不到日期
                self._switch_ym(right_part, right_year, right_month)
                self.ac.move_to(
                    right_part.ele(self.DAY_CLICK.format(right_date)), duration=0
                ).click()
            else:
                self._switch_ym(right_part, right_year, right_month)

                self.ac.move_to(
                    right_part.ele(self.DAY_CLICK.format(right_date)), duration=0
                ).click().wait(0.3)
                self._switch_ym(left_part, left_year, left_month)
                self.ac.move_to(
                    left_part.ele(self.DAY_CLICK.format(left_part)), duration=0
                ).click()

        # 操作完成后关闭鼠标轨迹
        self.ac.show_trail(False)
        left_dt = datetime.strptime(left_date, "%Y/%m/%d")
        right_dt = datetime.strptime(right_date, "%Y/%m/%d")
        return (int(left_dt.timestamp() * 1000), int(right_dt.timestamp() * 1000))

    def _switch_ym(self, panel, year, month):
        """辅助方法：在指定面板中切换到目标年月"""
        # 1. 点击年份按钮，进入年份面板
        self.ac.move_to(panel.ele(self.YEAR_SELECT), duration=0).click().wait(0.2)

        # 2. 选择具体年份
        self.ac.move_to(
            panel.ele(self.YEAR_CLICK.format(year)), duration=0
        ).click().wait(0.2)

        # 3. 点击月份按钮, 直接在月份面板选择月份
        self.ac.move_to(panel.ele(self.MONTH_SELECT), duration=0).click()

        month_text = self.MONTH_ZH_MAP[int(month)]
        self.ac.move_to(
            panel.ele(self.MONTH_CLICK.format(month_text)), duration=0
        ).click().wait(0.2)

    def click_search_button(self) -> None:
        """点击查询按钮（蓝色搜索图标按钮）。"""
        search_btn = self.iframe.ele(
            'xpath://button[contains(@class,"ant-btn-primary")'
            ' and contains(@class,"ant-btn-icon-only")]'
            '//i[contains(@class,"anticon-search")]'
        )
        search_btn.click()

    def wait_vtable_update(self, date_str: str, timeout: float = 30.0) -> bool:
        """等待 VTable 内部数据更新完成。"""
        self.iframe.listen.start("hoolinks.com/api/gateway", method="POST")
        self.click_search_button()

        ret = cast(DataPacket, self.iframe.listen.wait(1, timeout=min(timeout, 10)))
        flag = False
        current_date_list = date_str.replace("/", "-").split("~")
        request_body = ret.request.postData
        if current_date_list in request_body.values() or (
            current_date_list[0] in request_body.get("planDate", "")
            and current_date_list[1] in request_body.get("planDateEnd", "")
        ):
            flag = True

        if ret.response.body.get("msg", "") == "查询成功！" and flag:
            logger.success("VTable 更新成功")
            self.iframe.listen.stop()
            return True
        else:
            logger.warning("   ⚠️ VTable 未更新成功，重新尝试...")
            self.iframe.listen.stop()
            return False

    def search_by_date(self, condition: str, date_str: str):
        left_dt, right_dt = self.start(condition, date_str)
        flag_update = self.wait_vtable_update(date_str)
        if not flag_update:
            take_screenshot(self.tab, f"{condition}_{date_str}")
            return
        time.sleep(0.2)

        column_values = self.helper.get_column_values(condition)

        data_rows = column_values[1:]  # 跳过表头
        print(data_rows[:5])
        total_rows = len(data_rows)
        bad_rows = [
            (i + 2, v)
            for i, v in enumerate(data_rows)
            if int(v) > right_dt or int(v) < left_dt
        ]
        if bad_rows:
            first_bad = bad_rows[0]
            msg = (
                f"{condition} 为 [{date_str}]，"
                f"共 {total_rows} 行，{len(bad_rows)} 行的数据不在指定日期范围内。"
                f"首处异常: 第 {first_bad[0]} 行"
            )
            take_screenshot(self.tab, f"不等于_异常_{condition}")
            logger.error("  ❌ {}", msg)
        else:
            logger.success(
                "  ✅ 通过 | {} | 共 {} 行均在指定日期范围内",
                condition,
                total_rows,
            )


def tab_to_start(iframe_tab: ChromiumFrame, tab_name: str) -> str:
    """
    切换到包含虚拟表格的标签页
    :param iframe_tab: 包含虚拟表格的 iframe 元素
    """
    flag = iframe_tab.wait.ele_displayed(
        'css:div[class="ant-tabs-bar"][role="tablist"]', timeout=1
    )
    if flag:
        iframe_tab.actions.move_to(
            iframe_tab.ele(f'xpath://div[text()="{tab_name}"]')
        ).click()
    else:
        return ""
    iscontinue = iframe_tab.ele(
        'css:div[role="tabpanel"][aria-hidden="false"]'
    ).wait.displayed(timeout=2, raise_err=False)
    if not iscontinue:
        return ""
    return 'div[role="tabpanel"][aria-hidden="false"] div'


def cycle_control_dropdown(tab, iframe_tab, helper, filter_list, filter_map):
    # filter_name = WindowsClipboard.get_text().strip()

    for filter_name in filter_list:
        logger.info("筛选字段名: {}", filter_name)
        tab.wait.ele_displayed(
            f'xpath://div[contains(@class,"ant-select-selection-selected-value")'
            f' and text()="{filter_name}"]'
        )

        DropdownSelector(
            tab,
            iframe_tab,
            helper,
        ).filter_select_all_combinations(filter_name, filter_map)


def cycle_control_date(
    tab,
    iframe_tab,
    helper,
):
    filter_list = [
        "排产结束日期",
        "排产开始日期",
        "交付日期",
        "修改交付日期",
        "预计开始生产日期",
        "预计结束生产日期",
    ]
    for filter in filter_list:
        DateRangeSelector(tab, iframe_tab, helper=helper).search_by_date(
            filter, "2026/03/01~2026/05/25"
        )


# ════════════════════ 主函数 ════════════════════
def main():
    logger.info("🚀 启动浏览器...")
    co = ChromiumOptions(ini_path="./config/dp_configs.ini")
    browser = Chromium(addr_or_opts=co)
    tab = cast(ChromiumTab, browser.latest_tab)
    iframe_tab = tab.get_frame(IFRAME_SELECTOR, timeout=10)

    logger.info("🌐 导航至: {}", TARGET_URL)
    tab.get(TARGET_URL)
    logger.info("⏳ 请在浏览器中完成登录，并切换到包含虚拟表格的标签页...")
    input("   准备就绪后按 Enter 继续...")

    helper = VTableHelper(
        tab=tab,
        iframe_selector=IFRAME_SELECTOR,
        show_trail=True,
    )

    filter_map, filter_list = get_filterMap()
    all_filters = iframe_tab.eles('xpath:.//div[@class="ant-col-8"][1]').get.texts()
    filter_list = [item[0] for item in filter_list if item[2] not in [1, 5]]

    # 切换到指定Tab中含有虚拟表格的标签页
    logger.info("=" * 60)
    logger.info("🧪 测试 1: refresh() — 挂载 window._vtable")
    try:
        iframe_tab.ele("t:button@@text()=重置", timeout=3).click()
        iframe_tab.ele("t:div@@class=vtable-loading-bar").wait.displayed(
            timeout=3
        ).wait.hidden(3)
        ready = helper.refresh(
            table_selector=TABLE_SELECTOR,
        )
        if ready:
            logger.success("   ✅ refresh() 成功")
        else:
            logger.error("   ❌ refresh() 失败, 表格元素为空")
    except RuntimeError as e:
        logger.error("   ❌ refresh() 失败: {}", e)
        take_screenshot(tab, "refresh_failed")
        return

    vtable_headers = list(helper.get_column_headers().keys())[:-1]
    print(
        f"[bold yellow]筛选字段{len(all_filters)}个，比VTable多：{set(all_filters) - set(vtable_headers)}"
    )
    print(
        f"[bold yellow]VTable{len(vtable_headers)}个，比筛选字段多：{set(vtable_headers) - set(all_filters)}"
    )
    exit()
    # 循环控制下拉菜单
    cycle_control_dropdown(tab, iframe_tab, helper, filter_list, filter_map)

    # 循环控制日期
    # cycle_control_date(tab, iframe_tab, helper)

    logger.success("🎉 所有测试完成")
    iframe_tab.actions.show_trail(False)


def test():
    logger.info("🚀 启动浏览器...")
    co = ChromiumOptions(ini_path="./config/dp_configs.ini")
    browser = Chromium(addr_or_opts=co)
    tab = cast(ChromiumTab, browser.latest_tab)
    iframe_tab = tab.get_frame(IFRAME_SELECTOR, timeout=10)
    helper = VTableHelper(
        tab,
        iframe_selector=IFRAME_SELECTOR,
        show_trail=True,
    )

    logger.info("=" * 60)
    logger.info("🧪 测试 1: refresh() — 挂载 window._vtable")
    try:
        helper.refresh(
            table_selector=TABLE_SELECTOR,
        )
        logger.success("   ✅ refresh() 成功")
    except RuntimeError as e:
        logger.error("   ❌ refresh() 失败: {}", e)
        take_screenshot(tab, "refresh_failed")
        return
    filter_list = [
        "排产开始日期",
        "排产结束日期",
        "交付日期",
        "修改交付日期",
        "预计开始生产日期",
        "预计结束生产日期",
    ]
    for filter in filter_list:
        DateRangeSelector(tab, iframe_tab, helper=helper).search_by_date(
            filter, "2026/03/01~2026/05/25"
        )


if __name__ == "__main__":
    main()
    # print(get_filterMap())
    # test()
