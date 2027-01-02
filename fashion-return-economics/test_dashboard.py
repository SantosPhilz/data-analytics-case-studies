"""Optional browser test; requires Playwright and an installed Chromium browser."""
import csv
import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parent
DATA=json.loads((ROOT/"outputs/dashboard-data.json").read_text())
HTML=ROOT/"fashion-returns-dashboard.html"
tests=0
def check(ok, msg):
    global tests
    if not ok:
        raise AssertionError(msg)
    tests += 1
def total(rows,k): return sum(r[k] for r in rows)
def usd(n): return f"${n/100:,.0f}"

with sync_playwright() as p:
    launch_options={"headless":True}
    if os.getenv("CHROMIUM"):
        launch_options["executable_path"]=os.environ["CHROMIUM"]
    browser=p.chromium.launch(**launch_options)
    page=browser.new_page(viewport={"width":1440,"height":1110},accept_downloads=True)
    errors=[]
    page.on("pageerror",lambda e: errors.append(str(e)))
    page.goto(HTML.as_uri())
    mature=[r for r in DATA["cube"] if r["mature"]]
    check(page.locator("#net").inner_text()==usd(total(mature,"net")),"mature revenue")
    check(page.locator("#contribution").inner_text()==usd(total(mature,"contribution")),"mature contribution")
    check(page.locator("#rate").inner_text()==f'{total(mature,"returned")/total(mature,"units"):.1%}',"mature rate")
    check(page.locator("#channelTable tr").count()==3,"all channel rows")
    check(page.locator("svg[role=img]").count()==4,"four charts")
    check(page.locator("#trend circle").count()==18,"trend marks")
    page.screenshot(path=str(ROOT/"outputs/dashboard-desktop.png"),full_page=True)

    page.select_option("#category","Footwear")
    page.select_option("#channel","Web")
    frame=[r for r in mature if r["category"]=="Footwear" and r["channel"]=="Web"]
    check(page.locator("#net").inner_text()==usd(total(frame,"net")),"filter revenue")
    check(page.locator("#rate").inner_text()==f'{total(frame,"returned")/total(frame,"units"):.1%}',"weighted filtered rate")
    check(page.locator("#channelTable tr").count()==1,"channel filter")
    check("Footwear" in page.locator("#decision").inner_text(),"dynamic decision")
    with page.expect_download() as downloaded:
        page.locator("#download").click()
    path=Path(downloaded.value.path())
    with path.open(newline="") as f: exported=list(csv.DictReader(f))
    check(len(exported)==len(frame),"download rows")
    check(sum(int(r["net"]) for r in exported)==total(frame,"net"),"download reconciliation")
    check(all(r["category"]=="Footwear" and r["channel"]=="Web" for r in exported),"download scope")

    page.select_option("#month","2026-11")
    check(page.locator("#net").inner_text()=="–" and page.locator("#download").is_disabled(),"empty selection")
    page.check("#recent")
    recent=[r for r in DATA["cube"] if r["category"]=="Footwear" and r["channel"]=="Web" and r["month"]=="2026-11"]
    check(page.locator("#net").inner_text()==usd(total(recent,"net")),"immature data")
    check("immature" in page.locator("#maturity-note").inner_text(),"immaturity warning")
    check(page.locator("#open").inner_text()==f'{total(recent,"open_units"):,}',"open units")
    check(page.locator("#pending").inner_text()==usd(total(recent,"pending_refund")),"pending settlement")

    page.select_option("#month","");page.select_option("#category","");page.select_option("#channel","");page.uncheck("#recent")
    check(page.locator("#net").inner_text()==usd(total(mature,"net")),"reset")
    page.set_viewport_size({"width":390,"height":844})
    page.screenshot(path=str(ROOT/"outputs/dashboard-mobile.png"),full_page=True)
    check(page.evaluate("document.documentElement.scrollWidth <= window.innerWidth+1"),"mobile overflow")
    check(page.locator("#rate").is_visible(),"mobile KPI")
    check(page.locator("#download").is_enabled(),"mobile control")
    check(not errors,f"browser console errors: {errors}")
    browser.close()
print(f"{tests} browser checks passed")
