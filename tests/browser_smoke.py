from pathlib import Path
import os
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]
def main():
 artifacts=ROOT/'artifacts';artifacts.mkdir(exist_ok=True)
 with sync_playwright() as p:
  options={}
  if os.environ.get('CHROMIUM_PATH'):options['executable_path']=os.environ['CHROMIUM_PATH']
  browser=p.chromium.launch(**options)
  for w,h,name in [(1440,1000,'desktop'),(390,844,'mobile')]:
   page=browser.new_page(viewport={'width':w,'height':h},color_scheme='light',accept_downloads=True);errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.route('https://fonts.googleapis.com/**',lambda r:r.abort())
   page.set_content((ROOT/'docs/index.html').read_text(encoding='utf-8'),wait_until='domcontentloaded');expect(page.locator('#quality')).to_have_text('✓ Verified snapshot');expect(page.locator('#kpis .card')).to_have_count(4);expect(page.locator('#kpis .card').first).to_contain_text('1,800')
   for theme in ['light','dark']:
    if theme=='dark':page.locator('#theme').click()
    expect(page.locator('html')).to_have_attribute('data-theme',theme);assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1');page.screenshot(path=str(artifacts/f'{name}-{theme}.png'),full_page=True)
   page.locator('#month').select_option('2026-01');expect(page.locator('#kpis .card').first).to_contain_text('620');page.locator('#merchant').select_option('Atlas Market');assert '620' not in page.locator('#kpis .card').first.inner_text();page.locator('#reset').click()
   page.locator('nav a[href="#transactions"]').click();page.locator('#search').fill('PAY-00001');expect(page.locator('#results tbody tr')).to_have_count(1);expect(page.locator('#results tbody')).to_contain_text('PAY-00001')
   with page.expect_download() as download:page.locator('#export').click()
   content=Path(download.value.path()).read_text();assert 'PAY-00001' in content and 'PAY-00002' not in content
   page.locator('#search').fill('');page.locator('#state').select_option('DECLINED');expect(page.locator('#results tbody tr').first).to_contain_text('DECLINED');page.locator('#next').click();expect(page.locator('.pager')).to_contain_text('Page 2')
   page.locator('nav a[href="#merchants"]').click();expect(page.locator('#title')).to_have_text('Merchant intelligence')
   page.locator('nav a[href="#reconciliation"]').click();expect(page.locator('#content tbody tr')).to_have_count(35);page.locator('#control').select_option('ORPHAN');expect(page.locator('#content tbody tr')).to_have_count(1)
   with page.expect_download() as download:page.locator('#export-recon').click()
   assert 'PAY-UNKNOWN' in Path(download.value.path()).read_text();page.locator('#control').select_option('exceptions');page.screenshot(path=str(artifacts/f'{name}-reconciliation.png'),full_page=True)
   page.locator('nav a[href="#ledger"]').click();expect(page.locator('#merchant')).to_be_disabled();page.locator('nav a[href="#quality"]').click();expect(page.locator('.check-row .ok')).to_have_count(8);page.locator('nav a[href="#guide"]').click();expect(page.locator('#title')).to_have_text('Metric guide');assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1');assert not errors,errors;page.close()
  browser.close()
 print('Chromium desktop/mobile acceptance passed')
if __name__=='__main__':main()
