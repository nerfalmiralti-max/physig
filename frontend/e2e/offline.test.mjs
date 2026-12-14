import assert from "node:assert/strict";
import {test} from "node:test";
import {chromium} from "playwright";
import {readFile} from "node:fs/promises";

test("disconnected demonstration from local sample to saved simulation, slides and export", {timeout:150000}, async t=>{
  const browser=await chromium.launch({executablePath:process.env.PHYSIQ_TEST_BROWSER||undefined});
  t.after(()=>browser.close());
  const context=await browser.newContext({acceptDownloads:true,serviceWorkers:"block",viewport:{width:1366,height:830}});
  const outside=[], errors=[];
  const site="http://127.0.0.1:3000",api="http://127.0.0.1:8000";
  await context.route("**/*",route=>{
    const url=new URL(route.request().url());
    if (url.origin===site||url.origin===api) return route.continue();
    outside.push(url.origin);
    return route.abort();
  });
  const page=await context.newPage();
  page.on("pageerror",e=>errors.push(e.message));
  const click=name=>page.getByRole("button",{name,exact:true}).click();
  await page.goto(site+"/lab");
  await click("Load example");
  await click("Use example pivot");
  const [response]=await Promise.all([page.waitForResponse(r=>r.url().startsWith(api+"/analyze?")&&r.request().method()==="POST",{timeout:100000}),click("Run analysis")]);
  assert.equal(response.status(),200);
  assert.equal(response.request().headers()["x-physiq-calibration"],undefined);
  const data=await response.json();
  assert.equal(data.report.input.method,"learned");
  assert.equal(data.trajectory.length,201);
  assert.equal(data.report.evaluation.future_observed_count,41);
  await click("Presentation mode");
  await page.getByRole("dialog",{name:"Presentation mode"}).waitFor();
  await click("Close presentation");
  await click("Save experiment");
  await page.getByRole("button",{name:"Saved locally"}).waitFor();
  await page.getByRole("link",{name:"Explore fitted model"}).click();
  await page.getByRole("heading",{name:"Counterfactual simulation"}).waitFor();
  await page.goto(site+"/lab");
  await page.getByRole("button",{name:"Saved locally"}).waitFor();
  const [download]=await Promise.all([page.waitForEvent("download"),click("Export report")]);
  const saved=JSON.parse(await readFile(await download.path(),"utf8"));
  assert.deepEqual(saved.trajectory,data.trajectory);
  assert.deepEqual(saved.report,data.report);
  assert.deepEqual(outside,[]);
  assert.deepEqual(errors,[]);
  t.diagnostic(JSON.stringify({frames:data.trajectory.length,sha256:data.report.input.sha256,rmse:data.report.evaluation.future_observed_rmse_rad,
    externalRequests:outside.length,saveReload:true,exportMatches:true,presentation:true,fittedSimulation:true}));
});
