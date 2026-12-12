// Pemakaian: node render.mjs <props.json> <keluaran.mp4> [gaya]
// Mencetak baris JSON {"progress":0.42} ke stdout supaya worker bisa meneruskan ke web.
import {bundle} from '@remotion/bundler';
import {renderMedia, selectComposition} from '@remotion/renderer';
import fs from 'fs';
import path from 'path';
import {fileURLToPath} from 'url';

const here = path.dirname(fileURLToPath(import.meta.url));
const [propsPath, out, gaya = 'arsip-sinematik'] = process.argv.slice(2);
const inputProps = JSON.parse(fs.readFileSync(propsPath, 'utf8'));
const cache = path.join(here, '.bundle');
let serveUrl = cache;
const stamp = path.join(cache, '.stamp');
const srcTime = Math.max(...walk(path.join(here, 'src')).map((f) => fs.statSync(f).mtimeMs));
if (!fs.existsSync(stamp) || Number(fs.readFileSync(stamp, 'utf8')) < srcTime) {
  serveUrl = await bundle({entryPoint: path.join(here, 'src/index.ts'), outDir: cache, publicDir: path.join(here, 'public')});
  fs.writeFileSync(stamp, String(srcTime));
}
const opts = {
  ...(process.env.CHROME ? {browserExecutable: process.env.CHROME} : {}),
  chromiumOptions: {gl: process.env.GL || 'swangle'},
};
const composition = await selectComposition({serveUrl, id: gaya, inputProps, ...opts});
let last = -1;
// concurrency 1: lapisan 3D + 2 proses Chrome bisa membuat frame rusak (tile berulang).
await renderMedia({serveUrl, composition, inputProps, codec: 'h264', crf: 20, x264Preset: 'veryfast', concurrency: Number(process.env.CONC || 1),
  outputLocation: out, ...opts, timeoutInMilliseconds: 120000,
  onProgress: ({progress}) => { const p = Math.floor(progress * 100); if (p !== last) { last = p; console.log(JSON.stringify({progress: progress})); } }});
console.log(JSON.stringify({done: true}));

function walk(d) { return fs.readdirSync(d, {withFileTypes: true}).flatMap((e) => e.isDirectory() ? walk(path.join(d, e.name)) : [path.join(d, e.name)]); }
