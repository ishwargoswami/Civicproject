/**
 * Runs after `vite build`. Writes finished HTML for the home, terms and privacy
 * pages plus sitemap.xml. The empty page every other address starts from
 * moves to app.html, so a report never flashes the home page first.
 */
import { mkdir, readFile, writeFile } from 'node:fs/promises';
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
console.log('Wrote the public pages, app.html and sitemap.xml');
