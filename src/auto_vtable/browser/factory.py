"""Chromium / Tab / iframe construction.
Thin factories around DrissionPage so the rest of the code never deals
with config-file paths or driver instantiation directly.
"""
from __future__ import annotations
import atexit
from typing import Dict
from DrissionPage import Chromium, ChromiumOptions
from DrissionPage.items import ChromiumFrame, ChromiumTab
from auto_vtable.config import AppSettings, settings
from auto_vtable.exceptions import BrowserError
from auto_vtable.logging import logger
# 浏览器实例缓存，按worker id存储，每个worker独占一个浏览器实例，session级复用
_browser_cache: Dict[str, Chromium] = {}
def get_browser_for_worker(worker_id: str, cfg: AppSettings | None = None) -> Chromium:
    """根据pytest-xdist worker id获取专属浏览器实例，session级复用，避免并行端口冲突
    Args:
        worker_id: pytest-xdist worker id，格式为'gw0'、'gw1'等，单进程时为'master'
        cfg: 配置实例，默认使用全局settings
    Returns:
        Chromium: 专属浏览器实例
    """
    cfg = cfg or settings
    if worker_id in _browser_cache:
        return _browser_cache[worker_id]
    
    # 解析worker编号，分配独立端口：基础端口9222 + worker编号*10，预留10个端口余量
    worker_num = int(worker_id.removeprefix("gw")) if worker_id != "master" else 0
    base_port = 9222 + worker_num * 10
    logger.info(f"初始化worker[{worker_id}]浏览器实例，端口={base_port}，headless={cfg.headless}")
    
    # 初始化浏览器配置
    co = ChromiumOptions(ini_path=str(cfg.chromium_ini))
    co.set_local_port(base_port)
    
    # 无头模式配置
    if cfg.headless:
        co.headless()
    
    # CI环境兼容配置
    co.set_argument("--no-sandbox")
    co.set_argument("--disable-gpu")
    co.set_argument("--disable-dev-shm-usage")
    # 禁用自动填充、密码保存，避免敏感信息泄露
    co.set_argument("--disable-autofill")
    co.set_argument("--disable-save-password-bubble")
    # 禁用不必要的功能，提升启动速度
    co.set_argument("--disable-extensions")
    co.set_argument("--disable-plugins")
    co.set_argument("--disable-notifications")
    
    # 创建浏览器实例
    browser = Chromium(addr_or_opts=co)
    _browser_cache[worker_id] = browser
    
    # 注册退出钩子，程序退出时自动关闭浏览器，避免残留进程
    def cleanup():
        if worker_id in _browser_cache:
            logger.info(f"关闭worker[{worker_id}]浏览器实例")
            _browser_cache[worker_id].quit()
            del _browser_cache[worker_id]
    
    atexit.register(cleanup)
    return browser
def get_isolated_tab(browser: Chromium) -> ChromiumTab:
    """从浏览器实例获取一个干净的独立Tab，自动清除缓存、cookie，保证测试隔离
    Args:
        browser: 浏览器实例
    Returns:
        ChromiumTab: 干净的独立Tab
    """
    tab = browser.new_tab()
    # 先跳转到空白页，避免之前的页面残留
    tab.get("about:blank")
    # 清除缓存和cookie，保证测试之间无状态污染，忽略清缓存的异常（浏览器刚启动时可能没有缓存）
    try:
        tab.clear_cache()
    except Exception as e:
        logger.debug(f"清除缓存失败（可忽略）: {str(e)}")
    try:
        tab.cookies.clear()
    except Exception as e:
        logger.debug(f"清除Cookie失败（可忽略）: {str(e)}")
    # 设置全局超时时间，忽略异常，使用默认值即可
    try:
        tab.set.timeout(settings.default_timeout)
    except Exception as e:
        logger.debug(f"设置超时时间失败（可忽略）: {str(e)}")
    
    logger.debug(f"创建独立Tab，id={tab.tab_id}")
    return tab
def new_browser_tab(cfg: AppSettings | None = None) -> ChromiumTab:
    """Start (or attach to) Chromium and return its latest tab.
    兼容原有逻辑，默认使用master worker的浏览器实例，并行测试请使用get_browser_for_worker+get_isolated_tab组合
    """
    cfg = cfg or settings
    browser = get_browser_for_worker("master", cfg)
    tab = browser.latest_tab
    # DrissionPage's stubs allow `latest_tab` to return a tab id (str) when
    # the tab handle is detached. Reject that path explicitly.
    if tab is None or isinstance(tab, str):
        raise BrowserError("Chromium started but no active ChromiumTab was returned")
    return tab
def get_active_iframe(tab: ChromiumTab, *, timeout: float | None = None) -> ChromiumFrame:
    """Return the iframe of the visible Ant Design tab panel.
    Raises:
        BrowserError: when no visible tab panel / iframe is loaded in time.
    """
    timeout = timeout or settings.default_timeout
    if not tab.wait.eles_loaded(
        "t:div@@role=tabpanel@@aria-hidden=false", timeout=timeout, raise_err=False
    ):
        raise BrowserError("No visible tab panel within timeout")
    panel = tab.ele("t:div@@role=tabpanel@@aria-hidden=false", timeout=3)
    iframe = panel.get_frame("t:iframe", timeout=3)
    if iframe is None:
        raise BrowserError("Active tab panel has no iframe")
    logger.debug("Active iframe acquired")
    return iframe
