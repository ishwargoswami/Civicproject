/**
 * Runs after `vite build`. Writes finished HTML for the home, join, terms
 * and privacy pages plus sitemap.xml. The empty page every other address starts from
 * moves to app.html, so a report never flashes the home page first. Then it tells
 * the service worker which files make up this version of the app.
 */
import { createHash } from 'node:crypto';
import { mkdir, readdir, readFile, writeFile } from 'node:fs/promises';
import { build } from 'vite';

const outDir = 'node_modules/.prerender';
await build({
  logLevel: 'error',
  publicDir: false,
  build: { ssr: 'src/seo/prerender.tsx', outDir, emptyOutDir: true },
  // Bundled whole, so it does not depend on how Node loads each package.
  ssr: { noExternal: true },
});
const { renderPages, renderSitemap } = await import(`../${outDir}/prerender.js`);

const shell = await readFile('dist/index.html', 'utf8');
await writeFile('dist/app.html', shell);
for (const { path, html } of renderPages(shell)) {
  const folder = path === '/' ? 'dist' : `dist${path}`;
  await mkdir(folder, { recursive: true });
  await writeFile(`${folder}/index.html`, html);
}
await writeFile('dist/sitemap.xml', renderSitemap());

const files = ['/manifest.json'];
for (const folder of ['assets', 'icons']) {
  for (const name of (await readdir(`dist/${folder}`)).sort()) files.push(`/${folder}/${name}`);
}
const hash = createHash('sha256').update(shell);
for (const file of files) hash.update(file).update(await readFile(`dist${file}`));
const worker = await readFile('dist/service-worker.js', 'utf8');
const filled = worker
  .replace("'__VERSION__'", JSON.stringify(hash.update(worker).digest('hex').slice(0, 12)))
  .replace("['__FILES__']", JSON.stringify(files));
if (filled.includes('__VERSION__') || filled.includes('__FILES__')) {
  throw new Error('The service worker was not filled in');
}
await writeFile('dist/service-worker.js', filled);
console.log('Wrote the public pages, app.html, sitemap.xml and the offline file list');
