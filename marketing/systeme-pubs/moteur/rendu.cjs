// Rendu image par image de l'animation (pub.html d'un dossier de publicité), fond transparent.
//   node rendu.cjs dossier [images|apercu t1,t2,...]
const { chromium } = require('playwright'); const path = require('path'); const fs = require('fs');
const DIR = path.resolve(process.argv[2]); const mode = process.argv[3] || 'images';
(async () => {
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.goto('file://' + path.join(DIR, 'pub.html')); await p.waitForTimeout(800);
  if (mode === 'apercu') { for (const t of (process.argv[4] || '1.2,4,8.5,11.5,14.5,17.5,21.5').split(',').map(Number)) { await p.evaluate((t) => render(t), t); await p.waitForTimeout(60); await p.screenshot({ path: `${DIR}/k-${t}.png`, omitBackground: true }); } }
  else { fs.mkdirSync(DIR + '/frames', { recursive: true }); const n = Math.round(26.5 * 30);
    for (let i = 0; i < n; i++) { await p.evaluate((t) => render(t), i / 30); await p.screenshot({ path: `${DIR}/frames/f${String(i).padStart(4, '0')}.png`, omitBackground: true }); } console.log(n, 'images'); }
  await b.close();
  if (errs.length) { console.error('Erreurs de la page :', errs); process.exit(1); }
})();
