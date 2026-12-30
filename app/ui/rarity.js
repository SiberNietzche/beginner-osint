'use strict';
/* Bir kullanıcı adının ne kadar ayırt edici olduğunu çevrimdışı tahmin eder. Yalnızca adın kendisine bakar, hiçbir yere istek göndermez.
   Yöntem Lattice projesinden (Apache-2.0, shared/username-rarity.js) kısaltılarak uyarlandı, Türkçe ad ve kelimeler eklendi. */
const rarityOf = (() => {
  const set = (...texts) => new Set(texts.join(' ').split(' '));
  const NAMES = set(COMMON_NAMES, TR_NAMES), SURNAMES = set(COMMON_SURNAMES, TR_SURNAMES), WORDS = set(COMMON_WORDS, HANDLE_WORDS, TR_WORDS);
  const PREFIXES = ['official','real','the','its','iam','im','mr','ms','dr','xxx','xx','ben','bay'], SUFFIXES = ['official','resmi','real','gaming','games','plays','live','music','ttv','tv','yt','hd','xxx','xx','dev','art','tr'];
  const WALKS = ['qwertyuiop','asdfghjkl','zxcvbnm','1qaz2wsx3edc4rfv','1234567890','abcdefghijklmnopqrstuvwxyz'].flatMap(w => [w, [...w].reverse().join('')]);
  const known = w => NAMES.has(w) || SURNAMES.has(w) || WORDS.has(w), kind = w => NAMES.has(w) ? 'yaygın ad' : SURNAMES.has(w) ? 'yaygın soyadı' : 'yaygın kelime';
  /* Harfleri en az `min` uzunlukta bilinen kelimelere böler: açıklanan harf sayısı ve tam bölünme varsa parçalar. */
  function segment(s, min) {
    const cover = [0], full = [[]];
    for (let i = 1; i <= s.length; i++) { cover[i] = cover[i-1]; full[i] = null;
      for (let j = Math.max(0, i-12); j <= i-min; j++) { const w = s.slice(j,i); if (!known(w)) continue; cover[i] = Math.max(cover[i], cover[j]+w.length); if (full[j] && (!full[i] || full[j].length+1 < full[i].length)) full[i] = [...full[j], w]; } }
    return {covered:cover[s.length], pieces:full[s.length]};
  }
  const walked = s => { const mark = Array(s.length).fill(false); for (const row of WALKS) for (let a = 0; a+4 <= row.length; a++) for (let at = s.indexOf(row.slice(a,a+4)); at >= 0; at = s.indexOf(row.slice(a,a+4), at+1)) mark.fill(true, at, at+4); return mark.filter(Boolean).length / s.length; };
  const digits = d => /^(19[5-9]\d|20[0-3]\d)$/.test(d) ? 'yıl' : d.length <= 3 ? 'kısa sayı' : /^(\d)\1+$/.test(d) || '01234567890'.includes(d) || '9876543210'.includes(d) ? 'sıralı sayı' : '';
  function spread(s) { const n = {}; for (const c of s) n[c] = (n[c]||0)+1; return s.length > 1 ? -Object.values(n).reduce((h,x) => h + x/s.length*Math.log2(x/s.length), 0) / Math.log2(s.length) : 0; }
  return handle => {
    const plain = foldName(String(handle || '').trim().replace(/^@+/,'')), core = plain.replace(/[._\-\s]+/g,''); if (!core || !/^[a-z0-9]+$/.test(core)) return null;
    const L = core.length, letters = core.replace(/\d/g,''), clamp = x => Math.max(0, Math.min(1, x)); let cap = 1, why = ''; const limit = (v, text) => { if (v < cap) { cap = v; why = text; } };
    const seg = letters ? segment(letters,4) : {covered:0}, classes = /[a-z]/.test(core) + /\d/.test(core) + /[._-]/.test(plain);
    const base = .35*clamp((L-3)/9) + .45*(letters ? 1-seg.covered/letters.length : 1) + .1*clamp((classes-1)/2) + .1*spread(core);
    if (L >= 6 && /^(.{1,4})\1{2,}$/.test(core)) limit(.12,'yinelenen kalıp');
    if (L <= 3) limit(.15,'çok kısa'); else if (L === 4) limit(.35,'kısa'); else if (L === 5) limit(.55,'oldukça kısa');
    if (L >= 4 && new Set(core).size <= 2) limit(.1,'yinelenen harfler'); if (L >= 4 && walked(core) >= .6) limit(.1,'klavye sırası'); if (/^\d+$/.test(core) && L <= 6) limit(.15,'kısa sayı');
    if (known(core)) limit(.12, kind(core));
    let rest = core;
    for (let i = 0; i < 2; i++) { for (const p of PREFIXES) if (!known(rest) && rest.length-p.length >= 3 && rest.startsWith(p)) rest = rest.slice(p.length); for (const p of SUFFIXES) if (!known(rest) && rest.length-p.length >= 3 && rest.endsWith(p)) rest = rest.slice(0,-p.length); }
    if (rest !== core && known(rest)) limit(.2, kind(rest)+' ve sık kullanılan bir ek');
    const m = /^([a-z]+)(\d+)$/.exec(rest) || /^(\d+)([a-z]+)$/.exec(rest);
    if (m) { const [w,d] = /^\d/.test(m[1]) ? [m[2],m[1]] : [m[1],m[2]], simple = digits(d); if (known(w)) limit(simple ? .22 : .45, `${kind(w)} ve ${simple || 'uzun sayı'}`); else if (simple && w.length >= 6 && segment(w,3).pieces?.length <= 2) limit(.36, `yaygın kelimeler ve ${simple}`); }
    const word = rest.replace(/\d+$/,'');
    if (/^[a-z]{6,}$/.test(word) && !known(word)) { let person = false; for (let i = 3; i <= word.length-3; i++) { const a = word.slice(0,i), b = word.slice(i); person ||= NAMES.has(a) && SURNAMES.has(b) || SURNAMES.has(a) && NAMES.has(b); }
      const parts = segment(word,3).pieces?.length; if (person) limit(.3,'yaygın ad ve soyadı'); else if (parts === 2) limit(.38,'iki yaygın kelime'); else if (parts === 3) limit(.55,'üç yaygın kelime'); }
    if (!known(word)) { if (/^[a-z]{5,}$/.test(word) && SURNAMES.has(word.slice(1))) limit(.4,'baş harf ve yaygın soyadı'); else if (/^[a-z]{5,}$/.test(word) && NAMES.has(word.slice(0,-1))) limit(.32,'yaygın ad ve bir harf'); }
    const score = Math.min(base,cap), level = score < .3 ? 0 : score < .5 ? 1 : score < .72 ? 2 : 3;
    return {score:Math.round(score*100)/100, level, label:['Çok yaygın ad','Yaygın sayılabilecek ad','Ayırt edici ad','Çok ayırt edici ad'][level], reason:why || (seg.covered ? 'bir bölümü yaygın kelime' : 'yaygın kelime içermiyor'),
      note:['Bu adı birçok farklı kişi kullanır. Yalnızca ad eşleşmesi zayıf ipucudur.','Bu adı başkaları da kullanıyor olabilir. Eşleşmeyi ikinci bir bilgiyle destekle.','Ad eşleşmesi burada daha anlamlıdır, ama yine de kimlik kanıtı değildir.','Ad eşleşmesi burada daha anlamlıdır, ama yine de kimlik kanıtı değildir.'][level]};
  };
})();
