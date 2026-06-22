"""
全自动探索：逐个点击操作按钮 + 从商品库选择
"""
import uuid, httpx, ddddocr, time, json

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
cookies = dict(resp.cookies)
print(f"登录: {resp.json()}")
client.close()

from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.connect_over_cdp("http://localhost:9229")
    page = browser.contexts[0].pages[0]
    page.context.clear_cookies()
    for name, value in cookies.items():
        page.context.add_cookies([{"name": name, "value": value, "domain": ".hoolinks.com", "path": "/"}])
    page.goto("https://demo19-scm.hoolinks.com/scm-static/scm-admin/scm-admin/#/")
    page.wait_for_load_state("networkidle")
    time.sleep(4)
    
    print(f"\n标题: {page.title()}")
    
    # 导航到物料申请单
    page.locator('.ant-menu-submenu-title:text("采购管理")').click()
    time.sleep(1)
    page.locator('.ant-menu-item:text("物料申请单")').click()
    time.sleep(3)
    
    f = page.frames[1]
    print(f"已进入物料申请单 iframe: {f.url[:80]}")
    
    # 切换内联模式+展开
    f.evaluate("""() => { const icon = document.querySelector('.anticon-bars'); if (icon) icon.closest('button')?.click(); }""")
    time.sleep(0.8)
    f.evaluate("""() => { document.querySelectorAll('.ant-dropdown-menu-item').forEach(item => { if (item.innerText.trim() === '内联模式') item.click(); }); }""")
    time.sleep(1.5)
    f.evaluate("""() => { document.querySelectorAll('button').forEach(b => { if (b.innerText.includes('展开')) b.click(); }); }""")
    time.sleep(1)
    print("✅ 内联模式+展开")
    
    # 点击搜索获取数据
    f.evaluate("""() => { const btns = document.querySelectorAll('button'); for (const b of btns) { if (b.querySelector('.anticon-search')) { b.click(); return; } } }""")
    time.sleep(3)
    
    # VTable 连接
    vtable_ok = f.evaluate("""
        () => {
            const el = document.querySelector('.vtable');
            if (!el || !el.parentElement) return false;
            const parent = el.parentElement;
            const fk = Object.keys(parent).find(k => k.startsWith('__reactFiber'));
            if (!fk) return false;
            try {
                let inst = parent[fk];
                while (inst) {
                    if (inst.stateNode && inst.stateNode.vtableInstance) {
                        window._vtable = inst.stateNode.vtableInstance;
                        return { rowCount: inst.rowCount, colCount: inst.colCount };
                    } 
                    inst = inst.return;
                }
            } catch(e) {}
            return false;
        }
    """)
    print(f"VTable: {json.dumps(vtable_ok, ensure_ascii=False) if vtable_ok else '❌'}")

    # 获取数据
    if vtable_ok:
        records = f.evaluate("""() => { try { return window._vtable.records || []; } catch(e) { return []; } }""")
        print(f"数据: {len(records)} 条")
        if records:
            statuses = {}
            for r in records[:5]:
                print(f"  {r.get('applicationSheetNo','')} | {r.get('goodsName','')} | {r.get('qty','')} | 采购方式={r.get('purchaseWayText','')}")
    
    # ==== 逐个探索按钮 ====
    def click_btn(text):
        f.evaluate(f"""() => {{ const btns = document.querySelectorAll('button'); for (const b of btns) {{ if (b.innerText.includes('{text}')) {{ b.click(); return; }} }} }}""")
        time.sleep(2)
    
    def get_modal():
        return f.evaluate("""
            () => {
                const m = document.querySelector('.ant-modal-content, .ant-modal-confirm');
                if (!m || m.offsetParent === null) return null;
                return {
                    title: m.querySelector('.ant-modal-title')?.innerText?.trim() || '',
                    body: m.innerText?.substring(0, 600)?.trim() || '',
                    buttons: [...m.querySelectorAll('button')].map(b => b.innerText.trim()).filter(Boolean)
                };
            }
        """)
    
    def close_modal():
        page.keyboard.press("Escape")
        time.sleep(1)
    
    # 1. 添加物料申请单
    print("\n" + "="*60)
    print("【1】添加物料申请单")
    print("="*60)
    click_btn("添加物料申请单")
    m = get_modal()
    print(f"弹窗: {json.dumps(m, ensure_ascii=False)[:600] if m else '无'}")
    
    # 从商品库选择
    click_btn("从商品库选择")
    time.sleep(3)
    m2 = get_modal()
    print(f"\n商品库弹窗: {json.dumps(m2, ensure_ascii=False)[:800] if m2 else '无'}")
    
    # 查看商品库的筛选字段
    goods_filters = f.evaluate("""
        () => {
            const modals = document.querySelectorAll('.ant-modal-content');
            for (const m of modals) {
                if (m.innerText.includes('商品库')) {
                    const selects = [...m.querySelectorAll('.ant-select-selection-selected-value')];
                    return selects.map(s => s.title || s.innerText).filter(Boolean);
                }
            }
            return [];
        }
    """)
    print(f"商品库筛选字段: {goods_filters}")
    
    close_modal()
    close_modal()  # 关两次
    close_modal()
    
    # 2. 批量编辑
    print("\n" + "="*60)
    print("【2】批量编辑")
    print("="*60)
    click_btn("批量编辑")
    m = get_modal()
    print(f"弹窗: {json.dumps(m, ensure_ascii=False)[:600] if m else '无弹窗（需先选中行）'}")
    close_modal()
    
    # 3. 流程设置
    print("\n" + "="*60)
    print("【3】流程设置")
    print("="*60)
    click_btn("流程设置")
    time.sleep(3)
    # 流程设置会导航到新页面，检查frames
    print(f"当前frames: {len(page.frames)}")
    for i, frame in enumerate(page.frames):
        print(f"  frame[{i}]: {frame.url[:100]}")
    # 返回
    if len(page.frames) > 1:
        page.frames[1].evaluate("""() => { const btns = document.querySelectorAll('button'); for (const b of btns) { if (b.innerText.includes('返 回')) { b.click(); return; } } }""")
        time.sleep(3)
        print("已返回物料申请单")
        f = page.frames[1]
    
    # 4. 审批（需要选中行）
    print("\n" + "="*60)
    print("【4】审批")
    print("="*60)
    # 先搜索
    f.evaluate("""() => { const btns = document.querySelectorAll('button'); for (const b of btns) { if (b.querySelector('.anticon-search')) { b.click(); return; } } }""")
    time.sleep(3)
    click_btn("审 批")
    m = get_modal()
    print(f"弹窗: {json.dumps(m, ensure_ascii=False)[:400] if m else '无弹窗（需先选中行）'}")
    close_modal()
    
    # 5. 退回
    print("\n" + "="*60)
    print("【5】退回")
    print("="*60)
    click_btn("退 回")
    m = get_modal()
    print(f"弹窗: {json.dumps(m, ensure_ascii=False)[:400] if m else '无弹窗'}")
    close_modal()
    
    # 6. 取消
    print("\n" + "="*60)
    print("【6】取消")
    print("="*60)
    click_btn("取 消")
    m = get_modal()
    print(f"弹窗: {json.dumps(m, ensure_ascii=False)[:400] if m else '无弹窗'}")
    close_modal()
    
    # 7. 生成采购订单
    print("\n" + "="*60)
    print("【7】生成采购订单")
    print("="*60)
    click_btn("生成采购订单")
    m = get_modal()
    print(f"弹窗: {json.dumps(m, ensure_ascii=False)[:400] if m else '无弹窗'}")
    close_modal()
    
    # 8. 生成托外订单
    print("\n" + "="*60)
    print("【8】生成托外订单")
    print("="*60)
    click_btn("生成托外订单")
    m = get_modal()
    print(f"弹窗: {json.dumps(m, ensure_ascii=False)[:400] if m else '无弹窗'}")
    close_modal()
    
    print(f"\n{'='*60}")
    print("探索完成！")
    print(f"{'='*60}")
