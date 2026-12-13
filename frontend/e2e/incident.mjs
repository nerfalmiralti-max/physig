// Fresh contexts only. Never seed a preview cookie or use a local API in public checks.
import assert from "node:assert/strict";
import { chromium, devices } from "playwright";
import { readFile, writeFile, mkdir } from "node:fs/promises";
import { createHash } from "node:crypto";
import { resolve } from "node:path";

const production = "https://physig.vercel.app";
const preview = "https://physig-git-preview-pendulum-lab-nerfalmiralti-5552s-projects.vercel.app";
const local = "http://127.0.0.1:3000";
const api = "https://physiq-api-6eft.onrender.com";
const stage = "https://physiq-engine-stage.onrender.com";
const branch = "https://physig-git-codex-motion-workspace-nerfalmiralti-5552s-projects.vercel.app";
const mode = process.argv[2] || "public";
const staging = mode==="stage" || mode==="branch";
const browser = await chromium.launch({executablePath:process.env.PHYSIQ_TEST_BROWSER || undefined});
const folder = "test-results/incident";
await mkdir(folder,{recursive:true});
const rows=[];
const sample={id:"sample",path:"frontend/public/sample.webm",x:96,y:19,width:192,height:144};
async function inspect(site,mobile,clip,submit,slow=false) {
  const context=await browser.newContext({...mobile?devices["Pixel 5"]:{viewport:{width:1366,height:900}},acceptDownloads:true});
  const page=await context.newPage();
  const row={site,mobile,clip:clip.id,slow,errors:[],stage:"open"};
  rows.push(row);
  page.on("pageerror",e=>row.errors.push(e.name));
  page.on("console",m=>{if(m.type()==="error")row.errors.push(m.text().slice(0,100).replace(/https?:\S+/g,"[url]"));});
  page.on("requestfailed",r=>{if (r.url().startsWith(api)) row.errors.push(new URL(r.url()).pathname+" "+r.failure().errorText);});
  page.on("response",r=>{
    const url=new URL(r.url());
    if(r.status()>=400)row.errors.push(url.pathname+" HTTP "+r.status());
    if(url.pathname==="/health")row.health=[url.origin,r.status(),r.headers()["access-control-allow-origin"]];
  });
  try{
    assert.equal((await context.cookies()).length,0);
    if(staging){
      assert.equal(site,mode==="branch"?branch:preview);
      assert.equal(createHash("sha256").update(await readFile(resolve("..",clip.path))).digest("hex"),clip.sha256);
      row.testTarget=stage;
      // Snapshot the bytes at delivery. The inspector can evict a routed response before export.
      await page.addInitScript(()=>{
        const send=XMLHttpRequest.prototype.send;
        XMLHttpRequest.prototype.send=function(...args){
          this.addEventListener("load",()=>{
            if(this.status===200 && new URL(this.responseURL).pathname==="/analyze"){
              window.analysisResponse=this.responseType==="json"?this.response:JSON.parse(this.responseText);
            }
          },{once:true});
          return send.apply(this,args);
        };
      });
      // Only the older preview needs a destination override. The branch build uses its real config.
      if(mode==="stage")await page.route(api+"/**",route=>{
        const url=new URL(route.request().url());
        assert.ok(["/health","/analyze"].includes(url.pathname));
        return route.continue({url:stage+url.pathname+url.search});
      });
    }
    const response=await page.goto(site,{timeout:60_000});
    row.page=response.status();
    row.cache=response.headers()["x-vercel-cache"];
    row.destination=new URL(page.url()).origin;
    if(row.destination!==site||row.page!==200){row.stage="access";return;}
    if(await page.locator('a[href="/lab"]').count())await page.goto(site+"/lab");
    const picker=page.locator("input[type=file]");
    await picker.waitFor({state:"attached"});
    await page.waitForFunction(()=>document.readyState==="complete");
    if(slow){
      const session=await context.newCDPSession(page);
      await session.send("Network.enable");
      await session.send("Network.emulateNetworkConditions",{offline:false,latency:220,downloadThroughput:500000,uploadThroughput:65000});
    }
    row.stage="decode";
    assert.match(clip.path,/^frontend\/(public\/sample\.webm|test-results\/codecs\/[\w.-]+)$/);
    const source=resolve("..",clip.path);
    await picker.setInputFiles(source);
    await page.waitForFunction(()=>document.querySelector("video")?.readyState>=2 || document.querySelector('[role=alert]')?.textContent,null,{timeout:25000});
    const v=page.locator("video").first();
    if(await v.count())row.dimensions=await v.evaluate(el=>[el.videoWidth,el.videoHeight,el.duration]);
    const error=page.getByRole("alert").filter({hasText:/./}).first();
    if(await error.isVisible()){row.error=(await error.innerText()).slice(0,230);return;}
    assert.deepEqual(row.dimensions.slice(0,2),[clip.width,clip.height]);
    row.stage="pivot";
    const surface=page.getByTestId("pivot-surface");
    await surface.scrollIntoViewIfNeeded();
    const b=await surface.boundingBox();
    const position={x:b.width*(clip.x+.5)/clip.width,y:b.height*(clip.y+.5)/clip.height};
    if(mobile)await surface.tap({position});else await surface.click({position});
    const fields=["x","y"].map(axis=>page.getByLabel("Pivot "+axis+" (px)"));
    row.pivot=await Promise.all(fields.map(async f=>Number(await f.inputValue())));
    row.display=[b.width,b.height];
    assert.ok(Math.abs(row.pivot[0]-clip.x)<=Math.ceil(clip.width/b.width)&&Math.abs(row.pivot[1]-clip.y)<=Math.ceil(clip.height/b.height));
    const run=page.getByRole("button",{name:"Run analysis"});
    assert.ok(await run.isEnabled());
    if(!submit){row.stage="calibrated";return;}
    row.stage="upload";
    const start=Date.now();
    const [post]=await Promise.all([page.waitForResponse(r=>r.request().method()==="POST"&&new URL(r.url()).pathname==="/analyze",{timeout:245000}),mobile?run.tap():run.click()]);
    row.seconds=(Date.now()-start)/1000;
    row.api=new URL(post.url()).origin;
    row.status=post.status();
    row.origin=(await post.request().allHeaders()).origin;
    row.type=post.request().headers()["content-type"];
    row.allow=post.headers()["access-control-allow-origin"];
    if(staging)assert.equal(row.api,stage);
    else assert.equal(row.api,site===local?"http://127.0.0.1:8000":api);
    assert.equal(row.allow,site);
    if(row.status!==200){await error.waitFor();row.error=(await error.innerText()).slice(0,230);return;}
    row.stage="export";
    const button=page.getByRole("button",{name:"Export report"});
    await button.waitFor();
    const [download]=await Promise.all([page.waitForEvent("download"),button.click()]);
    const {report,trajectory}=JSON.parse(await readFile(await download.path(),"utf8"));
    if(staging){
      assert.equal(report.service_measurements.backend_revision,process.env.PHYSIQ_EXPECT_REVISION);
      assert.equal(report.input.search.mode,"hybrid-v1");
      const delivered=await page.evaluate(()=>window.analysisResponse);
      assert.ok(delivered,"Missing HTTPS response capture");
      assert.deepEqual({report,trajectory},delivered);
      row.exportMatchesResponse=true;
    }
    assert.equal(report.input.sha256,createHash("sha256").update(await readFile(source)).digest("hex"));
    assert.equal(report.input.method,"learned");
    assert.equal(trajectory.length,report.input.decoded_frame_count);
    assert.ok(report.input.pivot_px.every((p,i)=>Math.abs(p-row.pivot[i])<.001));
    row.frames=trajectory.length;
    row.decision=report.scientific_decision.model_status;
    row.metrics=report.service_measurements;
    row.runtime=report.runtime_s;
    row.timing=report.input.timing_source;
    row.observed=trajectory.filter(r=>r.theta_rad!=null).length;
    row.requestId=post.headers()["x-request-id"];
    row.rmse=report.evaluation.future_observed_rmse_rad;
    row.pairs=report.evaluation.future_observed_count;
    const slider=page.locator("#playhead");
    if(await slider.count()){await slider.press("End");assert.equal(Number(await slider.inputValue()),trajectory.length-1);row.cursor=true;}
    row.stage="downloaded";
  }catch(e){row.failure=e.message.split("\n")[0].slice(0,175);process.exitCode=1;}
  finally{console.log(JSON.stringify(row));await context.close();await writeFile(folder+"/"+mode+".json",JSON.stringify(rows,null,2)+"\n");}
}
try {
  if(mode==="public"){
    for(const mobile of [false,true])await inspect(preview,mobile,sample,false);
    await inspect(production,false,sample,true);
    await inspect(production,true,sample,true,true);
  }else{
    const fixtures=JSON.parse(await readFile("../artifacts/codec-probe/manifest.json","utf8"));
    const picks=process.argv.slice(3);
    assert.ok(["calibrate","hosted","local","preview","stage","branch"].includes(mode));
    if(["hosted","preview"].includes(mode)||staging)assert.ok(picks.length>0&&picks.length<=2);
    if(staging)assert.match(process.env.PHYSIQ_EXPECT_REVISION||"",/^[a-f0-9]{40}$/);
    const site=mode==="branch"?branch:mode==="hosted"?production:["preview","stage"].includes(mode)?preview:local;
    for(const clip of fixtures.filter(f=>!picks.length||picks.includes(f.id))){
      if(mode==="calibrate")await inspect(local,false,clip,false);
      await inspect(site,true,clip,mode!=="calibrate");
    }
    assert.ok(rows.length);
    if(staging){
      assert.equal(rows.length,picks.length);
      assert.ok(rows.every(r=>r.stage==="downloaded"&&r.cursor&&r.requestId));
    }
  }
}finally{await browser.close();}
