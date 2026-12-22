'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const { execFileSync } = require('node:child_process');

const root = path.resolve(__dirname, '..');
const sourceDir = process.env.CHROME_EXT_SOURCE || path.resolve(root, '../bili_filter');

test('Safari patch preserves the IndexedDB share path and rejects missing sharing', t => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'bili-share-'));
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  const patch = () => execFileSync('python3', [path.join(root, 'scripts/apply-safari-port-patches.py'), dir],
    { stdio: 'pipe' });
  for (const file of ['background.js', 'options.js']) {
    fs.copyFileSync(path.join(sourceDir, file), path.join(dir, file));
  }
  const options = path.join(dir, 'options.js');
  const source = fs.readFileSync(options, 'utf8');
  assert.match(source, /new File\(exported\.parts,/);
  patch();
  patch();
  assert.equal(fs.readFileSync(options, 'utf8'), source);
  fs.writeFileSync(options, source.replace('await navigator.share(', 'await missingShare('));
  assert.throws(patch, /exportHistoryData/);
});

test('Safari build and sync paths all include the database module', () => {
  for (const file of ['sync-from-chrome-and-push.sh', 'build-safari.sh', 'push-to-ipad.sh']) {
    assert.match(fs.readFileSync(path.join(root, 'scripts', file), 'utf8'), /\bsample-db\.js\b/);
  }
  const project = fs.readFileSync(path.join(root, 'safari-project/BiliFilter/BiliFilter.xcodeproj/project.xcproj'), 'utf8');
  assert.match(project, /Resources\/sample-db\.js.*BiliFilter Extension\/resources/);
});
