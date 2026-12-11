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

async function openWorkspace(t, viewport) {
  const page = await browser.newPage({ viewport, acceptDownloads: true });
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

async function snapshot(page, name) {
  const directory = process.env.PHYSIQ_TEST_SCREENSHOTS;
  if (!directory) return;
  await mkdir(directory, { recursive: true });
  await page.screenshot({ path: join(directory, name + '.png'), fullPage: true });
}

test('phone viewport fits the upload and pivot workflow', async t => {
  const page = await openWorkspace(t, { width: 390, height: 844 });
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

test('uploaded video survives a connection failure and yields an exportable fitted simulation', { timeout: 180_000 }, async t => {
  const page = await openWorkspace(t, { width: 1280, height: 900 });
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
  await fitsViewport(page);
  await snapshot(page, 'desktop-report');
  await page.setViewportSize({ width: 390, height: 844 });
  await fitsViewport(page);
  await snapshot(page, 'mobile-report');
});
