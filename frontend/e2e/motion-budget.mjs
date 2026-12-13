// Local production-build measurements. RGBA8 counts one color buffer only.
import assert from "node:assert/strict";
import { chromium } from "playwright";
import { mkdir, writeFile } from "node:fs/promises";

const variant = process.argv[2];
assert.ok(["before", "after"].includes(variant));
const out = "test-results/motion-" + variant;
await mkdir(out, { recursive:true });
const browser = await chromium.launch({ executablePath: process.env.PHYSIQ_TEST_BROWSER });
const results = [];
try {
  for (const [width,height,deviceScaleFactor] of [[1440,900,1],[390,844,3],[320,640,2]]) {
    const page = await browser.newPage({viewport:{width,height},deviceScaleFactor,hasTouch:width<500});
    await page.addInitScript(()=>{
      const proto=WebGL2RenderingContext.prototype;
      const draw=proto.drawArraysInstanced;
      window.draws=0;
      proto.drawArraysInstanced=function(...args){
        if(this.canvas.classList.contains("dot-field__canvas")) window.draws++;
        return draw.apply(this,args);
      };
    });
    await page.goto("http://127.0.0.1:3000/");
    await page.waitForFunction(()=>window.draws>2);
    await page.getByRole("button",{name:"Reset pendulum"}).click();
    await page.getByRole("button",{name:"Play pendulum"}).click();
    await page.waitForFunction(()=>Number(document.querySelector(".mp-chart").getAttribute("aria-valuenow"))>2.3);
    await page.getByRole("button",{name:"Pause pendulum"}).click();
    await page.mouse.move(0,0);
    // Let the pointer lens settle before measuring idle rendering.
    await page.evaluate(()=>new Promise(resolve=>setTimeout(resolve,2800)));
    await page.screenshot({path:out+"/"+width+".png",scale:"css"});
    const stats=await page.evaluate(async()=>{
      const canvas=document.querySelector(".dot-field__canvas");
      const draws=window.draws;
      const start=performance.now();
      await new Promise(resolve=>setTimeout(resolve,1100));
      return {pixels:canvas.width*canvas.height,rgbaBytes:canvas.width*canvas.height*4,
              svgNodes:document.querySelectorAll(".motion-plate svg *").length,
              idleDraws:window.draws-draws,intervalMs:Math.round(performance.now()-start),
              overflow:document.documentElement.scrollWidth-innerWidth};
    });
    results.push({width,height,deviceScaleFactor,...stats});
    console.log(results.at(-1));
    assert.ok(stats.overflow<=1);
    if(variant==="after"){
      assert.ok(stats.pixels <= (width<500?180000:520000));
      assert.equal(stats.idleDraws,0);
      assert.ok(stats.svgNodes < 105);
      if(width<500){
        const previous=await page.evaluate(()=>window.draws);
        // Tap the free margin of the title, away from enlarged button hit targets.
        await page.touchscreen.tap(width-20,150);
        await page.waitForFunction(n=>window.draws>n+3,previous,{timeout:3000});
        assert.equal(new URL(page.url()).pathname,'/');
        await page.screenshot({path:out+"/"+width+"-touch.png",scale:"css"});
        await page.evaluate(()=>new Promise(resolve=>setTimeout(resolve,2800)));
        results.at(-1).touchResponse=true;
      }
      const n=await page.evaluate(()=>window.draws);
      await page.mouse.move(width*.77,height*.54);
      await page.waitForFunction(count=>window.draws>count+3,n);
    }
    await page.close();
  }
  await writeFile(out+"/budget.json",JSON.stringify(results,null,2)+"\n");
} finally {await browser.close();}
