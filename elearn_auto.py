"""
衛生福利部數位學習平台 自動化腳本 v2.2
修正：no such element body（iframe context 問題）
"""

import time
import random
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager

# ========== 設定區 ==========
TARGET_URL = "https://mohw.elearn.hrd.gov.tw/learn/"
INTERACTION_INTERVAL = 2 * 60
POPUP_CHECK_INTERVAL = 5
KEEPALIVE_INTERVAL = 60
LOGIN_WAIT = 90
# ============================


def create_driver():
    options = Options()
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)
    options.add_argument("--start-maximized")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument(
        "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
    driver = webdriver.Chrome(
        service=Service(ChromeDriverManager().install()),
        options=options
    )
    driver.execute_script(
        "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
    )
    return driver


def switch_to_default(driver):
    """安全地切回主框架，避免在 iframe context 裡操作出錯"""
    try:
        driver.switch_to.default_content()
    except Exception:
        pass


def inject_all_hacks(driver):
    """注入防偵測腳本（含防重複注入保護）"""
    switch_to_default(driver)
    script = """
    if (!window._hackInjected) {
        window._hackInjected = true;

        try {
            Object.defineProperty(document, 'hidden', {
                get: function() { return false; }, configurable: true
            });
        } catch(e) {}

        try {
            Object.defineProperty(document, 'visibilityState', {
                get: function() { return 'visible'; }, configurable: true
            });
        } catch(e) {}

        document.addEventListener('visibilitychange',
            function(e) { e.stopImmediatePropagation(); }, true);
        window.addEventListener('blur',
            function(e) { e.stopImmediatePropagation(); }, true);
        window.addEventListener('focus',
            function(e) { e.stopImmediatePropagation(); }, true);

        document.hasFocus = function() { return true; };

        var _origSetInterval = window.setInterval;
        window.setInterval = function(fn, delay) {
            if (delay >= 1700000) {
                console.log('[AutoScript] 攔截長計時器：', delay, 'ms');
                delay = 99999999;
            }
            return _origSetInterval(fn, delay);
        };

        console.log('[AutoScript] Hack 注入完成');
    } else {
        console.log('[AutoScript] 已注入，略過');
    }
    """
    try:
        driver.execute_script(script)
        print("[✓] 防偵測腳本已注入")
    except Exception as e:
        print(f"[!] 注入失敗：{e}")


def send_keepalive(driver):
    """發送 keepalive 維持 Session"""
    switch_to_default(driver)
    script = """
    try {
        fetch(window.location.href, {
            method: 'GET',
            credentials: 'include',
            cache: 'no-cache',
            headers: { 'X-Requested-With': 'XMLHttpRequest' }
        });
        var xhr = new XMLHttpRequest();
        xhr.open('GET', window.location.href + '?_t=' + Date.now(), true);
        xhr.withCredentials = true;
        xhr.send();
        return 'keepalive sent';
    } catch(e) {
        return 'error: ' + e.message;
    }
    """
    try:
        result = driver.execute_script(script)
        print(f"[✓] Keepalive 已發送（{result}）")
    except Exception as e:
        print(f"[!] Keepalive 失敗：{e}")


def simulate_human_interaction(driver):
    """模擬互動，先切回主框架再操作"""
    switch_to_default(driver)
    try:
        # 用 JS 模擬事件，不依賴 find_element
        driver.execute_script("""
            // 滑鼠事件
            ['mousemove', 'mouseenter', 'mouseover'].forEach(function(type) {
                var e = new MouseEvent(type, {
                    bubbles: true, cancelable: true,
                    clientX: Math.floor(Math.random() * window.innerWidth),
                    clientY: Math.floor(Math.random() * window.innerHeight)
                });
                document.dispatchEvent(e);
            });

            // 鍵盤事件
            ['keydown', 'keyup'].forEach(function(type) {
                var e = new KeyboardEvent(type, { bubbles: true, key: 'Shift' });
                document.dispatchEvent(e);
            });
        """)

        # 隨機小幅滾動
        scroll = random.randint(-30, 30)
        driver.execute_script(f"window.scrollBy(0, {scroll});")

        print(f"[✓] 模擬互動完成")
    except Exception as e:
        print(f"[!] 模擬互動錯誤：{e}")


def keep_video_playing(driver):
    """確保影片持續播放（主頁面 + iframe 都處理）"""
    switch_to_default(driver)
    try:
        result = driver.execute_script("""
            var info = [];

            // 處理主頁面的 video
            document.querySelectorAll('video').forEach(function(v, i) {
                if (v.paused || v.ended) {
                    v.play();
                    info.push('▶ 重新播放主頁面 video[' + i + ']');
                } else {
                    info.push('✓ 主頁面 video[' + i + '] ' +
                        Math.floor(v.currentTime) + 's / ' +
                        Math.floor(v.duration) + 's');
                }
                v.dispatchEvent(new Event('timeupdate'));
            });

            return info;
        """)
        if result:
            for s in result:
                print(f"[影片] {s}")

        # 嘗試進入 iframe 處理影片
        iframes = driver.find_elements(By.TAG_NAME, "iframe")
        print(f"[影片] 偵測到 {len(iframes)} 個 iframe")

        for i, iframe in enumerate(iframes):
            try:
                driver.switch_to.frame(iframe)
                result2 = driver.execute_script("""
                    var info = [];
                    document.querySelectorAll('video').forEach(function(v, i) {
                        if (v.paused || v.ended) {
                            v.play();
                            info.push('▶ 重新播放 iframe video[' + i + ']');
                        } else {
                            info.push('✓ iframe video[' + i + '] ' +
                                Math.floor(v.currentTime) + 's / ' +
                                Math.floor(v.duration) + 's');
                        }
                        v.dispatchEvent(new Event('timeupdate'));
                    });
                    return info;
                """)
                if result2:
                    for s in result2:
                        print(f"[影片] {s}")
                switch_to_default(driver)
            except Exception:
                switch_to_default(driver)

    except Exception as e:
        print(f"[!] 影片控制錯誤：{e}")
        switch_to_default(driver)


def check_and_close_popups(driver):
    """偵測並關閉彈出視窗"""
    switch_to_default(driver)
    try:
        try:
            alert = driver.switch_to.alert
            alert_text = alert.text
            print(f"[!] 偵測到 Alert：{alert_text}")
            alert.accept()
            print("[✓] 已關閉 Alert")
            return True
        except Exception:
            pass

        popup_selectors = [
            "button.close", ".modal .btn-close", ".modal .close",
            "[data-dismiss='modal']", ".popup-close", ".dialog-close",
            ".swal2-confirm", ".swal2-close", ".layui-layer-close",
        ]
        for selector in popup_selectors:
            elements = driver.find_elements(By.CSS_SELECTOR, selector)
            for el in elements:
                if el.is_displayed():
                    el.click()
                    print(f"[✓] 已關閉彈出視窗（{selector}）")
                    return True
    except Exception as e:
        print(f"[!] 彈窗檢查錯誤：{e}")
    return False


def is_logged_out(driver):
    """偵測是否已被登出"""
    switch_to_default(driver)
    try:
        login_forms = driver.find_elements(By.CSS_SELECTOR, "input[type='password']")
        if login_forms:
            return True
        for kw in ["login", "signin", "logout"]:
            if kw in driver.current_url.lower():
                return True
    except Exception:
        pass
    return False


def main():
    print("=" * 50)
    print("  衛生福利部數位學習平台 自動化腳本 v2.2")
    print("=" * 50)
    print(f"互動間隔：每 {INTERACTION_INTERVAL // 60} 分鐘")
    print(f"Keepalive：每 {KEEPALIVE_INTERVAL} 秒")
    print()

    driver = create_driver()

    try:
        print(f"[→] 開啟網站...")
        driver.get(TARGET_URL)
        time.sleep(3)
        inject_all_hacks(driver)

        print()
        print(f"[*] 請在 {LOGIN_WAIT} 秒內完成登入並進入課程影片！")
        print("[*] 按 Ctrl+C 可停止腳本")
        print()

        for remaining in range(LOGIN_WAIT, 0, -10):
            print(f"[*] 還有 {remaining} 秒...")
            time.sleep(10)

        inject_all_hacks(driver)

        last_interaction = time.time()
        last_keepalive = time.time()
        last_popup_check = time.time()

        print("\n[✓] 開始自動維持模式！\n")

        while True:
            now = time.time()

            if is_logged_out(driver):
                print(f"\n[⚠️  {time.strftime('%H:%M:%S')}] 偵測到已登出！請重新登入...")
                time.sleep(5)

            if now - last_popup_check >= POPUP_CHECK_INTERVAL:
                check_and_close_popups(driver)
                last_popup_check = now

            if now - last_keepalive >= KEEPALIVE_INTERVAL:
                print(f"[{time.strftime('%H:%M:%S')}] 發送 Keepalive...")
                send_keepalive(driver)
                last_keepalive = now

            if now - last_interaction >= INTERACTION_INTERVAL:
                print(f"[{time.strftime('%H:%M:%S')}] 執行定時互動...")
                simulate_human_interaction(driver)
                keep_video_playing(driver)
                last_interaction = now

            time.sleep(1)

    except KeyboardInterrupt:
        print("\n[*] 使用者中止腳本")
    finally:
        driver.quit()
        print("[✓] 腳本結束")


if __name__ == "__main__":
    main()