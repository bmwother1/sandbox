#!/usr/bin/env node
/* Bundles the app into one self-contained HTML file (CSS and JS inlined).
   node fe-study/tools/build.js                 -> fe-study/dist/fe-lock-in.html
   node fe-study/tools/build.js --fragment out  -> body-only page for hosts that
                                                   supply their own <html>/<head> */
'use strict';
const fs = require('fs');
const path = require('path');

const root = path.join(__dirname, '..');
const html = fs.readFileSync(path.join(root, 'index.html'), 'utf8');
const css = fs.readFileSync(path.join(root, 'css/app.css'), 'utf8');

const block = html.match(/<!-- build:inline-start -->([\s\S]*?)<!-- build:inline-end -->/)[1];
const srcs = [...block.matchAll(/<script src="([^"]+)"/g)].map((m) => m[1]);
const external = srcs.filter((s) => /^https?:/.test(s));
const local = srcs.filter((s) => !/^https?:/.test(s));
const js = local.map((s) => '/* ' + s + ' */\n' + fs.readFileSync(path.join(root, s), 'utf8')).join('\n;\n').replace(/<\/script/gi, '<\\/script');

// External libraries load (blocking) before the inlined app code.
const scripts = external.map((s) => `<script src="${s}"></script>`).join('\n') + '\n<script>\n' + js + '\n</script>';
const fonts = html.match(/<link rel="stylesheet" href="https:\/\/fonts[^>]+>/)[0];
const title = html.match(/<title>[\s\S]*?<\/title>/)[0];

const args = process.argv.slice(2);
const fi = args.indexOf('--fragment');
if (fi >= 0) {
  const out = args[fi + 1];
  const page = [title, '<link rel="preconnect" href="https://fonts.googleapis.com">', '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>', fonts, '<style>\n' + css + '\n</style>', '<div id="app"></div>', scripts].join('\n');
  fs.writeFileSync(out, page);
  console.log('fragment ->', out, (page.length / 1024).toFixed(0) + ' KB');
} else {
  const full = html
    .replace(/<link rel="stylesheet" href="css\/app.css">/, () => '<style>\n' + css + '\n</style>')
    .replace(/<!-- build:inline-start -->[\s\S]*?<!-- build:inline-end -->/, () => scripts);
  const dir = path.join(root, 'dist');
  fs.mkdirSync(dir, { recursive: true });
  const out = path.join(dir, 'fe-lock-in.html');
  fs.writeFileSync(out, full);
  console.log('standalone ->', path.relative(process.cwd(), out), (full.length / 1024).toFixed(0) + ' KB');
}
