'use strict';
/* Ad soyaddan olası kullanıcı adları türetir. "Ayşe Nur Yılmaz 1994" gibi bir yıl eklenebilir. */
const foldName = s => s.toLocaleLowerCase('tr').replace(/ı/g,'i').replace(/ß/g,'ss').replace(/æ/g,'ae').replace(/ø/g,'o').replace(/ł/g,'l').replace(/đ/g,'d').normalize('NFD').replace(/[\u0300-\u036f]/g,'');
function aliasesOf(text) {
  const words = foldName(text).replace(/['’.]/g,'').split(/[\s,_-]+/).filter(Boolean), year = words.find(w => /^(19|20)\d\d$/.test(w)) || '';
  const parts = words.filter(w => w !== year); if (!parts.length || parts.some(w => !/^[a-z0-9]+$/.test(w))) return [];
  const f = parts[0], l = parts.length > 1 ? parts[parts.length-1] : '', mid = parts.slice(1,-1).join(''), yy = year.slice(2);
  const out = !l ? [f] : [f+l, `${f}.${l}`, `${f}_${l}`, `${f}-${l}`, f[0]+l, l+f, `${l}.${f}`, `${l}_${f}`, `${f[0]}.${l}`, `${f[0]}_${l}`, f+l[0]];
  if (mid) out.splice(3, 0, f+mid+l, mid+l, `${mid}.${l}`, f+mid);
  if (year) out.splice(l ? 3 : 1, 0, ...(l ? [f+l+year, f+l+yy, `${f}.${l}${yy}`, `${f}_${l}${yy}`, f+year, f+yy] : [f+year, f+yy, `${f}_${year}`, `${f}.${yy}`]));
  return [...new Set(out)].filter(x => x.length > 2 && x.length <= 30).slice(0,24);
}
