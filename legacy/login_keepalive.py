"""
保持浏览器登录状态 — 注入 Cookie 后持续监听
"""
import uuid, httpx, ddddocr, time

base_url = "https://demo19-scm.hoolinks.com"
username = "nb_jb"
password = "Ac123456"

ocr = ddddocr.DdddOcr(show_ad=False)
ocr.set_ranges("0123456789")

headers = {
    "Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Cache-Control": "no-cache", "Pragma": "no-cache",
    "Referer": f"{base_url}/meLogin.do?", "Origin": base_url,
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
}

client = httpx.Client(base_url=base_url)
sess_cookie = {"SESSION": str(uuid.uuid4())}

resp_img = client.get("/validateCode.json", headers=headers, cookies=sess_cookie, params={"key": "regValidateCode"})
vcode = ocr.classification(resp_img.read())
print(f"验证码: {vcode}")

headers["Accept"] = "*/*"
resp = client.post("/signin.html", headers=headers, cookies=sess_cookie,
    data={"username": username, "userpwd": password, "vcode": vcode})
print(f"登录结果: {resp.json()}")

cookies = dict(resp.cookies)
print(f"Cokies: {cookies}")
client.close()

from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.connect_over_cdp("http://localhost:9229")
    ctx = browser.contexts[0]
    page = ctx.pages[0]

    # 注入 cookie
    ctx.clear_cookies()
    for name, value in cookies.items():
        ctx.add_cookies([{
            "name": name, "value": value,
            "domain": ".hoolinks.com", "path": "/",
        }])

    # 导航
    page.goto("https://demo19-scm.hoolinks.com/scm-static/scm-admin/scm-admin/#/")
    page.wait_for_load_state("networkidle")
    time.sleep(4)

    title = page.title()
    el_count = page.evaluate("document.querySelectorAll('*').length")
    menu_count = page.evaluate("() => document.querySelectorAll('.ant-menu-item, .ant-menu-submenu-title').length")
    iframe_count = page.evaluate("() => document.querySelectorAll('iframe').length")
    print(f"标题: {title}, 元素: {el_count}, 菜单: {menu_count}, iframe: {iframe_count}")

    if menu_count > 0:
        # 找到采购管理菜单并点击展开
        print("\n=== 展开采购管理菜单 ===")
        menu_items = page.evaluate("""() => {
            return [...document.querySelectorAll('.ant-menu-submenu-title')].map(m => m.innerText.trim()).filter(Boolean);
        }""")
        print(f"一级菜单: {menu_items}")
        
        # 点击采购管理
        purchase_menu = page.locator('.ant-menu-submenu-title:text("采购管理")')
        if purchase_menu.count() > 0:
            purchase_menu.click()
            time.sleep(1)
            
            # 获取二级菜单
            sub_items = page.evaluate("""() => {
                return [...document.querySelectorAll('.ant-menu-item')].map(i => i.innerText.trim()).filter(Boolean);
            }""")
            print(f"二级菜单: {sub_items}")
            
            # 点击物料申请单
            material_app = page.locator('.ant-menu-item:text("物料申请单")')
            if material_app.count() > 0:
                material_app.click()
                time.sleep(3)
                
                # 检查iframe
                frame_count = page.evaluate("() => document.querySelectorAll('iframe').length")
                print(f"点击后 iframe 数量: {frame_count}")
                
                if frame_count > 0:
                    # 进入iframe
                    iframe = page.frames[1]
                    text = iframe.evaluate("() => document.body.innerText.substring(0, 500)")
                    print(f"iframe内容: {text}")
                    
                    buttons = iframe.evaluate("""() => {
                        return [...document.querySelectorAll('button')].map(b => b.innerText.trim()).filter(Boolean);
                    }""")
                    print(f"操作按钮: {buttons}")

    print("\n✅ 脚本保持运行中... 请在浏览器中查看页面")
    # 保持脚本运行，维持 CDP 连接
    input("按 Enter 退出（退出后浏览器页面仍然保留）")
