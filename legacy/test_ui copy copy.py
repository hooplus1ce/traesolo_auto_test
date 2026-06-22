# type: ignore
import json
import os
from datetime import datetime
from typing import cast

from DrissionPage import Chromium, ChromiumOptions
from DrissionPage.items import ChromiumElement, ChromiumFrame, ChromiumTab
from loguru import logger

# 引入您提供的 VTable 高级操作助手类
from vtable_helper_advance import VTableHelper

# ==================== 主表操作函数 ====================


def set_by_textbox(tab: ChromiumTab, attr: str, text: str):
    ele = tab.ele(f"@text():{attr}").east()
    ele.click().input(text, clear=True).wait(0.2, 0.5)
    return tab.ele(f"@text():{attr}")


def set_by_select(tab: ChromiumTab, attr: str, text: str):
    ele = tab.ele(f"@text():{attr}").east()
    ele.click(timeout=5).input(text, clear=True).wait(0.2, 0.5)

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
    tab.wait(0.2, 0.5)


# ==================== 重构后的明细表与附件操作函数 ====================


def switch_detail_tab(tab: ChromiumTab, tab_name: str):
    """切换明细表顶部的页签"""
    logger.info(f"切换从表页签至: {tab_name}")
    tab_button = tab.ele(f"xpath://div[contains(@class, 'ant-tabs-tab') and text()='{tab_name}']")
    if not tab_button:
        tab_button = tab.ele(f"text:{tab_name}")
    tab_button.click().wait(0.2)


def fill_vtable_row(tab: ChromiumTab, helper: VTableHelper, row_index: int, fields: dict):
    """
    智能填写明细行：支持文本输入和下拉选择
    fields 格式示例: {"设备编码": {"value": "SBBH001", "type": "select"}, "备注": "测试"}
    """
    try:
        headers = helper.get_column_headers()
    except Exception:
        helper.refresh()
        headers = helper.get_column_headers()

    for col_name, data in fields.items():
        # 处理数据格式归一化（兼容字符串和字典）
        if isinstance(data, dict):
            val = data.get("value")
            action_type = data.get("type", "input")
        else:
            val = data
            action_type = "input"

        if col_name not in headers:
            continue

        col_index = headers[col_name]
        logger.info(f"操作 VTable -> 列: {col_name} | 模式: {action_type} | 目标: {val}")

        # 1. 双击进入编辑模式
        helper.double_click_cell(col_index, row_index)

        if action_type == "select":
            # 执行下拉选择逻辑
            select_vtable_option(tab, val)
        else:
            # 执行普通输入逻辑
            active_input = tab.ele("css:input[style*='position: absolute']", timeout=1)
            if active_input:
                active_input.input(val, clear=True)
                tab.actions.key_down("enter").key_up("enter")


def select_vtable_option(tab: ChromiumTab, option_text: str):
    """
    处理 VTable 动态下拉框选择
    """
    # 1. 定位激活的搜索输入框（VTable 下拉通常自带搜索过滤输入框）
    active_input = tab.ele("css:input[style*='position: absolute']", timeout=1)

    if active_input:
        logger.debug(f"输入搜索词进行过滤: {option_text}")
        active_input.input(option_text, clear=True, by_js=True)
        tab.wait(0.5)  # 等待虚拟列表过滤渲染

    # 2. 定位下拉选项
    # 策略：寻找 class 包含 virtual-option 且文本包含目标值的元素
    # 注意：使用 @@text(): 进行模糊匹配，因为选项里可能有编码和名称组合，如 "(SBBH001)冲压设备名称1"
    option_loc = (
        f"xpath://div[contains(@class, 'virtual-option') and contains(text(), '{option_text}')]"
    )
    option_ele = tab.ele(option_loc, timeout=2)

    if option_ele:
        logger.info(f"匹配到选项，执行点击: {option_ele.text}")
        option_ele.click(by_js=True, timeout=3, wait_stop=True)
    else:
        # 兜底：如果过滤后只有一个选项，尝试点击第一个 virtual-option
        first_option = tab.ele("css:.virtual-option", timeout=1, raise_err=False)
        if first_option:
            logger.warning(f"未精准匹配到文本，点击第一个匹配项: {first_option.text}")
            first_option.click()
        else:
            logger.error(f"❌ 未找到包含文本 '{option_text}' 的下拉选项")
            # 尝试按回车确认（部分组件支持输入全称后回车选择）
            tab.actions.key_down("enter").key_up("enter")


def upload_modal_file(tab: ChromiumTab, helper: VTableHelper, row_index: int, file_path: str):
    """
    【重构后】利用 VTableHelper 定位“附件”列单元格，物理点击打开弹窗并完成物理上传
    """
    if not os.path.exists(file_path):
        logger.warning(f"⚠️ 本地未找到待上传的附件文件: {file_path}，跳过上传步骤")
        return

    # 1. 获取“附件”列索引
    headers = helper.get_column_headers()
    if "附件" not in headers:
        logger.error("❌ 未在 VTable 列头中找到 '附件' 列，无法进行附件上传")
        return

    attachment_col_idx = headers["附件"]
    logger.info(
        f"点击第 {row_index} 行的 [附件] 单元格 (列索引: {attachment_col_idx}) 打开管理弹窗..."
    )

    # 2. 点击附件单元格，唤起弹窗
    helper.click_cell(attachment_col_idx, row_index)
    tab.wait(1)

    # 3. 处理附件管理物理上传
    tab.ele("text:附件管理").wait.displayed(timeout=3)
    logger.info(f"检测到附件弹窗已渲染，开始物理上传文件: {file_path}")

    # 直接将本地路径写入隐藏的物理 input[type='file'] 元素
    file_input = tab.ele("css:input[type='file']")
    file_input.upload(file_path)

    tab.wait(2)  # 等待上传进度条结束
    logger.info("上传成功！正在关闭附件管理弹框...")

    # 关闭弹窗
    close_btn = tab.ele("css:.ant-modal-close")
    if close_btn:
        close_btn.click()
    else:
        tab.ele("xpath://button[@aria-label='Close']").click()
    tab.wait(0.5)


# ==================== 数据驱动核心调度引擎 ====================


def fill_form_by_data(tab: ChromiumTab, data_filepath: str = "form_data.json"):
    """
    主-从表一体化表单自动填写与上传控制中枢（支持虚拟滚动 VTable）
    """
    if a := tab.wait.ele_displayed("xpath://button[@class='ant-btn']/*[text()='新 增']", timeout=5):
        print(a)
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

        # 初始化并刷新 VTable 操作助手
        # 默认使用 "canvas" 作为选择器，它是 VTable 的底层渲染载体
        table_selector = data_config.get("table_selector", ".vtable")

        vtable_helper = VTableHelper(
            tab,
            iframe_selector='css:div[role="tabpanel"][aria-hidden="false"] iframe',
            show_trail=False,
        )
        vtable_helper.refresh(table_selector)

        for detail in detail_tables:
            tab_name = detail.get("tab_name")
            # 切换到对应的从表页签
            switch_detail_tab(tab, tab_name)

            for row_info in detail.get("rows", []):
                row_idx = row_info.get("row_index", 1)
                fields = row_info.get("fields", {})
                attachment = row_info.get("attachment_path", "")

                # 填充当前行的虚拟表格数据
                fill_vtable_row(tab, vtable_helper, row_idx, fields)

                # 上传行对应的附件
                if attachment:
                    upload_modal_file(tab, vtable_helper, row_idx, attachment)


def test():
    logger.info("启动浏览器...")
    co = ChromiumOptions(ini_path="config/dp_configs.ini")
    browser = Chromium(addr_or_opts=co)
    tab: ChromiumTab = browser.latest_tab

    logger.info("=" * 60)
    # 运行整合了高级 VTable 驱动的自动化脚本
    fill_form_by_data(tab, "form_data.json")


if __name__ == "__main__":
    test()
