# type: ignore
from datetime import datetime
from typing import cast

from DrissionPage import Chromium, ChromiumOptions
from DrissionPage.items import ChromiumElement, ChromiumFrame, ChromiumTab
from loguru import logger


def set_by_textbox(tab: ChromiumTab, attr: str, text: str):
    ele = tab.ele(f"@text():{attr}").east()
    ele.click().input(text, clear=True).wait(0.5, 1)
    return tab.tab.ele(f"@text():{attr}")


def set_by_select(tab: ChromiumTab, attr: str, text: str):
    ele = tab.ele(f"@text():{attr}").east()
    ele.click(timeout=5).input(text, clear=True).wait(0.5, 1)

    is_load = tab.wait.eles_loaded(f"t:li@text()={text}", timeout=3, raise_err=False)
    if not is_load:
        raise ValueError(f"未找到选项: {text}")
    tab(f"t:li@text()={text}").click(timeout=5, wait_stop=True)

    return tab.ele("xpath://div[@class='ant-select-selection-selected-value']").attr("title")


def set_by_date(tab: ChromiumTab, condition: str, date_str: str, element_type):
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

    DATE_LEFT_PART = "t:div@@class=ant-calendar-panel"
    YEAR_SELECT = "t:a@@class=ant-calendar-year-select"
    YEAR_CLICK = "t:a@@class=ant-calendar-year-panel-year@@text()={}"
    MONTH_SELECT = "t:a@@class=ant-calendar-month-select"
    MONTH_CLICK = "t:a@@class=ant-calendar-month-panel-month@@text()={}"
    DAY_CLICK = "t:td@@title={}"
    CONDITTION = "t:div@@class=ant-col-8 ant-form-item-label@@tx():{}"
    ac = tab.actions
    tab.set.show_trail()

    def switch_ym(panel, year, month):
        """辅助方法：在指定面板中切换到目标年月"""
        # 1. 点击年份按钮，进入年份面板
        ac.move_to(panel.ele(YEAR_SELECT), duration=0).click().wait(0.2)

        # 2. 选择具体年份
        ac.move_to(panel.ele(YEAR_CLICK.format(year)), duration=0).click().wait(0.2)

        # 3. 点击月份按钮, 直接在月份面板选择月份
        ac.move_to(panel.ele(MONTH_SELECT), duration=0).click()

        month_text = MONTH_ZH_MAP[int(month)]
        ac.move_to(panel.ele(MONTH_CLICK.format(month_text)), duration=0).click().wait(0.2)

    # 1. 解析日期
    left_year, left_month, _ = date_str.split("/")
    # 2. 点击条件展开日历
    if element_type == "1":
        date_button = cast(
            ChromiumElement,
            tab.ele(CONDITTION.format(condition), timeout=2).next(index=-1, timeout=2),
        )("t:span@@class=ant-calendar-picker", timeout=2)
        print(date_button)
    elif element_type == "2":
        date_button = tab.ele(f"t:th@|class=text-align-center@|text():{condition}").south()
    ac.move_to(date_button).click()

    # 3. 获取左侧面板
    left_part = tab.ele(DATE_LEFT_PART).wait.displayed(timeout=3)

    # 1. 切换左侧面板到目标年月
    switch_ym(left_part, left_year, left_month)
    # 【情况 A：同年同月】在同一个面板连续点击两次
    ac.move_to(left_part.ele(DAY_CLICK.format(date_str)), duration=0).click().wait(0.3)
    # 操作完成后关闭鼠标轨迹
    tab.set.show_trail(False)
    tab.wait(0.5, 1)


def set_sale_order(tab: ChromiumTab):
    set_by_textbox(tab, "销售单号", "SO20250606001")

    set_by_select(tab, "客户名称/编码", "(CUS20260226835397)诺贝科技（中山）有限公司")

    set_by_select(tab, "订单币别", "美元")
    set_by_select(tab, "销售类型", "普通销售")
    set_by_select(tab, "跟单员", "NB_Hoo")
    set_by_select(tab, "交付地点", "中山")
    set_by_select(tab, "业务员", "NBJB")
    set_by_select(tab, "托运责任", "我司送货")

    set_by_textbox(tab, "收货联系人", "张三")
    set_by_textbox(tab, "收货人电话", "15123412341")
    set_by_textbox(tab, "客户联系人", "李四")
    set_by_textbox(tab, "客户联系电话", "15112314411")
    set_by_textbox(tab, "物流方式", "陆运")
    set_by_select(tab, "运费付款方式", "到付")

    set_by_date(tab, "交付日期", "2026/03/13")


def test():
    logger.info("🚀 启动浏览器...")
    co = ChromiumOptions(ini_path="config/dp_configs.ini")
    browser = Chromium(addr_or_opts=co)
    tab: ChromiumTab = browser.latest_tab

    logger.info("=" * 60)
    # tab.actions.move_to(ele).click().type("100").key_down("tab")
    # ele.click().input("100", clear=True)
    set_by_date(tab, "报废时间", "2026/06/13", "1")


if __name__ == "__main__":
    test()
