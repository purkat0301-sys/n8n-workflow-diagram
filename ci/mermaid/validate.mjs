import { JSDOM } from 'jsdom';
const dom = new JSDOM('<!DOCTYPE html><body></body>');
globalThis.window = dom.window; globalThis.document = dom.window.document;
const { default: mermaid } = await import('mermaid');
import fs from 'fs';
let ok = true;
for (const f of process.argv.slice(2)) {
  try { await mermaid.parse(fs.readFileSync(f,'utf8')); console.log('valid', f); }
  catch (e) { ok = false; console.log('INVALID', f, String(e.message).slice(0,200)); }
}
process.exit(ok?0:1);
