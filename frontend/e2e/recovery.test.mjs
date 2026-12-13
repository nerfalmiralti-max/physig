import assert from 'node:assert/strict';
import { test } from 'node:test';
import { chromium, devices } from 'playwright';
import { fileURLToPath } from 'node:url';

const sample=fileURLToPath(new URL('../public/sample.webm',import.meta.url));
const api='http://127.0.0.1:8000';
const site='http://127.0.0.1:3000';
const origin={Origin:site,'Content-Type':'video/webm'};
const request=api+'/analyze?pivot_x=0.5&pivot_y=0.2';

test('touch calibration, busy server, private diagnostics, cancel, retry and offline download', {timeout:90_000},async t=>{
  const browser=await chromium.launch({executablePath:process.env.PHYSIQ_TEST_BROWSER||undefined});
  t.after(()=>browser.close());
  const page=await browser.newPage({...devices['Pixel 5'],acceptDownloads:true});
  await page.context().grantPermissions(['clipboard-read','clipboard-write'],{origin:site});
  const remote=[];
  await page.route('**/*',route=>{
    const url=new URL(route.request().url());
    if([api,site].includes(url.origin))return route.continue();
    remote.push(url.origin);
    return route.abort();
  });
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.goto(site+'/lab');
  const picker=page.locator('input[type=file]');
  const run=page.getByRole('button',{name:'Run analysis'});
  await picker.evaluate(input=>{
    const transfer=new DataTransfer();
    transfer.items.add(new File([new Uint8Array(33554433)],"oversize.mp4",{type:"video/mp4"}));
    input.files=transfer.files;
    input.dispatchEvent(new Event("change",{bubbles:true}));
  });
  await page.getByRole('alert').filter({hasText:/32 MiB/}).waitFor();
  assert.ok(await run.isDisabled());
  await picker.setInputFiles(sample);
  const surface=page.getByTestId('pivot-surface');
  await page.waitForFunction(()=>document.querySelector('video')?.readyState>=2);
  const bounds=await surface.boundingBox();
  await surface.tap({position:{x:bounds.width*96.5/192,y:bounds.height*19.5/144}});
  const coords=()=>Promise.all(['x','y'].map(axis=>page.getByLabel('Pivot '+axis+' (px)').inputValue()));
  assert.deepEqual(await coords(),['96','19']);
  // Hold a genuine streaming request open. No server fixtures or simulated HTTP responses.
  const pending=new AbortController();
  const body=new ReadableStream({start(controller){controller.enqueue(new Uint8Array([1]));}});
  const hold=fetch(request,{method:'POST',headers:origin,body,duplex:'half',signal:pending.signal}).catch(()=>null);
  try{
    for(let i=0;i<15;i++){
      const test=await fetch(request,{method:'POST',headers:origin,body:''});
      if(test.status===429)break;
      assert.equal(test.status,422);
      await new Promise(r=>setTimeout(r,50));
    }
    const [busy]=await Promise.all([page.waitForResponse(r=>r.status()===429),run.tap()]);
    const id=busy.headers()['x-request-id'];
    assert.match(id,/^[a-f0-9]{32}$/);
    await page.getByRole('button',{name:'Copy diagnostics'}).tap();
    await page.getByText('Copied',{exact:false}).waitFor();
    const info=JSON.parse(await page.evaluate(()=>navigator.clipboard.readText()));
    assert.equal(info.requestId,id);
    assert.equal(info.status,429);
    assert.ok(!JSON.stringify(info).includes('sample.webm'));
  }finally{pending.abort();await hold;}
  assert.deepEqual(await coords(),['96','19']);
  await run.tap();
  await page.getByRole('button',{name:'Cancel',exact:true}).tap();
  await page.getByText(/Analysis cancelled/).waitFor();
  await page.getByRole('button',{name:'Dismiss notice'}).tap();
  assert.deepEqual(await coords(),['96','19']);
  for(let i=0;i<30;i++){
    const test=await fetch(request,{method:'POST',headers:origin,body:''});
    if(test.status===422)break;
    assert.equal(test.status,429);
    await new Promise(r=>setTimeout(r,100));
  }
  await run.tap();
  await page.getByRole('heading',{name:'ambiguous models'}).waitFor();
  await page.getByRole('link',{name:/View graph/}).tap();
  await page.waitForURL('**/lab#results');
  const report=page.getByRole('heading',{name:'Experimental report'});
  await report.waitFor();
  const box=await report.boundingBox();
  assert.ok(box.y>0&&box.y<page.viewportSize().height);
  const [file]=await Promise.all([page.waitForEvent('download'),page.getByRole('button',{name:'Export report'}).tap()]);
  assert.equal(await file.failure(),null);
  assert.deepEqual(errors,[]);
  assert.deepEqual(remote,[]);
});
