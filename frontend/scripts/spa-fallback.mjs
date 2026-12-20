// Copy dist/index.html into one folder per client-side route so that a page
// refresh on /imports, /reviews or /analyze is served index.html instead of a
// 404 by static hosting (Amplify) that has no SPA rewrite rule configured.
import { copyFileSync, mkdirSync } from 'node:fs';
import { join } from 'node:path';

const dist = new URL('../dist/', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1');
const routes = ['analyze', 'imports', 'reviews'];
for (const r of routes) {
  mkdirSync(join(dist, r), { recursive: true });
  copyFileSync(join(dist, 'index.html'), join(dist, r, 'index.html'));
}
console.log(`spa-fallback: copied index.html to ${routes.join(', ')}`);
