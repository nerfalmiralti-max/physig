import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdir, readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { after, before, test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright';

const baseURL = process.env.PHYSIQ_TEST_URL || 'http://127.0.0.1:3000';
const sample = fileURLToPath(new URL('../public/sample.webm', import.meta.url));
let browser;

before(async () => {
  browser = await chromium.launch({
    executablePath: process.env.PHYSIQ_TEST_BROWSER || undefined,
    headless: true,
  });
});

after(async () => { await browser?.close(); });

async function openWorkspace(t, viewport, setup) {
  const page = await browser.newPage({ viewport, acceptDownloads: true });
  if (setup) await setup(page);
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  t.after(async () => {
    await page.close();
    assert.deepEqual(errors, [], 'Uncaught browser errors');
  });
  const response = await page.goto(baseURL);
  assert.equal(response.status(), 200);
  return page;
}

async function fitsViewport(page) {
  const overflow = await page.evaluate(() =>
    document.documentElement.scrollWidth - document.documentElement.clientWidth);
  assert.ok(overflow <= 1, `Horizontal overflow of ${overflow}px`);
}

async function snapshot(page, name, fullPage = true) {
  const directory = process.env.PHYSIQ_TEST_SCREENSHOTS;
  if (!directory) return;
  await mkdir(directory, { recursive: true });
  if (fullPage) await page.evaluate(()=>scrollTo({top:0, behavior:'instant'}));
  await page.waitForTimeout(300);
  await page.screenshot({ path: join(directory, name + '.png'), fullPage });
}

test('phone viewport fits the upload and pivot workflow', async t => {
  const page = await openWorkspace(t, { width: 390, height: 844 });
  await page.getByRole('link',{name:'Launch laboratory'}).click();
  await page.waitForURL('**/lab');
  await snapshot(page, 'mobile-workspace');
  await page.locator('input[type=file]').setInputFiles({
    name: 'empty.webm', mimeType: 'video/webm', buffer: Buffer.alloc(0),
  });
  await page.getByRole('alert').filter({ hasText: /non-empty recording/ }).waitFor();
  await page.getByRole('button', { name: 'Load example' }).click();
  await page.waitForFunction(() => document.querySelector('video')?.videoWidth === 192);
  await page.getByLabel('Pivot x (px)').fill('192');
  await page.getByLabel('Pivot y (px)').fill('19');
  assert.equal(await page.getByRole('button', { name: 'Run analysis' }).isDisabled(), true);
  await page.getByLabel('Pivot x (px)').fill('96');
  assert.equal(await page.getByRole('button', { name: 'Run analysis' }).isDisabled(), false);
  await fitsViewport(page);
});

test('invalid replacement cannot submit the preceding recording and diagnostics exclude file names', async t=>{
  const page=await openWorkspace(t,{width:360,height:800});
  await page.getByRole('link',{name:'Launch laboratory'}).click();
  const file=page.locator('input[type=file]');
  const run=page.getByRole('button',{name:'Run analysis'});
  await file.setInputFiles(sample);
  await page.getByLabel('Pivot x (px)').fill('96');
  await page.getByLabel('Pivot y (px)').fill('19');
  assert.ok(await run.isEnabled());
  await file.setInputFiles({name:'private-name.mov',mimeType:'video/quicktime',buffer:Buffer.alloc(0)});
  await page.getByRole('alert').filter({hasText:/non-empty recording/}).waitFor();
  assert.ok(await run.isDisabled());
  await file.setInputFiles({name:'private-name.mov',mimeType:'video/quicktime',buffer:Buffer.from('broken')});
  await page.getByRole('alert').filter({hasText:/preview/}).waitFor();
  await page.getByRole('button',{name:'Copy diagnostics'}).click();
  assert.doesNotMatch(await page.getByRole('alert').filter({hasText:/preview/}).innerText(),/private-name/);
  assert.ok(await run.isDisabled());
  await file.setInputFiles(sample);
  await page.getByLabel('Pivot x (px)').fill('96');
  await page.getByLabel('Pivot y (px)').fill('19');
  assert.ok(await run.isEnabled());
});

test('uploaded video survives a connection failure and yields an exportable fitted simulation', { timeout: 180_000 }, async t => {
  const page = await openWorkspace(t, { width: 1280, height: 900 });
  const inaccessibleHeaders = [];
  page.on('console', message => {
    if (/unsafe header.*x-request-id/i.test(message.text())) inaccessibleHeaders.push(message.text());
  });
  await page.getByRole('link',{name:'Launch laboratory'}).click();
  await page.waitForURL('**/lab');
  const submit = page.getByRole('button', { name: 'Run analysis' });
  const surface = page.getByTestId('pivot-surface');
  assert.equal(await submit.isDisabled(), true);
  await page.locator('input[type=file]').setInputFiles(sample);
  await page.waitForFunction(() => document.querySelector('video')?.videoWidth === 192);
  assert.equal(await submit.isDisabled(), true);
  const rect = await surface.boundingBox();
  assert.ok(rect);
  await surface.click({ position: { x: rect.width * 96.5 / 192, y: rect.height * 19.5 / 144 } });
  assert.equal(await page.getByLabel('Pivot x (px)').inputValue(), '96');
  assert.equal(await page.getByLabel('Pivot y (px)').inputValue(), '19');
  await page.context().setOffline(true);
  await submit.click();
  await page.getByText(/could not reach the analysis service/i).waitFor();
  await page.context().setOffline(false);
  // Read the browser's decoded payload while its XHR still owns the response.
  await page.evaluate(() => {
    const send = XMLHttpRequest.prototype.send;
    XMLHttpRequest.prototype.send = function (...args) {
      this.addEventListener('load', () => { window.analysisResponse = this.response; });
      return send.apply(this, args);
    };
  });
  const [response] = await Promise.all([
    page.waitForResponse(r => r.request().method() === 'POST' && new URL(r.url()).pathname === '/analyze', { timeout: 120_000 }),
    submit.click(),
  ]);
  assert.equal(response.status(), 200);
  await page.waitForFunction(() => Boolean(window.analysisResponse));
  assert.deepEqual(inaccessibleHeaders, [], 'A server without exposed request IDs must still work without CORS errors');
  const { report, trajectory } = await page.evaluate(() => window.analysisResponse);
  const digest = createHash('sha256').update(await readFile(sample)).digest('hex');
  assert.equal(report.input.sha256, digest);
  assert.equal(report.input.method, 'learned');
  assert.deepEqual(report.input.pivot_px, [96, 19]);
  assert.equal(report.input.decoded_frame_count, trajectory.length);
  assert.ok(report.evaluation.future_observed_count > 0);
  assert.ok(report.evaluation.future_observed_rmse_rad < 0.08);
  assert.equal(report.scientific_decision.model_status, 'ambiguous_models');
  assert.equal(report.scientific_decision.model, null);
  assert.ok(trajectory.some(frame => frame.segment === 'future' && Number.isFinite(frame.simulation_rad)));
  await page.getByRole('heading', { name: 'ambiguous models' }).waitFor();
  await page.getByRole('heading', { name: 'Coefficient uncertainty' }).waitFor();
  await page.getByRole('button', { name: 'Play simulation' }).click();
  await page.waitForFunction(() => Number(document.querySelector('#playhead')?.value) > 0);
  await page.getByRole('button', { name: 'Pause simulation' }).click();
  await page.getByRole('slider', { name: 'Simulation time' }).focus();
  await page.keyboard.press('End');
  assert.equal(Number(await page.getByRole('slider', { name: 'Simulation time' }).inputValue()), trajectory.length - 1);
  const [download] = await Promise.all([
    page.waitForEvent('download'), page.getByRole('button', { name: 'Export report' }).click(),
  ]);
  const exported = JSON.parse(await readFile(await download.path(), 'utf8'));
  assert.deepEqual(exported.report, report);
  assert.deepEqual(exported.trajectory, trajectory);
  await page.getByRole('button', { name: 'Residual', exact: true }).click();
  const lens = page.getByRole('slider', {name: 'Inspect signed residuals'});
  await lens.focus();
  await page.keyboard.press('Home');
  await page.keyboard.press('ArrowRight');
  assert.equal(Number(await lens.getAttribute('aria-valuenow')), 1);
  assert.equal(await page.locator('.sci-readout dd').first().textContent(), trajectory[1].theta_rad.toFixed(4) + ' rad');
  await page.waitForFunction(t => Math.abs(document.querySelector('video').currentTime - t) < .002, trajectory[1].time_s);
  await page.getByLabel('Tracked bob').waitFor();
  await page.getByRole('button',{name:'Presentation mode'}).click();
  const presentation = page.getByRole('dialog',{name:'Presentation mode'});
  await presentation.getByRole('heading',{name:'ambiguous models'}).waitFor();
  await snapshot(page,'presentation',false);
  await presentation.getByRole('button',{name:'Close presentation'}).click();
  await page.getByRole('heading',{name:'Experimental report'}).scrollIntoViewIfNeeded();
  await fitsViewport(page);
  await snapshot(page, 'desktop-report');
  await page.setViewportSize({ width: 390, height: 844 });
  await fitsViewport(page);
  await snapshot(page, 'mobile-report');
  t.diagnostic(JSON.stringify({ frames:trajectory.length, model:report.scientific_decision.model_status, parameters:report.parameters,
    test:report.evaluation.future_observed_count, rmse:report.evaluation.future_observed_rmse_rad, resources:report.service_measurements }));
  await page.setViewportSize({width:1366,height:900});
  await page.getByRole('button',{name:'Save experiment',exact:true}).click();
  await page.getByRole('button',{name:'Saved locally'}).waitFor();
  await page.getByRole('link',{name:'Experiments',exact:true}).click();
  await page.getByRole('button',{name:'Rename'}).click();
  await page.getByLabel('Experiment name').fill('Swing A');
  await page.getByLabel('Experiment name').press('Enter');
  await page.getByRole('heading',{name:'Swing A',exact:true}).waitFor();
  await page.getByRole('button',{name:'Dismiss notice'}).click();
  await snapshot(page,'library-saved',false);
  await page.getByLabel('Search experiments').fill('no results here');
  await page.getByRole('button',{name:'Clear filters'}).click();
  await page.getByRole('button',{name:'Reopen report'}).click();
  await page.getByRole('heading',{name:'Experimental report'}).waitFor();
  await page.getByTestId('pivot-surface').waitFor();
  await page.getByRole('slider',{name:'Simulation time'}).press('End');
  await page.getByRole('link',{name:'Explore fitted model'}).click();
  await page.getByRole('heading',{name:'Counterfactual simulation'}).waitFor();
  await page.waitForURL('**/simulation');
  await page.goBack();
  await page.waitForURL('**/lab');
  await page.getByTestId('pivot-surface').waitFor();
  assert.equal(await page.getByLabel('Pivot y (px)').inputValue(),'19');
  assert.equal(Number(await page.getByRole('slider',{name:'Simulation time'}).inputValue()),trajectory.length-1);
  await page.reload();
  await page.getByText('Source video unavailable',{exact:true}).waitFor();
  await page.getByRole('heading',{name:'Experimental report'}).waitFor();
  const [redownload] = await Promise.all([
    page.waitForEvent('download'), page.getByRole('button', { name: 'Export report' }).click(),
  ]);
  assert.deepEqual(JSON.parse(await readFile(await redownload.path(),'utf8')),exported);
  await page.locator('input[type=file]').setInputFiles({name:'wrong.webm',mimeType:'video/webm',buffer:Buffer.from('different')});
  await page.getByText(/differs from the analyzed recording/).waitFor();
  await page.locator('input[type=file]').setInputFiles(sample);
  await page.getByTestId('pivot-surface').waitFor();
  await page.getByRole('link',{name:'Experiments',exact:true}).click();
  await page.getByRole('button',{name:'Delete',exact:true}).click();
  await page.getByRole('dialog').getByRole('button',{name:'Cancel'}).click();
  await page.getByRole('button',{name:'Delete',exact:true}).click();
  await page.getByRole('dialog').getByRole('button',{name:/Delete/}).click();
  await page.getByRole('heading',{name:'Swing A',exact:true}).waitFor({state:'detached'});
});

test('library compares two local analyses and flags repeated input', {timeout:90_000, skip:!baseURL.startsWith('http://127.0.0.1:')}, async t=>{
  const page=await openWorkspace(t,{width:1366,height:900});
  await page.getByRole('link',{name:'Launch laboratory'}).click();
  await page.getByRole('button',{name:'Load example'}).click();
  await page.getByLabel('Pivot x (px)').fill('96');
  await page.getByLabel('Pivot y (px)').fill('19');
  for (const y of [19,20]) {
    await page.getByLabel('Pivot y (px)').fill(String(y));
    await page.getByRole('button',{name:'Run analysis'}).click();
    await page.getByRole('button',{name:'Save experiment',exact:true}).click();
    await page.getByRole('button',{name:'Saved locally'}).waitFor();
  }
  await page.getByRole('link',{name:'Experiments',exact:true}).click();
  await page.getByLabel('Compare with').selectOption({index:1});
  await page.getByRole('table',{name:'Experiment comparison'}).waitFor();
  await page.getByText(/same video/).waitFor();
});

test('illustrative motion, keyboard commands, focus mode and mobile overview', async t => {
  const page = await openWorkspace(t, { width: 1440, height: 920 });
  await page.getByRole('button',{name:'Reset pendulum'}).click();
  const clock = page.getByRole('slider',{name:'Illustrative pendulum timeline'});
  assert.equal(await clock.getAttribute('aria-valuenow'),'0');
  await page.getByRole('button',{name:'Play pendulum'}).click();
  await page.waitForFunction(()=>Number(document.querySelector('.mp-chart').getAttribute('aria-valuenow'))>.1);
  await page.getByRole('button',{name:'Pause pendulum'}).click();
  await page.getByRole('button',{name:'Length sensitivity'}).click();
  assert.equal(await clock.getAttribute('aria-valuenow'),'5.6');
  await page.getByLabel('Initial angle').focus();
  await page.keyboard.press('ArrowRight');
  assert.equal(await clock.getAttribute('aria-valuenow'),'0');
  assert.equal(await page.getByLabel('Initial angle').inputValue(),'41');
  await page.getByRole('heading',{ level:1 }).click();
  await page.evaluate(()=>window.scrollTo(0,0));
  await snapshot(page,'overview-desktop',false);
  await page.keyboard.press('Control+k');
  const search=page.getByRole('searchbox',{name:'Search commands'});
  await search.fill('focus mode');
  await search.press('Enter');
  await page.getByRole('button',{name:'Exit focus'}).waitFor();
  assert.equal(await page.locator('#overview').isVisible(),false);
  await page.getByRole('button',{name:'Exit focus'}).click();
  await page.getByRole('link',{name:'PHYSIQ overview'}).click();
  await page.waitForURL(url=>url.pathname==='/');
  await page.setViewportSize({width:390,height:844});
  await page.evaluate(()=>window.scrollTo(0,0));
  await fitsViewport(page);
  await snapshot(page,'overview-mobile',false);
  await page.locator('#method').scrollIntoViewIfNeeded();
  await page.getByRole('button',{name:/Perception/}).click();
  await page.getByRole('heading',{name:'Learned bob detection'}).waitFor();
});

test('WebGL fallback and reduced motion keep the scientific controls usable', async t => {
  const page = await openWorkspace(t,{width:660,height:840},async p=>{
    await p.addInitScript(()=>{
      const original=HTMLCanvasElement.prototype.getContext;
      HTMLCanvasElement.prototype.getContext=function(type,...args){
        if(type==='webgl2') return null;
        return original.call(this,type,...args);
      };
    });
  });
  await page.locator('.dot-field__canvas').waitFor();
  const backdrop=page.locator('#overview > [aria-hidden=true]');
  assert.match(await backdrop.evaluate(el=>getComputedStyle(el).backgroundImage),/radial-gradient/);
  await page.emulateMedia({reducedMotion:'reduce'});
  await page.locator('.dot-field__canvas').waitFor({state:'detached'});
  await page.getByRole('button',{name:'Play pendulum'}).waitFor();
  await page.getByRole('link',{name:'Launch laboratory'}).click();
  await page.getByRole('button',{name:'Load example'}).click();
  await page.getByTestId('pivot-surface').waitFor();
  await fitsViewport(page);
});

test('visible WebGL field draws, respects its pixel budget and sleeps outside the viewport', async t => {
  const page=await openWorkspace(t,{width:1280,height:820},async p=>{
    await p.addInitScript(()=>{
      if(!window.WebGL2RenderingContext)return;
      const draw=WebGL2RenderingContext.prototype.drawArraysInstanced;
      window.fieldDraws=0;
      WebGL2RenderingContext.prototype.drawArraysInstanced=function(...args){
        if(this.canvas.classList.contains('dot-field__canvas'))window.fieldDraws++;
        return draw.apply(this,args);
      };
    });
  });
  const canvas=page.locator('.dot-field__canvas');
  await canvas.waitFor();
  if(!await canvas.evaluate(el=>!!el.getContext('webgl2'))) {
    t.skip('WebGL2 unavailable in this browser');return;
  }
  await page.waitForFunction(()=>window.fieldDraws>=3);
  const pixels=await canvas.evaluate(el=>el.width*el.height);
  assert.ok(pixels<=2003000);
  await page.setViewportSize({width:1280,height:315});
  await page.evaluate(()=>window.scrollTo(0,document.body.scrollHeight));
  await page.waitForFunction(()=>document.querySelector('.dot-field__canvas').getBoundingClientRect().bottom<0);
  const counts=await page.evaluate(async()=>{
    const frames=n=>new Promise(resolve=>{
      function frame(){if(--n===0)resolve();else requestAnimationFrame(frame);}
      requestAnimationFrame(frame);
    });
    await frames(4);
    const before=window.fieldDraws;
    await frames(8);
    return [before,window.fieldDraws];
  });
  assert.equal(counts[0],counts[1]);
  t.diagnostic(`WebGL buffer ${pixels} pixels; offscreen draw count ${counts[0]} → ${counts[1]}`);
});

test('branch navigation follows links, folds and keeps the active route on mobile', async t=>{
  const page=await openWorkspace(t,{width:1280,height:820});
  const nav=page.getByRole('navigation',{name:'Main navigation'});
  const current=nav.locator('a[aria-current=page]');
  assert.equal(await current.innerText(),'Overview');
  const resources=nav.getByRole('button',{name:'Resources'});
  await resources.click();
  assert.equal(await resources.getAttribute('aria-expanded'),'false');
  await nav.getByRole('link',{name:'Documentation'}).waitFor({state:'hidden'});
  await resources.press('Enter');
  await nav.getByRole('link',{name:'Research',exact:true}).click();
  await page.waitForURL('**/research');
  assert.equal(await current.innerText(),'Research');
  await page.setViewportSize({width:390,height:844});
  await page.getByRole('button',{name:'Open navigation'}).click();
  await snapshot(page,'branches-mobile',false);
  await page.getByRole('button',{name:'Close navigation'}).click();
  await nav.waitFor({state:'hidden'});
  await page.getByRole('button',{name:'Open navigation'}).press('Enter');
  assert.ok(await page.getByRole('button',{name:'Close navigation'}).evaluate(el=>el===document.activeElement));
  await nav.getByRole('link',{name:'Simulator',exact:true}).click();
  await page.waitForURL('**/simulation');
  await page.getByRole('button',{name:'Open navigation'}).click();
  assert.equal(await current.innerText(),'Simulator');
  await page.keyboard.press('Escape');
  await nav.waitFor({state:'hidden'});
  await fitsViewport(page);
});

test('seven direct routes, responsive navigation and offline assets', {timeout:120_000}, async t=>{
  const page=await openWorkspace(t,{width:1440,height:940});
  const origin=new URL(page.url()).origin;
  if(origin.startsWith('http://127.0.0.1')) {
    await page.route('**/*', route=>{
      const url=new URL(route.request().url());
      if(url.hostname==='127.0.0.1'||url.hostname==='localhost')return route.continue();
      return route.abort();
    });
  }
  const titles=new Set();
  for(const route of ['/', '/lab','/simulation','/experiments','/research','/hardware','/docs']) {
    const response=await page.goto(origin+route);
    assert.equal(response.status(),200);
    await page.locator('main h1').first().waitFor();
    await page.evaluate(()=>document.fonts.ready);
    const title=await page.title();
    assert.match(title,/PHYSIQ/);
    titles.add(title);
    for(const [device,width,height] of [['desktop',1440,940],['mobile',390,844]]) {
      await page.setViewportSize({width,height});
      await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));
      await fitsViewport(page);
      await snapshot(page,(route.slice(1)||'overview')+'-'+device,false);
    }
  }
  assert.equal(titles.size,7);
  await page.getByRole('button',{name:'Open navigation'}).click();
  await page.getByRole('link',{name:'Laboratory',exact:true}).click();
  await page.waitForURL('**/lab');
  await page.setViewportSize({width:1300,height:810});
  await page.getByRole('button',{name:'Collapse sidebar'}).click();
  await page.reload();
  await page.getByRole('button',{name:'Expand sidebar'}).click();
  await page.getByRole('link',{name:'Research',exact:true}).click();
  await page.getByRole('button',{name:'HAC',exact:true}).click();
  await page.getByRole('button',{name:'Next miss'}).click();
  await page.getByRole('link',{name:'Lab-01',exact:true}).click();
  await page.getByRole('button',{name:/M14 pendulum bob/i}).first().click();
  await page.getByRole('link',{name:'Documentation',exact:true}).click();
  await page.locator('main a[href$="#pivot"]').first().click();
  await page.waitForURL('**/docs#pivot');
});

test('phone shows the video before calibration and offers a guided example',async t=>{
  const page=await openWorkspace(t,{width:360,height:800});
  await page.getByRole('link',{name:'Launch laboratory'}).click();
  await page.getByRole('button',{name:'Load example'}).click();
  await page.waitForFunction(()=>document.querySelector('video')?.readyState>=2);
  const video=page.getByTestId('pivot-surface');
  const run=page.getByRole('button',{name:'Run analysis'});
  for(const width of [320,360,390,430]){
    await page.setViewportSize({width,height:844});
    await fitsViewport(page);
    const b=await video.boundingBox();
    assert.ok(b.y+b.height<=(await page.getByLabel('Pivot x (px)').boundingBox()).y);
    assert.ok((await run.boundingBox()).height>=44);
  }
  await page.getByRole('button',{name:'Use example pivot'}).click();
  assert.ok(await run.isEnabled());
  for(const [axis,value] of [['x','96'],['y','19']])assert.equal(await page.getByLabel('Pivot '+axis+' (px)').inputValue(),value);
  await page.getByRole('button',{name:'Open navigation'}).click();
  await page.getByRole('link',{name:'Simulator',exact:true}).click();
  await page.getByRole('link',{name:'Edit parameters'}).click();
  await page.waitForURL('**/simulation#parameters');
  await page.getByRole('link',{name:'Back to pendulum'}).click();
  await page.waitForURL('**/simulation#pendulum');
  await fitsViewport(page);
});

test('three-model simulator responds to inputs and persists across routes',async t=>{
  const page=await openWorkspace(t,{width:1200,height:880});
  await page.getByRole('link',{name:'Open simulator'}).click();
  await page.getByRole('heading',{name:'Theoretical simulation'}).waitFor();
  const angle=page.getByLabel('Initial angle value');
  await angle.fill('23');
  await angle.press('Tab');
  await page.getByLabel('Playback speed').selectOption('2');
  await page.getByRole('button',{name:'Velocity',exact:true}).click();
  await page.getByRole('button',{name:'Difference',exact:true}).click();
  await page.getByRole('button',{name:'Play simulation'}).click();
  await page.waitForFunction(()=>Number(document.querySelector('[aria-label="Simulation time"]').value)>0);
  await page.getByRole('button',{name:'Pause simulation'}).click();
  await page.getByRole('button',{name:'Reset simulation'}).click();
  await page.getByRole('slider',{name:'Simulation time'}).press('End');
  await page.getByRole('link',{name:'Laboratory',exact:true}).click();
  await page.waitForURL('**/lab');
  await page.goBack();
  await page.waitForURL('**/simulation');
  await page.waitForFunction(()=>document.querySelector('[aria-label="Initial angle value"]')?.value==='23');
  assert.equal(await page.getByLabel('Playback speed').inputValue(),'2');
});
