#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Panel diagnostic: login to bot-hosting and dump dashboard / server status."""
import os, sys, time, re, json
from seleniumbase import SB
import app

BASE_URL = "https://bot-hosting.net"
EMAIL = os.environ.get("EMAIL", "")
PASSWORD = os.environ.get("PASSWORD", "")
IS_PROXY = os.environ.get("IS_PROXY", "false").lower() == "true"
PROXY_SERVER = os.environ.get("PROXY_SERVER", "").strip() or "http://127.0.0.1:1080"


def dump(sb, tag):
    print("=" * 20, tag, "=" * 20)
    print("URL:", sb.get_current_url())
    print("TITLE:", sb.get_title())
    try:
        sb.save_screenshot("%s.png" % tag)
    except Exception as e:
        print("screenshot fail:", e)
    try:
        txt = sb.get_text("body")
        print("--- TEXT ---")
        print(txt[:4000])
    except Exception as e:
        print("text fail:", e)
    try:
        links = sb.execute_script(
            "return Array.from(document.querySelectorAll('a')).map(a => (a.getAttribute('href')||'') + ' | ' + (a.innerText||'').trim().slice(0,60))"
        )
        print("--- LINKS ---")
        for l in links or []:
            print(l)
    except Exception as e:
        print("links fail:", e)
    try:
        btns = sb.execute_script(
            "return Array.from(document.querySelectorAll('button')).map(b => (b.innerText||'').trim().slice(0,60) + ' | ' + (b.getAttribute('onclick')||b.getAttribute('class')||'').slice(0,80))"
        )
        print("--- BUTTONS ---")
        for b in btns or []:
            print(b)
    except Exception as e:
        print("buttons fail:", e)
    try:
        html = sb.get_page_source()
        open("%s.html" % tag, "w", encoding="utf-8").write(html)
        print("html saved, len", len(html))
    except Exception as e:
        print("html fail:", e)


def main():
    kwargs = {"uc": True, "headless": False, "locale_code": "en-US"}
    if IS_PROXY:
        kwargs["proxy"] = PROXY_SERVER
    with SB(**kwargs) as sb:
        try:
            print("egress ip:", app.get_current_ip(PROXY_SERVER if IS_PROXY else ""))
        except Exception as e:
            print("ip fail:", e)

        sb.open(f"{BASE_URL}/login")
        sb.wait_for_ready_state_complete()
        sb.sleep(3)
        sb.click('button[type="submit"]')
        sb.sleep(12)
        sb.input('input[type="email"]', EMAIL)
        sb.sleep(1)
        sb.input('input[type="password"]', PASSWORD)
        sb.sleep(3)
        if app.wait_turnstile_present(sb):
            if not app.handle_turnstile(sb):
                print("turnstile failed, fallback click")
                try:
                    sb.cdp.click_captcha()
                    sb.sleep(4)
                except Exception as e:
                    print("fallback fail:", e)
        else:
            print("no turnstile detected")
        sb.sleep(1)
        sb.click('button[type="submit"]')
        print("submitted login")
        sb.sleep(6)
        sb.wait_for_ready_state_complete()
        sb.open(f"{BASE_URL}/dash/billings")
        sb.wait_for_ready_state_complete()
        sb.sleep(3)
        print("after login url:", sb.get_current_url(), "title:", sb.get_title())
        if "/dash/billings" not in sb.get_current_url():
            dump(sb, "login_fail")
            return

        sb.open(f"{BASE_URL}/dash")
        sb.wait_for_ready_state_complete()
        sb.sleep(5)
        dump(sb, "dash")

        # try to find server links
        links = sb.execute_script(
            "return Array.from(document.querySelectorAll('a')).map(a => a.getAttribute('href')||'').filter(h => h.includes('/dash') || h.includes('/server'))"
        ) or []
        srv = None
        for h in links:
            if re.search(r"/server|/instance|/panel|/manage|/console", h):
                srv = h
                break
        if not srv:
            for h in links:
                if h not in ("/dash", "/dash/billings", "/dash", "/logout", "/dash/settings"):
                    srv = h
                    break
        print("server link candidate:", srv)
        if srv:
            if srv.startswith("/"):
                srv = BASE_URL + srv
            sb.open(srv)
            sb.wait_for_ready_state_complete()
            sb.sleep(6)
            dump(sb, "server")
            # click console tab if exists
            try:
                tabs = sb.execute_script(
                    "return Array.from(document.querySelectorAll('a,button,[role=tab]')).map(e => (e.innerText||'').trim()).filter(t => /console|status|power|start|restart|stop|console|控制/i.test(t))"
                )
                print("console-ish tabs:", tabs)
            except Exception as e:
                print("tabs fail:", e)


if __name__ == "__main__":
    main()
