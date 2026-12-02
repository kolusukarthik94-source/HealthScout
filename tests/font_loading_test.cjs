const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const code = fs.readFileSync(path.join(__dirname, '../frontend/static/js/font-loading.js'), 'utf8');
async function run(mode) {
    const calls = [], root = {dataset: {}};
    const window = {};
    if (mode !== 'missing') window.FontFaceObserver = function (name, options) {
        this.load = (text, timeout) => {
            calls.push([name, options.weight, text, timeout]);
            return mode === 'timeout' ? Promise.reject(new Error('timeout')) : Promise.resolve();
        };
    };
    vm.runInNewContext(code, {window, document: {documentElement: root}, Promise});
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(root.dataset.fonts, {ready:'ready', timeout:'timeout', missing:'unavailable'}[mode]);
    if (mode !== 'missing') assert.deepEqual(calls, [['HS DM Sans',400,null,5000],['HS Manrope',800,null,5000]]);
}
(async () => {for (const mode of ['ready','timeout','missing']) await run(mode); console.log('Font loading: success, timeout and missing-library checks passed.');})().catch(e => {console.error(e); process.exitCode = 1;});
