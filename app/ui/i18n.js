'use strict';
/* Üç dilli arayüz. Kaynak dil Türkçedir: anahtar, Türkçe metnin kendisidir (lang.js, [tr, en, ku]).
   T`...${x}...`  arayüz metni, değişkenler {0}, {1} olur.    T(metin)  sabit metin.
   TX(metin)      Python'dan gelen metin; yalnızca LANG_PATTERNS ile eşlenir ki sitelerden gelen veri çevrilmesin. */
const LANGS = ['tr','en','ku'];
let LANG = 'tr';
const LOCALE = () => LANG === 'en' ? 'en-GB' : 'tr';  // Kurmancî sayı ve tarih yazılışı Türkçedekiyle aynıdır
const langTable = new Map(LANG_ROWS.map(r => [r[0], r]));
const langBack = new Map(LANG_PATTERNS.filter(r => !/\{\d\}/.test(r[0])).map(r => [r[0], r]));
const langPatterns = LANG_PATTERNS.filter(r => /\{\d\}/.test(r[0])).map(r => [new RegExp('^' + r[0].split(/\{\d\}/).map(x => x.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')).join('([\\s\\S]*?)') + '$'), r]);
const langFill = (text, values) => text.replace(/\{(\d)\}/g, (_, n) => values[n] ?? '');
function T(text, ...values) {
  if (Array.isArray(text)) { const key = text.reduce((a, s, i) => a + `{${i-1}}` + s); return langFill(langTable.get(key)?.[LANGS.indexOf(LANG)] || key, values).replace(/^1 checks\b/,'1 check'); }
  return text == null ? text : langTable.get(text)?.[LANGS.indexOf(LANG)] || text;
}
function TX(text) {
  if (typeof text !== 'string' || LANG === 'tr') return text;
  if (langBack.has(text)) return langBack.get(text)[LANGS.indexOf(LANG)];
  if (text.length < 1500) for (const [re, row] of langPatterns) { const m = re.exec(text); if (m) return langFill(row[LANGS.indexOf(LANG)], m.slice(1).map(TX)); }
  return text;
}
const netLocal = res => ({...res, title:TX(res.title), sections:res.sections.map(s => ({...s, title:TX(s.title), error:TX(s.error), note:TX(s.note), rows:s.rows?.map(r => r.map(TX))}))});

/* index.html içindeki sabit metinler: ilk halleri saklanır, dil değişince yeniden yazılır. Programın sonradan değiştirdiği metne dokunulmaz. */
const langStatic = [];
function collectStatic() {
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
  for (let n = walk.currentNode; n; n = walk.nextNode()) {
    if (n.nodeType === 3) { const key = n.data.trim(); if (langTable.has(key)) langStatic.push({n, key, last:n.data, get:() => n.data, set:v => { n.data = v; }, wrap:n.data.split(key)}); }
    else for (const a of ['title','placeholder','aria-label']) { const key = n.getAttribute(a); if (langTable.has(key)) langStatic.push({n, key, last:key, get:() => n.getAttribute(a), set:v => n.setAttribute(a,v), wrap:['','']}); }
  }
}
function applyStatic() {
  document.documentElement.lang = LANG;
  for (const s of langStatic) if (s.get() === s.last) { s.last = s.wrap[0] + T(s.key) + s.wrap[1]; s.set(s.last); }
}
const langGuess = () => { const l = (navigator.language || '').slice(0,2).toLowerCase(); return l === 'tr' ? 'tr' : l === 'ku' ? 'ku' : 'en'; };
