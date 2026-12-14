// Export local editable HTML sources. Requires the project's Playwright package.
import { chromium } from '../frontend/node_modules/playwright/index.mjs';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';
const browser=await chromium.launch({executablePath:process.env.PHYSIQ_TEST_BROWSER||undefined});
try{
  for(const name of ['manuscript/Research','requirements/Jury']){
    const page=await browser.newPage();
    const base=new URL(name+'.html',import.meta.url);
    await page.route(/^https?:/, r=>r.abort());
    await page.emulateMedia({media:'print'});
    await page.goto(base.href);
    await page.evaluate(()=>document.fonts.ready);
    const margins=await page.evaluate(()=>[...document.querySelectorAll('section')].map(s=>{
      const bottom=s.getBoundingClientRect().bottom;
      return Math.round(bottom-Math.max(...[...s.children].map(x=>x.getBoundingClientRect().bottom)));
    }));
    console.log(name,'px to page edge',margins);
    assert(await page.evaluate(()=>Array.from(document.images).every(el=>el.naturalWidth)));
    await page.pdf({path:fileURLToPath(new URL(name+'.pdf',import.meta.url)),preferCSSPageSize:true,printBackground:true,tagged:true});
    if(margins.some(v=>v<75)) process.exitCode=1;
    await page.close();
  }
}finally{await browser.close()}
