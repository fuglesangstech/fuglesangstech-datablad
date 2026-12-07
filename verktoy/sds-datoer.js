/*
  Lager sds-datoer.json: revisjonsdatoen som står i hvert sikkerhetsdatablad (SDS) i datablad-oversikt.json.
  Stoffkartoteket på /datablad (nett/stoffkartotek.js) fyller kolonnen «SDS-dato» i Excel-oversikten med denne.

  Datoen leses fra teksten på side 1–2 i PDF-en med pdftotext (Poppler). Merkelapper i prioritert rekkefølge:
    1. revisjonsdato / revision date / revidert / redigert / «Endret:» / «Revision:» (også dansk)
    2. utgivelsesdato / date of issue / utarbeidet
    3. «Dato:» først på en linje
  Utskriftsdato («Print date», «Trykkdato») brukes ikke – den sier ikke når innholdet sist ble endret.
  Finner vi ingen dato (skannede PDF-er, eller fonter der sifrene ikke kan leses ut), står feltet tomt,
  og kunden fyller det inn selv.

  Filer som ikke har endret seg siden forrige kjøring (samme sha256), leses ikke på nytt.
  Kjøres av synk-datablad.js etter at datablad-oversikt.json er bygd. Kan også kjøres alene:
    node verktoy/sds-datoer.js
  Format: { oppdatert, filer: { "<sti>": { dato: "ÅÅÅÅ-MM-DD" | null, sha256 } } }
*/
'use strict';
const fs = require('fs'), path = require('path'), crypto = require('crypto');
const { execFileSync } = require('child_process');

const MND = { jan: 1, feb: 2, mar: 3, apr: 4, mai: 5, may: 5, jun: 6, jul: 7, aug: 8, sep: 9, okt: 10, oct: 10, nov: 11, des: 12, dec: 12 };
const D = '(\\d{1,2}-[a-z]{3}-\\d{4}|\\d{4}-\\d{2}-\\d{2}|\\d{1,2}[./-]\\d{1,2}[./-]\\d{2,4}|\\d{1,2}\\.?\\s+[a-zæøå]{3,9}\\.?\\s+\\d{4}|[a-z]{3,9}\\.?\\s+\\d{1,2},?\\s+\\d{4})';
const LBL = [
  '(?:revisjonsdato|revideringsdato|dato for revisjon|revidert|redigert|endret\\s*:|revisionsdato|bearbejdningsdato|revision date|date of revision|revised|revision)',
  '(?:utgivelsesdato|utstedelsesdato|udgivelsesdato|utarbeidet|date of issue|issue date)',
  '(?:^|\\n)\\s*dato\\s*:'   // «Dato: 3. januar 2024» nederst på Chesterton-bladene – aldri «Trykt dato» o.l.
];
const pad = n => String(n).padStart(2, '0');

function norm(s) {
  s = s.trim();
  let m;
  const ok = (y, mo, d) => y >= 1990 && y <= new Date().getFullYear() + 1 && mo >= 1 && mo <= 12 && d >= 1 && d <= 31 ? y + '-' + pad(mo) + '-' + pad(d) : null;
  if ((m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(s))) return ok(+m[1], +m[2], +m[3]);
  if ((m = /^(\d{1,2})-([a-z]{3})-(\d{4})$/.exec(s)) && MND[m[2]]) return ok(+m[3], MND[m[2]], +m[1]);
  if ((m = /^(\d{1,2})[./-](\d{1,2})[./-](\d{2,4})$/.exec(s))) {
    let d = +m[1], mo = +m[2], y = +m[3]; if (y < 100) y += 2000;
    if (mo > 12 && d <= 12) [d, mo] = [mo, d];   // amerikansk måned/dag
    return ok(y, mo, d);
  }
  if ((m = /^(\d{1,2})\.?\s+([a-zæøå]{3,9})\.?\s+(\d{4})$/.exec(s)) && MND[m[2].slice(0, 3)]) return ok(+m[3], MND[m[2].slice(0, 3)], +m[1]);
  if ((m = /^([a-z]{3,9})\.?\s+(\d{1,2}),?\s+(\d{4})$/.exec(s)) && MND[m[1].slice(0, 3)]) return ok(+m[3], MND[m[1].slice(0, 3)], +m[2]);
  return null;
}

function datoFraTekst(t) {
  t = t.toLowerCase();
  for (const l of LBL) {
    for (const re of [new RegExp(l + '\\s*[:.]?\\s*' + D, 'g'), new RegExp(l + '[^\\n\\d]{0,40}' + D, 'g')]) {
      let m; while ((m = re.exec(t))) { const v = norm(m[1]); if (v) return v; }
    }
  }
  return null;
}

function lesDato(fil) {
  try { return datoFraTekst(execFileSync('pdftotext', ['-l', '2', '-layout', fil, '-'], { encoding: 'utf8', timeout: 30000, stdio: ['ignore', 'pipe', 'ignore'] })); }
  catch (e) { return null; }
}

function build(root) {
  try { execFileSync('pdftotext', ['-v'], { stdio: 'ignore' }); }
  catch (e) { throw new Error('pdftotext (Poppler) mangler – sds-datoer.json er ikke oppdatert'); }
  const ov = JSON.parse(fs.readFileSync(path.join(root, 'datablad-oversikt.json'), 'utf8'));
  const utP = path.join(root, 'sds-datoer.json');
  const gml = fs.existsSync(utP) ? JSON.parse(fs.readFileSync(utP, 'utf8')).filer || {} : {};
  const filer = {}; let lest = 0, funnet = 0, mangler = [];
  const stier = new Set(); (ov.rader || []).forEach(r => (r.sds || []).forEach(d => { if (d[2] && !/^https?:/.test(d[2])) stier.add(d[2]); }));
  [...stier].sort().forEach(p => {
    const abs = path.join(root, p); if (!fs.existsSync(abs)) return;
    const sha = crypto.createHash('sha256').update(fs.readFileSync(abs)).digest('hex');
    let dato;
    if (gml[p] && gml[p].sha256 === sha) dato = gml[p].dato;
    else { dato = lesDato(abs); lest++; }
    filer[p] = { dato: dato || null, sha256: sha };
    if (dato) funnet++; else mangler.push(p);
  });
  fs.writeFileSync(utP, JSON.stringify({ oppdatert: new Date().toISOString().slice(0, 10), filer }));
  return { sds: Object.keys(filer).length, medDato: funnet, lestNa: lest, mangler };
}

module.exports = { build, datoFraTekst };
if (require.main === module) {
  const r = build(path.join(__dirname, '..'));
  console.log('SDS: ' + r.sds + ', med dato: ' + r.medDato + ', lest nå: ' + r.lestNa + ', uten dato: ' + r.mangler.length);
  r.mangler.forEach(p => console.log('  uten dato: ' + p));
}
