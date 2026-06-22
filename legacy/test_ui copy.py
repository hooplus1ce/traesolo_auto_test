# type: ignore
import json
import os
from datetime import datetime
from typing import cast

from DrissionPage import Chromium, ChromiumOptions
from DrissionPage.items import ChromiumElement, ChromiumFrame, ChromiumTab
from loguru import logger

# ==================== 主表操作函数 ====================


def set_by_textbox(tab: ChromiumTab, attr: str, text: str):
    ele = tab.ele(f"@text():{attr}").east()
    ele.click().input(text, clear=True).wait(0.5, 1)
    return tab.ele(f"@text():{attr}")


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
        ac.move_to(panel.ele(YEAR_SELECT), duration=0).click().wait(0.2)
        ac.move_to(panel.ele(YEAR_CLICK.format(year)), duration=0).click().wait(0.2)
        ac.move_to(panel.ele(MONTH_SELECT), duration=0).click()
        month_text = MONTH_ZH_MAP[int(month)]
        ac.move_to(panel.ele(MONTH_CLICK.format(month_text)), duration=0).click().wait(0.2)

    left_year, left_month, _ = date_str.split("/")
    if element_type == "1":
        date_button = cast(
            ChromiumElement,
            tab.ele(CONDITTION.format(condition), timeout=2).next(index=-1, timeout=2),
        )("t:span@@class=ant-calendar-picker", timeout=2)
    elif element_type == "2":
        date_button = tab.ele(f"t:th@|class=text-align-center@|text():{condition}").south()
    ac.move_to(date_button).click()

    left_part = tab.ele(DATE_LEFT_PART).wait.displayed(timeout=3)
    switch_ym(left_part, left_year, left_month)
    ac.move_to(left_part.ele(DAY_CLICK.format(date_str)), duration=0).click().wait(0.3)
    tab.set.show_trail(False)
    tab.wait(0.5, 1)


# ==================== 明细表与附件操作函数 ====================


def switch_detail_tab(tab: ChromiumTab, tab_name: str):
    """切换明细表顶部的页签（如“标准参数”）"""
    logger.info(f"切换从表页签至: {tab_name}")
    tab_button = tab.ele(f"xpath://div[contains(@class, 'ant-tabs-tab') and text()='{tab_name}']")
    if not tab_button:
        tab_button = tab.ele(f"text:{tab_name}")
    tab_button.click().wait(0.5)


def fill_vtable_row(tab: ChromiumTab, row_index: int, fields: dict):
    """
    填写虚拟表格/明细表中的指定行数据
    """
    for col_name, val in fields.items():
        logger.info(f"填写明细表第 {row_index} 行 -> 列名: {col_name} | 值: {val}")
        # 定位列头以获取其大致横向位置，然后向下定位到对应的行单元格
        header = tab.ele(f"xpath://span[text()='{col_name}']|//th[contains(text(), '{col_name}')]")
        if header:
            # 找到列后，向下寻找对应行的输入框或激活单元格
            # 在标准的 ERP 虚拟表格中，通常需要先点击一下单元格使其变为激活输入状态
            cell = header.south(index=row_index)
            cell.click()
            # 尝试直接输入或寻找内部的 input 标签
            inner_input = cell.ele("tag:input", timeout=1, raise_err=False)
            if inner_input:
                inner_input.input(val, clear=True)
            else:
                tab.actions.type(val).key_down("enter")
            tab.wait(0.2)


def upload_modal_file(tab: ChromiumTab, file_path: str):
    """
    点击“添加”按钮打开附件管理弹窗，利用 DrissionPage 的原生接口完成隐藏 input 物理上传并关闭弹窗
    """
    if not os.path.exists(file_path):
        logger.warning(f"⚠️ 本地未找到待上传的附件文件: {file_path}，跳过上传步骤")
        return

    logger.info("点击 [添加] 按钮打开附件管理弹框...")
    # 定位明细表中的“添加”按钮
    add_btn = tab.ele("xpath://div[text()='添加']|//span[text()='添加']|//a[text()='添加']")
    add_btn.click().wait(1)

    # 等待附件管理弹窗显示
    tab.ele("text:附件管理").wait.displayed(timeout=3)
    logger.info(f"检测到弹窗已渲染，开始物理上传文件: {file_path}")

    # 寻找 Ant Design 框架默认在网页中渲染的隐藏物理上传文件输入框
    # DrissionPage 可以在不打开 Windows 文件选择框的前提下，直接将物理路径写入该隐藏元素完成上传
    file_input = tab.ele("css:input[type='file']")
    file_input.upload(file_path)

    # 稍微等待文件上传进度条完成或预览加载
    tab.wait(2)
    logger.info("上传成功！正在关闭附件管理弹框...")

    # 点击右上角 X 关闭弹窗
    close_btn = tab.ele("css:.ant-modal-close")
    if close_btn:
        close_btn.click()
    else:
        # 兜底通过绝对文本定位
        tab.ele("xpath://button[@aria-label='Close']").click()
    tab.wait(0.5)


# ==================== 数据驱动核心调度引擎 ====================


def fill_form_by_data(tab: ChromiumTab, data_filepath: str = "form_data.json"):
    """
    主-从表一体化表单自动填写与上传控制中枢
    """
    if a := tab.wait.ele_displayed("t:button@@text()=新 增", timeout=5):
        tab.actions.click(a, times=2)
    logger.info(f"加载主-从表配置文件: {data_filepath}")

    with open(data_filepath, "r", encoding="utf-8") as f:
        data_config = json.load(f)

    # 1. 自动填写主表单数据
    master_data = data_config.get("master_data", [])
    logger.info("=== 开始录入主表基本信息 ===")
    for item in master_data:
        label = item.get("label")
        field_type = item.get("type")
        value = item.get("value")

        if value is None or str(value).strip() == "":
            continue

        try:
            if field_type == "textbox":
                set_by_textbox(tab, label, str(value))
            elif field_type == "select":
                set_by_select(tab, label, str(value))
            elif field_type == "date":
                element_type = item.get("element_type", "1")
                set_by_date(tab, label, str(value), element_type)
        except Exception as e:
            logger.error(f"主表字段 [{label}] 写入失败: {e}")
            raise e

    # 2. 自动填写明细表及上传附件
    detail_tables = data_config.get("detail_tables", [])
    if detail_tables:
        logger.info("=== 开始录入明细表参数与附件 ===")
        for detail in detail_tables:
            tab_name = detail.get("tab_name")
            # 切换到对应的从表标签页
            switch_detail_tab(tab, tab_name)

            for row_info in detail.get("rows", []):
                row_idx = row_info.get("row_index", 1)
                fields = row_info.get("fields", {})
                attachment = row_info.get("attachment_path", "")

                # 填充当前行的单元格
                fill_vtable_row(tab, row_idx, fields)

                # 上传行对应的附件
                if attachment:
                    upload_modal_file(tab, attachment)


def test():
    logger.info("🚀 启动浏览器...")
    co = ChromiumOptions(ini_path="config/dp_configs.ini")
    browser = Chromium(addr_or_opts=co)
    tab: ChromiumTab = browser.latest_tab

    logger.info("=" * 60)
    # 直接调用解耦后的填写引擎
    fill_form_by_data(tab, "form_data.json")


if __name__ == "__main__":
    test()
