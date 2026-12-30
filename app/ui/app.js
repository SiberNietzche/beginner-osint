'use strict';
const $ = id => document.getElementById(id), api = () => pywebview.api;
const el = (tag, text, cls) => { const e = document.createElement(tag); if (text != null) e.textContent = text; if (cls) e.className = cls; return e; };
const button = (text, fn, cls) => { const b = el('button', text, cls); b.type = 'button'; b.onclick = fn; return b; };
const num = n => n.toLocaleString(LOCALE()), picked = name => document.querySelector(`input[name=${name}]:checked`).value;
const LABELS = {'Found':'Bulundu','Needs review':'İncele','No match':'Eşleşme yok','Inconclusive':'Belirsiz','Blocked':'Engellendi','Rate limited':'Hız sınırı','Error':'Hata','Skipped':'Atlandı','Username available':'Ad boşta','Username unavailable':'Ad alınmış','Failed control':'Sınama başarısız','Suggested search links':'Arama bağlantıları','Address and domain analysis':'Adres analizi','Phone number analysis':'Numara analizi','Supporting information':'Ek bilgi','No reputation records':'Kayıt yok','Search results':'Arama sonucu','Validation signal':'Doğrulama sinyali','Range listed':'Aralık kayıtlı','Channel found':'Kanal bulundu','Archived URL found':'Arşiv kaydı bulundu','Author archive found':'Yazar sayfası bulundu','Blog found':'Blog bulundu','Creator embed found':'Hesap bulundu','Creator page found':'Üretici sayfası bulundu','Forum profile found':'Forum profili bulundu','Invite found':'Davet bulundu','Profile found':'Profil bulundu','Public page found':'Sayfa bulundu','Public profile found':'Profil bulundu','Timeline author found':'Hesap bulundu','Third-party profile':'Üçüncü taraf kaydı','Exposure signal':'Sızıntı işareti','Reputation signal':'İtibar sinyali','Routing signal':'Yönlendirme sinyali','Not verified':'Doğrulanmadı','Negative control inconclusive':'Sınama belirsiz'};
const EXPLAIN = {'Archived URL found':'İnternet arşivinde bu adrese ait eski bir kayıt var. Hesap bugün silinmiş veya el değiştirmiş olabilir.','Invite found':'Bu adla bir sunucu daveti var. Bu bir kişi hesabı değil, sunucu bağlantısıdır.','Third-party profile':'Bilgi platformun kendisinden değil, onu izleyen başka bir siteden geliyor. Asıl platformda doğrula.','Public page found':'Bu adla herkese açık bir sayfa var. Kişiye değil bir markaya veya gruba ait olabilir.','Found':'Site bu değer için bir hesap olduğunu bildirdi. Hesabın aradığın kişiye ait olduğunu bu tek başına göstermez, aynı adı başka biri almış olabilir.','Channel found':'Bu adla bir kanal var. Kanalın aradığın kişiye ait olduğunu içeriğinden doğrula.','Needs review':'Bir işaret var ama kanıt zayıf. Sayfa giriş ekranı, boş profil ya da başka birinin hesabı olabilir. Açıp bakmadan güvenme.','No match':'Bu kontrol hesap görmedi. Hesap gizli, silinmiş veya farklı bir adla açılmış olabilir.','Inconclusive':'Sitenin yanıtı hesap olup olmadığını göstermeye yetmedi. Sayfayı kendin açıp bakabilirsin.','Blocked':'Site otomatik kontrolü engelledi. Sayfayı kendin açarsan sonuç görebilirsin.','Rate limited':'Site çok istek aldığı için yanıt vermedi. Bir süre sonra sakin tempoda yeniden dene.','Error':'Siteye ulaşılamadı veya yanıt gecikti. Bu, hesabın olmadığı anlamına gelmez.','Skipped':'Bu kontrol seçtiğin ayarlarla çalıştırılmadı.','Failed control':'Aynı kontrol uydurma bir ada da "var" dedi, bu yüzden sonucu güvenilir değil.','Username available':'Site bu adın kayıt için boş olduğunu söylüyor. Eskiden kullanılmış olabilir.','Address and domain analysis':'Adresin biçimi ve alan adı incelendi. Posta kutusunun gerçekten var olup olmadığına bakılmadı.','Phone number analysis':'Ülke, biçim ve operatör bilgisi çevrimdışı numara veritabanından gelir. Numaranın sahibini göstermez.'};
const ERRORS = [[/HTTP 30\d|unfollowed redirect/i,'Site başka bir sayfaya yönlendirdi, hesap durumu anlaşılamadı'],[/HTTP 404/i,'Kontrol adresi yanıt vermedi (404)'],[/HTTP 410/i,'Site bu kontrol yolunu kapatmış'],[/HTTP 422|request rejected/i,'Site isteği geri çevirdi'],[/HTTP 5\d\d/i,'Sitenin sunucusunda sorun var'],[/decod|decompress/i,'Sitenin yanıtı okunamadı'],[/no configured profile marker|profile marker/i,'Sayfada profil işareti bulunamadı'],[/lacks explicit absence|does not establish|status is unknown/i,'Yanıt, hesabın olup olmadığını göstermiyor'],[/empty response/i,'Site boş yanıt verdi'],[/deadline|timeout|timed out/i,'Site süresi içinde yanıt vermedi'],[/cloudflare|captcha|challenge|bot protection|anubis/i,'Bot koruması çıktı'],[/HTTP 403|access denied/i,'Site erişimi reddetti'],[/HTTP 401|login required/i,'Site giriş yapılmasını istiyor'],[/HTTP 429/i,'Site istekleri sınırladı'],[/resolve hostname|getaddrinfo/i,'Site adresi bulunamadı'],[/connect|connection/i,'Siteye bağlanılamadı'],[/does not mention/i,'Sayfada aranan ad geçmiyor'],[/redirect/i,'Site başka bir sayfaya yönlendirdi']];
const easyError = e => { const m = ERRORS.find(([r]) => r.test(e)); return m ? T(m[1]) : TX(e); };
const PROBLEM = new Set(['error','blocked','rate_limited','unknown']);
const COLORS = {found:'#dcb95f', not_found:'#6b5a4c', skipped:'#33271f', error:'#8f1a20', blocked:'#d8202b', rate_limited:'#d8202b', unknown:'#9a7f66'};
const CAT_ICON = {learn:'learn'};
const realKind = () => picked('kind') === 'name' ? 'username' : picked('kind');
const KIND = {name:['kullanıcı adı','Ayşe Yılmaz','Ad ve soyadı yaz, olası kullanıcı adları türetilsin. İstersen doğum yılını da ekle.'], username:['kullanıcı adı','ornek_kullanici','Başındaki @ işaretini yazman gerekmez. Büyük küçük harf çoğu sitede fark etmez.'], email:['e-posta','ornek@alanadi.com','Adresle açılmış hesaplara bakılır. Adres sahibine bildirim gönderebilen kontroller kapalıdır.'], phone:['telefon','+90 5XX XXX XX XX','Numarayı + ve ülke koduyla yaz. Otomatik telefon kontrolü az sitede var, numara analizi ise her zaman yapılır.']};
const TRADE = {platform:['Hızlıdır, sonuç az ve okunması kolaydır.','Kişinin başka sitelerdeki izlerini göstermez.'], category:['İlgili siteleri toplar, konu dışı sonuç azalır.','Bazı siteler yanlış kategoride olabilir.'], all:['Bilmediğin hesapları da ortaya çıkarabilir.','Çok sonuç verir ve aynı adı kullanan başka kişiler karışır.']};

/* ---- Ana sayfa ---- */
let catalog = null, chosen = new Map(), lastSearch = null;
const kindIndex = () => ({username:3,email:4,phone:5})[realKind()];
const icon = cat => `art/${CAT_ICON[cat] || cat}.svg`;
function drawCategories() {
  const c = catalog, old = $('platformCategory').value, oldCat = document.querySelector('input[name=cat]:checked')?.value || 'social';
  $('platformCategory').replaceChildren(new Option(T('Öne çıkanlar'),''), ...c.categories.map(([k,n]) => new Option(T(n),k))); $('platformCategory').value = old;
  $('categoryPick').replaceChildren(...c.categories.map(([k,n]) => { const l = el('label'), r = el('input'), i = el('img'); r.type = 'radio'; r.name = 'cat'; r.value = k; r.checked = k === oldCat; i.src = icon(k); i.alt = ''; l.append(r, i, el('b',T(n)), el('small')); return l; }));
}
async function loadCatalog() {
  const c = await api().catalog();
  if (c.error) { $('platformNote').textContent = TX(c.error); return; }
  catalog = c; drawCategories();
  if (!lastSearch && !chosen.size) { const t = c.platforms.find(p => p[0] === 'telegram'); if (t) chosen.set(t[0], t); }
  for (const id of [...chosen.keys()]) { const p = c.platforms.find(p => p[0] === id); if (p) chosen.set(id,p); else chosen.delete(id); }
  refreshHome();
}
const count = p => p[kindIndex()] + (realKind() === 'username' ? p[7] : 0);
const catTotal = cat => catalog.platforms.reduce((s,p) => s + (p[2] === cat ? p[kindIndex()] : 0), 0);
function drawPlatforms() {
  if (!catalog) { $('platforms').replaceChildren(el('p',T('Platform listesi hazırlanıyor.'),'help')); return; }
  const text = $('platformFilter').value.trim().toLocaleLowerCase('tr'), cat = $('platformCategory').value;
  let list = catalog.platforms.filter(p => text ? (p[1].toLocaleLowerCase('tr').includes(text) || p[0].includes(text)) && (!cat || p[2] === cat) : cat ? p[2] === cat : p[6]);
  const able = p => count(p) || MANUAL[p[0]]?.[realKind()];
  list = list.map((p,i) => [p,i]).sort(([a,i],[b,j]) => (!!able(b)-!!able(a)) || (b[6]-a[6]) || (text ? a[1].length-b[1].length : 0) || i-j).map(([p]) => p);
  $('platforms').replaceChildren(...list.slice(0,120).map(p => {
    const b = button(null, () => { chosen.has(p[0]) ? chosen.delete(p[0]) : chosen.size < 50 && chosen.set(p[0],p); refreshHome(); }, able(p) ? '' : 'none'), i = el('img'); i.src = icon(p[2]); i.alt = '';
    b.setAttribute('aria-pressed', chosen.has(p[0])); b.title = p[1]; b.append(i, el('b',p[1]), el('small', count(p) ? T`${count(p)} kontrol` : able(p) ? T('yalnızca bağlantı') : 'desteklemiyor')); return b; }));
  $('platformNote').textContent = !list.length ? T('Bu adla desteklenen bir platform yok.') : list.length > 120 ? T`${num(list.length)} platformdan ilk 120 tanesi görünüyor. Daraltmak için adını yaz.` : text || cat ? T`${num(list.length)} platform.` : T`Listede olmayanı ara: ${num(catalog.platforms.length)} platform destekleniyor. Birden çok seçebilirsin.`;
}
function duration(n) { return n <= 12 ? T('birkaç saniye') : n <= 60 ? T('yarım dakika kadar') : n <= 320 ? T('yaklaşık bir dakika') : T`yaklaşık ${Math.max(2, Math.round(n/890))} dakika`; }
/* Ad soyaddan türetilen adlar: kullanıcı aranacakları seçer. */
const MAX_NAMES = 8; let aliasFor = '', aliasPicked = new Set();
function drawAliases() {
  const on = picked('kind') === 'name', text = $('query').value.trim(), box = $('aliases'); box.hidden = !on || !text; if (box.hidden) return;
  const list = aliasesOf(text); if (aliasFor !== text) { aliasFor = text; aliasPicked = new Set(list.slice(0,4)); }
  const help = el('p',list.length ? T`Aranacak adları seç, en fazla ${MAX_NAMES}. Her ad kontrol sayısını katlar.` : T('Bu yazıdan kullanıcı adı türetilemedi. Adı Latin harfleriyle yaz.'),'help'), keys = el('div',null,'chips');
  keys.append(...list.map(a => { const b = button(a, () => { aliasPicked.has(a) ? aliasPicked.delete(a) : aliasPicked.size < MAX_NAMES && aliasPicked.add(a); refreshHome(false); $('aliases').querySelector(`[data-a="${a}"]`)?.focus(); }); b.dataset.a = a; b.setAttribute('aria-pressed', aliasPicked.has(a)); return b; }));
  box.replaceChildren(help, keys);
}
const namesToScan = () => picked('kind') === 'name' ? [...aliasPicked] : [];
function plan() { const p = planOne(); if (picked('kind') === 'name' && p.n) p.n *= Math.max(1, aliasPicked.size); return p; }
function planOne() {
  const kind = realKind(), scope = picked('scope'), k = kindIndex(); if (!catalog) return {scope, kind, n:0, name:'', wait:true};
  if (scope === 'platform') { const ps = [...chosen.values()]; return {scope, kind, n:ps.reduce((s,p) => s+count(p),0), manual:ps.some(p => manualLinks(p[0],kind,'x').length), name:ps.length > 3 ? T`${ps.length} platformda` : ps.length ? T`${ps.map(p => p[1]).join(', ')} içinde` : '', empty:!ps.length}; }
  const cat = document.querySelector('input[name=cat]:checked')?.value, all = scope === 'category' ? catTotal(cat) : catalog.platforms.reduce((s,p) => s + (p[2] !== 'adult' || $('nsfw').checked ? p[k] : 0), 0);
  const wide = kind !== 'username' ? 0 : catalog.platforms.reduce((s,p) => s + ((scope === 'category' ? p[2] === cat : p[2] !== 'adult' || $('nsfw').checked) ? p[7] : 0), 0), depth = picked('depth');
  return {scope, kind, cat, all, wide, depth, n:depth === 'fast' && kind !== 'phone' ? Math.min(300,all) : all + (depth === 'wide' ? wide : 0), name:scope === 'category' ? T`${T(catalog.categories.find(c => c[0] === cat)[1])} kategorisinde` : T('Bütün katalogda')};
}
function refreshHome(list = true) {
  drawAliases(); const kind = realKind(), scope = picked('scope'), byName = picked('kind') === 'name', [name, hint, help] = KIND[picked('kind')].map(x => T(x)), p = plan(), q = $('query').value.trim();
  $('query').placeholder = hint; $('kindHelp').textContent = help;
  $('scopeTrade').replaceChildren(el('small',T(TRADE[scope][0]),'pro'), el('small',T(TRADE[scope][1]),'con'));
  $('platformPick').hidden = scope !== 'platform'; $('categoryPick').hidden = scope !== 'category'; $('nsfwOption').hidden = scope !== 'all';
  $('depthPick').hidden = scope === 'platform' || kind === 'phone' || !(p.all > 300 || p.wide); $('deepOption').hidden = kind !== 'username';
  $('fastDepth').hidden = !(p.all > 300); $('wideDepth').hidden = !p.wide;
  if ((p.depth === 'fast' && p.wide && p.all <= 300) || (p.depth === 'wide' && !p.wide)) { document.querySelector(`input[name=depth][value=${p.all > 300 ? 'fast' : 'full'}]`).checked = true; return refreshHome(list); }
  if (p.wide) { $('wideGain').textContent = T`${num(p.wide)} forum ve topluluk sitesi daha ekler. Her biri uydurma adlarla sınandı.`; $('wideCost').textContent = T`Toplam ${num(p.all+p.wide)} kontrol, ${duration(p.all+p.wide)}.`; }
  if (p.all) $('fullCost').textContent = T`${num(p.all)} kontrol, ${duration(p.all)}. Daha çok hata ve yanlış eşleşme verir.`;
  if (catalog) for (const l of $('categoryPick').children) l.querySelector('small').textContent = T`${num(catTotal(l.querySelector('input').value))} kontrol`;
  $('picked').replaceChildren(...[...chosen.values()].map(x => { const b = button(x[1]+' ×', () => { chosen.delete(x[0]); refreshHome(); }); b.setAttribute('aria-label', T`${x[1]} seçimini kaldır`); return b; }));
  if (list && scope === 'platform') drawPlatforms();
  let problem = '';
  if (p.empty) problem = T('En az bir platform seç.'); else if (!p.wait && !p.n && !p.manual) problem = T`Bu seçimde ${name} için kontrol yok. Başka bir platform veya kategori seç.`;
  else if (kind === 'email' && q && !/^\S+@\S+\.\S+$/.test(q)) problem = T('E-posta adresi eksik görünüyor.'); else if (kind === 'phone' && q && !/^\+[\d\s()-]{7,}$/.test(q)) problem = T('Numarayı + ve ülke koduyla yaz, örneğin +90.');
  else if (byName && q && !aliasPicked.size) problem = T('Aranacak en az bir ad seç.'); else if (kind === 'username' && !byName && /\s/.test(q)) problem = T('Kullanıcı adında boşluk olmaz. İsimle aramak için "Ad soyad"ı seç.');
  const rare = kind === 'username' && !byName && q && !/\s/.test(q) ? rarityOf(q) : null; $('rarity').hidden = !rare; if (rare) $('rarity').textContent = rareText(rare);
  $('briefTitle').textContent = byName && q ? T`${aliasPicked.size} olası ad aranacak` : q ? T`"${q}" aranacak` : T('Aramaya hazır');
  $('briefText').textContent = p.wait ? T('Platform listesi hazırlanıyor.') : p.empty ? '' : p.n ? T`${p.name} ${(p.n > 300 ? T('en fazla ') : '')+num(p.n)} ${name} kontrolü yapılacak. Süre: ${duration(p.n * ($('verify').checked ? 1.6 : 1))}.` : p.manual ? T`${p.name} otomatik ${name} kontrolü yok. Elle açabileceğin bağlantılar hazırlanacak.` : '';
  $('problem').textContent = problem; $('start').disabled = !!problem || !q || !!p.wait;
}
$('home').addEventListener('change', () => refreshHome()); $('query').addEventListener('input', () => refreshHome(false)); $('aliases').addEventListener('change', e => e.stopPropagation());
$('platformFilter').addEventListener('input', drawPlatforms);
$('platformFilter').addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); $('platforms').querySelector('button')?.click(); } });
const view = v => { document.body.dataset.view = v; $('back').toggleAttribute('aria-current', false); if (v === 'home') $('back').setAttribute('aria-current','page'); if (v === 'scan') { redraw(); paint(); } else refreshHome(); };

/* ---- Tarama durumu ---- */
let stateText = () => ''; const say = f => { stateText = f; $('state').textContent = f(); };
const rareText = r => TX(r.label)+': '+TX(r.reason)+'. '+TX(r.note);
let deepInfo = '', deepening = false, rows = [], shown = [], total = 0, tab = 'found', selected = null, running = false, paused = false, query = '', logs = [], updateKey = '', engine = '', shared = new Map(), noteTimer = 0;
const ROW = 50, isHit = r => r.status === 'found' && !r.info, label = r => T(LABELS[r.label]) || r.label;
const TAB_HELP = {found:'Önce buradan başla. Ayrıntısı çok olanlar üsttedir. Bir satıra tıkla, sayfayı aç ve kararını ver.', problem:'Bu siteler yanıt vermedi. Sonuç "yok" değil, "bilinmiyor" demektir.', all:'Yapılan bütün kontroller.', log:'Kontroller tamamlandıkça buraya yazılır.'};

/* Harita: dış halka tüm kontroller, iç halka merkezdeki sorguya bağlanan bulgular. */
const canvas = $('canvas'), ctx = canvas.getContext('2d'); let hits = [], drawQueued = false;
function draw() {
  drawQueued = false; const w = canvas.clientWidth, h = canvas.clientHeight, dpr = devicePixelRatio || 1; if (!w || !h) return;
  if (canvas.width !== Math.round(w*dpr) || canvas.height !== Math.round(h*dpr)) { canvas.width = Math.round(w*dpr); canvas.height = Math.round(h*dpr); }
  ctx.setTransform(dpr,0,0,dpr,0,0); ctx.clearRect(0,0,w,h);
  const cx = w/2, cy = h/2, R = Math.min(w,h)/2 - 8, inner = R*.7, checks = rows.filter(r => !r.info), n = Math.max(total, checks.length) || 900;
  const size = Math.max(1.4, Math.min(12, Math.sqrt((R*R-inner*inner)*Math.PI/n)*.62));
  for (let i=0;i<n;i++) { const few = n < 40, a = few ? i/n*Math.PI*2-Math.PI/2+.3 : i*2.399963, r = few ? R*.88 : Math.sqrt(inner*inner+(R*R-inner*inner)*((i+.5)/n)), row = checks[i];
    ctx.fillStyle = row ? COLORS[row.status] || COLORS.unknown : '#271d18'; ctx.fillRect(cx+Math.cos(a)*r-size/2, cy+Math.sin(a)*r-size/2, size, size); }
  const found = checks.filter(isHit), ring = inner*.66; hits = []; ctx.font = '600 13px Bahnschrift, "Segoe UI"'; ctx.textBaseline = 'middle';
  found.forEach((row,i) => { const a = i/found.length*Math.PI*2 - Math.PI/2, x = cx+Math.cos(a)*ring, y = cy+Math.sin(a)*ring, no = row.decision === 'unrelated', c = row.decision === 'relevant' ? '#f7e9b8' : no ? '#5a473b' : '#dcb95f', sure = row.label !== 'Needs review';
    ctx.strokeStyle = c+(sure ? '99' : '44'); ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(cx,cy); ctx.lineTo(x,y); ctx.stroke();
    ctx.beginPath(); ctx.arc(x,y,5,0,7); ctx.fillStyle = sure ? c : '#000000'; ctx.fill(); ctx.strokeStyle = c; ctx.stroke();
    if (found.length <= 26) { ctx.fillStyle = no ? '#94846b' : '#f1e8d0'; ctx.textAlign = Math.cos(a) < -.2 ? 'right' : Math.cos(a) > .2 ? 'left' : 'center'; const full = row.query && row.query !== query ? `${row.query}, ${row.site}` : row.site, s = full.length > 26 ? full.slice(0,25)+'…' : full; ctx.fillText(s, x+(ctx.textAlign==='left'?11:ctx.textAlign==='right'?-11:0), ctx.textAlign==='center'? y+(Math.sin(a)<0?-15:15):y); }
    hits.push({x,y,row}); });
  if (query) { ctx.font = '600 16px Bahnschrift, "Segoe UI"'; ctx.textAlign = 'center'; const s = query.length>26?query.slice(0,25)+'…':query, tw = ctx.measureText(s).width; ctx.fillStyle = '#a9060f'; ctx.fillRect(cx-tw/2-11,cy-15,tw+22,30); ctx.fillStyle = '#fff6db'; ctx.fillText(s,cx,cy+1); }
}
function redraw() { if (!drawQueued) { drawQueued = true; requestAnimationFrame(draw); } }
new ResizeObserver(redraw).observe(canvas);
const hitAt = e => hits.find(p => Math.hypot(p.x-e.offsetX,p.y-e.offsetY) < 13);
canvas.addEventListener('mousemove', e => { const p = hitAt(e); canvas.style.cursor = p ? 'pointer' : ''; canvas.title = p ? p.row.site : ''; });
canvas.addEventListener('click', e => { const p = hitAt(e); if (p) select(p.row); });

/* Liste: yalnızca görünen satırlar DOM'da tutulur. */
function refilter() {
  const text = $('filter').value.trim().toLocaleLowerCase('tr');
  shown = rows.filter(r => (tab === 'all' || (tab === 'found' ? r.status === 'found' : PROBLEM.has(r.status))) && (!text || (r.site+' '+(r.url||'')).toLocaleLowerCase('tr').includes(text)));
  if (tab === 'found') shown.sort((a,b) => (a.info-b.info) || ((a.label==='Needs review')-(b.label==='Needs review')) || (running ? 0 : Object.keys(b.fields).length-Object.keys(a.fields).length) || a.site.localeCompare(b.site,'tr'));
  $('spacer').style.height = shown.length*ROW+'px'; $('empty').hidden = shown.length > 0;
  $('empty').textContent = text ? T('Süzgece uyan site yok.') : running ? T('Sonuçlar tarama ilerledikçe burada birikir.') : tab === 'found' ? T('Bulgu yok. "Sonuçsuz" sekmesindeki siteler yanıt vermedi, onları elle açıp bakabilirsin.') : T('Bu bölümde sonuç yok.');
  paint();
}
function paint() {
  const list = $('list'), first = Math.max(0, Math.floor(list.scrollTop/ROW)-4), last = Math.min(shown.length, first+Math.ceil(list.clientHeight/ROW)+9), keep = document.activeElement?.dataset?.i, nodes = [];
  for (let i=first;i<last;i++) { const r = shown[i], b = button(null, () => select(r), 'row '+(r.info?'info':r.status==='found'?'found':PROBLEM.has(r.status)?'problem':'')); b.style.top = i*ROW+'px'; b.dataset.i = i; b.setAttribute('aria-current', r === selected);
    const text = el('div'), state = el('span', label(r)); text.append(el('b', siteName(r)+(r.query && r.query !== query && !r.info ? ', '+r.query : '')), el('small', r.err ? easyError(r.err) : r.url || '')); if (r.decision && r.decision !== 'unreviewed') state.append(el('em', r.decision === 'relevant' ? T('Eşleşiyor') : T('İlgisiz'), r.decision)); b.append(el('i'), text, state); nodes.push(b); }
  $('spacer').replaceChildren(...nodes); if (keep != null) $('spacer').querySelector(`[data-i="${keep}"]`)?.focus({preventScroll:true});
}
$('list').addEventListener('scroll', paint); new ResizeObserver(paint).observe($('list'));

/* ---- Numara kartı ---- */
const NUMBER_TYPE = {MOBILE:'Cep telefonu',FIXED_LINE:'Sabit hat',FIXED_LINE_OR_MOBILE:'Sabit hat veya cep',TOLL_FREE:'Ücretsiz arama hattı',PREMIUM_RATE:'Ücretli hat',SHARED_COST:'Ortak ücretli hat',VOIP:'İnternet telefonu',UAN:'Kurumsal hat',PERSONAL_NUMBER:'Kişisel yönlendirme numarası',PAGER:'Çağrı cihazı',VOICEMAIL:'Sesli mesaj',UNKNOWN:'Bilinmiyor'};
const isCard = r => r.cat === 'analysis' && !!r.fields.e164, isListing = r => r.cat === 'phone-listing', siteName = r => isCard(r) ? T('Numara kartı') : r.site;
// Bazı siteler engel yerine başka sayfaya yönlendirir; motor bunu "belirsiz" sayar.
const maybeWall = r => r.cat === 'reputation' && r.status === 'unknown' && isWeb(r.url), WALL_TEXT = 'Site programa açık yanıt vermedi, büyük olasılıkla bot koruması var. Sayfayı açıp doğrulamayı elle geçmelisin.';
const MAP_NOTE = 'Bazı numara sitelerindeki harita iğnesi yalnızca ülkenin orta noktasını gösterir. Kişinin konumu değildir.';
const BOT_TEXT = 'Bu site bot koruması kullanıyor ve programa yanıt vermedi. Program korumayı aşmaz. Sayfayı açıp doğrulamayı elle geçmelisin.';
const SOCIAL = ['instagram.com','facebook.com','x.com','tiktok.com','linkedin.com','youtube.com','t.me'];
function searches(f) {
  const digits = (f.national || '').replace(/\D/g,''), nsn = f.nsn || digits.replace(/^0/,''), forms = [...new Set([f.national, f.international, f.e164, digits, nsn.length === 10 ? `${nsn.slice(0,3)} ${nsn.slice(3,6)} ${nsn.slice(6,8)} ${nsn.slice(8)}` : nsn])].filter(Boolean), q = encodeURIComponent(forms.map(x => `"${x}"`).join(' OR '));
  return [['Google','https://www.google.com/search?q='+q],['Bing','https://www.bing.com/search?q='+q],['DuckDuckGo','https://duckduckgo.com/?q='+q],['Yandex','https://yandex.com/search/?text='+q]];
}
const SMS_SITES = ['receive-smss.com','sms24.me','smstome.com','quackr.io','onlinesim.io','anonymsms.com','freephonenum.com','receive-sms.cc'];
function searchName(name) { document.querySelector('input[name=kind][value=username]').checked = true; $('query').value = name; view('home'); $('query').focus(); }
function numberCard(r) {
  const f = r.fields, out = [], part = (title, help) => { const s = el('section',null,'card'); s.append(el('h3',title), el('p',help,'help')); out.push(s); return s; };
  const pairs = (s, list) => { const dl = el('dl'); for (const [k,v] of list) if (v) dl.append(el('dt',k), el('dd',v)); s.append(dl); };
  let country = f.country_name; try { if (/^[A-Z]{2}$/.test(f.region)) country = new Intl.DisplayNames([LANG],{type:'region'}).of(f.region); } catch {}
  const fixed = f.number_type === 'FIXED_LINE', warn = el('p',null,'warning'); warn.hidden = true;
  const sure = part(T('Numaradan kesin bilinen'),T('Numaralandırma planından gelir. Numaranın kullanımda olduğunu veya sahibini göstermez.'));
  pairs(sure, [[T('Geçerli mi'),f.valid === 'true' ? T('Evet, biçimi geçerli') : T('Hayır, böyle bir numara dağıtılmamış')],[T('Uluslararası yazılış'),f.international],[T('Ülke'),country],[T('Hat türü'),T(NUMBER_TYPE[f.number_type]) || f.number_type],[T('Alan kodunun bölgesi'),fixed && f.location !== f.country_name ? f.location : ''],[T('İlk operatör'),f.carrier ? T`${f.carrier} (numara sonradan taşınmış olabilir)` : '']]);
  if (!fixed) sure.append(el('p',T('Cep numarasından şehir veya adres anlaşılmaz.'),'help'));
  if (f.region === 'TR') { const a = el('div',null,'actions'); a.append(button(T('Güncel operatörü e-Devlet\'te sorgula'), () => api().open_url('https://www.turkiye.gov.tr/btk-numara-tasima'))); sure.append(a, el('p',T('BTK\'nın resmî hizmeti tarayıcında açılır.'),'help')); }
  const web = part(T('Web\'de yayımlanmış'),T('Ad ve adres yalnızca biri bu numarayla birlikte yayımladıysa bulunur. Çoğunlukla işletme ve kurumlardır.')), listed = rows.filter(x => isListing(x) && x.status === 'found'), osm = rows.find(x => x.src === 'osm');
  for (const x of listed) { const d = el('div',null,'entry'); pairs(d, [[T('Ad'),x.fields.published_name],[T('Unvan'),x.fields.published_title],[T('Adres'),x.fields.published_address],[T('Sayfada geçtiği yer'),x.src === 'web-page' ? x.fields.context : ''],[T('Kaynak'),x.site]]); const a = el('div',null,'actions'); a.append(button(T('Kaynağı incele'), () => select(x))); d.append(a); web.append(d); }
  if (osm && osm.status === 'not_found') web.append(el('p',T('OpenStreetMap işletme kayıtlarında bu numara yok.')));
  if (osm && osm.status === 'error') web.append(el('p',T('OpenStreetMap şu an yanıt vermedi. Bu, kayıt olmadığı anlamına gelmez. Aramayı biraz sonra yinele.')));
  const steps = el('ol'); for (const t of [T('Bir arama motoru seç. Numara farklı yazılışlarıyla aranır.'),T('Bot koruması çıkarsa açılan pencerede elle geç.'),T('İlgili sonucu aç, sonra buraya dönüp "Açık sayfadaki bilgiyi al" düğmesine bas.')]) steps.append(el('li',t));
  const eng = el('div',null,'actions'); eng.append(...searches(f).map(([t,u]) => button(T`${t} ile ara`, () => openInside(u, T`${t} araması`, warn))));
  const take = button(T('Açık sayfadaki bilgiyi al'), async () => { warn.hidden = true; take.disabled = true; const res = await api().read_preview(); take.disabled = false; if (res.error) { warn.textContent = TX(res.error); warn.hidden = false; } }, 'primary'), row = el('div',null,'actions'); row.append(take); warn.id = 'pageNote';
  web.append(steps, eng, row, warn);
  const acc = part(T('Bağlı hesaplar'),T('Program numarayla gizlice hesap yoklamaz: bu tür kontroller kapanmış durumda veya numara sahibine kod gönderebiliyor. Aşağıdakileri sen açarsın.'));
  const chat = el('div',null,'actions'), n = f.e164.replace(/\D/g,''); chat.append(button(T('WhatsApp\'ta aç'), () => api().open_url('https://wa.me/'+n)), button(T('Telegram\'da aç'), () => api().open_url('https://t.me/+'+n)));
  acc.append(chat, el('p',T('Kendi hesabınla açılır. Hesap varsa ad ve fotoğraf, karşı tarafın gizlilik ayarı izin veriyorsa görünür. Mesaj göndermezsen sohbet başlamaz. Açılmaması hesap olmadığını kanıtlamaz.'),'help'));
  const net = el('div',null,'actions'), sites = '('+SOCIAL.map(x => 'site:'+x).join(' OR ')+')', forms = decodeURIComponent(searches(f)[0][1].split('q=')[1]); net.append(button(T('Sosyal ağlarda numarayı ara'), () => openInside('https://www.google.com/search?q='+encodeURIComponent(`(${forms}) ${sites}`), T('Sosyal ağlarda arama'), warn)));
  acc.append(net, el('p',T('Numaranın herkese açık gönderi ve profillerde geçtiği yerleri Google\'da arar.'),'help'));
  const temp = el('div',null,'actions'); temp.append(button(T('Geçici numara mı, ara'), () => openInside('https://www.google.com/search?q='+encodeURIComponent(`("${f.e164}" OR "${n}" OR "${f.international}") (${SMS_SITES.map(x => 'site:'+x).join(' OR ')})`), T('Geçici numara araması'), warn)));
  acc.append(temp, el('p',T('Numaranın, herkesin SMS okuyabildiği geçici numara sitelerinde geçip geçmediğini Google\'da arar. Sonuç çıkarsa numara gerçek bir kişiye ait olmayabilir. Çıkmaması bir şey kanıtlamaz.'),'help'));
  for (const u of new Set(listed.flatMap(x => (x.fields.linked_accounts || '').split('\n').filter(Boolean)))) {
    const name = decodeURIComponent(u.split('/').pop()).replace(/^@/,''), d = el('div',null,'entry'), a = el('div',null,'actions'); a.append(button(T('Profili aç'), () => openInside(u, name, warn)), button(T('Bu kullanıcı adını ara'), () => searchName(name))); d.append(el('p',u), a); acc.append(d); }
  if (listed.some(x => x.fields.linked_accounts)) acc.append(el('p',T('Bu hesaplar numarayla aynı yerde yayımlanmış. Aynı kişiye ait olduklarını profilden doğrula.'),'help'));
  const loose = part(T('Doğrulanmamış'),T('Şikâyet sitelerindeki kayıtlar ve yorumlar. Herkes yazabildiği için kanıt sayılmaz.')), rep = rows.filter(x => !x.info && !isListing(x) && (x.cat === 'reputation' || x.status === 'found'));
  for (const x of rep) { const d = el('div',null,'entry'), a = el('div',null,'actions'); d.append(el('p',`${x.site}: ${label(x)}`)); if (x.status === 'blocked') d.append(el('p',T('Bot koruması var, elle geçmelisin.'),'warning')); else if (maybeWall(x)) d.append(el('p',T('Büyük olasılıkla bot koruması var, elle geçmelisin.'),'warning')); a.append(button(T('Ayrıntı'), () => select(x))); if (isWeb(x.url)) a.append(button(x.status === 'blocked' || maybeWall(x) ? T('Sayfayı aç ve elle geç') : T('Sayfayı programda aç'), () => openInside(x.url, x.site, warn))); d.append(a); loose.append(d); }
  if (!rep.length) loose.append(el('p',T('Kayıt aranan site yok.'))); loose.append(el('p',T(MAP_NOTE),'help'));
  return out;
}

/* ---- Bulgu inceleme ---- */
const norm = v => v.trim().toLocaleLowerCase('tr').replace(/\s+/g,' '), COMPARE = /name|bio|about|desc|headline|location|city|country|company|website|link|mail|phone|birth|avatar|image/i;
function buildShared() { shared = new Map(); for (const r of rows) if (isHit(r)) for (const [k,v] of Object.entries(r.fields)) { const n = norm(v); if (COMPARE.test(k) && n.length > 3 && n !== norm(query) && n !== norm(r.query || '') && !/^(page_|similar_image)/.test(k) && !/^(true|false|null)$/.test(n)) (shared.get(n) || shared.set(n,new Set()).get(n)).add(r); } }
const isWeb = u => u && /^https?:/i.test(u);
function showArchive(r) {
  const box = $('archive'), a = r.archive; if (!box) return; box.replaceChildren(); if (!a) return;
  if (a.wait) { box.append(el('p',T('İnternet arşivinde aranıyor, yarım dakika sürebilir.'),'help')); return; }
  if (a.error) { box.append(el('p',TX(a.error),'warning')); return; }
  const warn = el('p',null,'warning'), acts = el('div',null,'actions'), page = button(T('Arşivin takvimini aç'), () => openInside('https://web.archive.org/web/*/'+r.url, T`${r.site}, arşiv`, warn)); warn.hidden = true;
  if (!a.count) { acts.append(page); box.append(el('p',a.partial ? T('Kayıt görünmedi, ama arşiv şu an sınırlı yanıt veriyor. Kesin sonuç için takvimi aç.') : T('Arşivde bu adresin kaydı yok.'),'help'), acts, warn); return; }
  acts.append(...a.links.map(([t,u]) => button(TX(t), () => openInside(u, T`${r.site}, arşiv ${TX(t)}`, warn))), page);
  box.append(el('p',T`${a.partial ? T('Arşivin tam listesi şu an kapalı, bulunan örnek kayıtlar gösteriliyor.') : T`Arşivde ${num(a.count)} ay için kayıt var.`} İlki ${a.first}, sonuncusu ${a.last}. Yıla tıklayıp eski halini gör; hesap o tarihte başka birine ait olabilir.`,'help'), acts, warn);
}
async function openInside(url, title, note) { const old = $('pageNote'); if (old) old.hidden = true; const res = await api().preview(url, title); if (res.error && note) { note.textContent = TX(res.error); note.hidden = false; } }
function select(r) {
  selected = r; const box = $('detail'); box.hidden = !r; $('map').hidden = !!r; box.replaceChildren(); box.scrollTop = 0;
  if (r) {
    const head = el('div',null,'head'), nav = el('nav'), at = shown.indexOf(r), go = d => { const next = shown[at+d]; if (next) { select(next); const l = $('list'), y = (at+d)*ROW; if (y < l.scrollTop || y > l.scrollTop+l.clientHeight-ROW) l.scrollTop = y-ROW*2; } };
    const prev = button(T('Önceki'), () => go(-1), 'quiet'), next = button(T('Sonraki'), () => go(1), 'quiet'); prev.disabled = at < 1; next.disabled = at < 0 || at >= shown.length-1;
    nav.append(prev, next, button(T('Haritaya dön'), () => select(null), 'quiet')); head.append(el('h2',siteName(r)), el('span',label(r),'tag'), nav); box.append(head);
    const what = el('section'), warn = el('p',null,'warning'); warn.hidden = true; what.append(el('p', r.src === 'osm' && isHit(r) ? T('Bu numara OpenStreetMap\'te herkese açık bir yerin numarası olarak kayıtlı. Kayıt eski olabilir.') : r.src === 'web-page' ? T('Bu numara açtığın sayfada yayımlanmış. Adın numaraya ait olduğunu sayfadan doğrula.') : isListing(r) && r.status === 'not_found' ? T('OpenStreetMap işletme kayıtlarında bu numara yok.') : T(EXPLAIN[r.label]) || (isHit(r) ? T(EXPLAIN.Found) : r.explain))); if (r.err) what.append(el('p', T`Neden: ${easyError(r.err).replace(/\.+$/,'')}.`,'help'));
    if (isWeb(r.url)) { const acts = el('div',null,'actions'), past = button(T('Arşivde ara'), async () => { past.disabled = true; r.archive = {wait:true}; showArchive(r); if (!await api().archive(r.i)) { r.archive = {error:T('Arşiv araması için taramanın bitmesi gerekiyor.')}; showArchive(r); } past.disabled = false; }), copy = button(T('Adresi kopyala'), async () => { try { await navigator.clipboard.writeText(r.url); copy.textContent = T('Kopyalandı'); } catch { copy.textContent = T('Adresi aşağıdan seç'); } });
      acts.append(button(T('Sayfayı programda aç'), () => openInside(r.url, r.site, warn), 'primary'), button(T('Tarayıcıda aç'), () => api().open_url(r.url)), copy); if (r.i != null && !running) acts.append(past); const channel = isHit(r) && /^https?:\/\/(?:t|telegram)\.me\/(?:s\/)?([a-z]\w{3,31})\/?$/i.exec(r.url); if (channel) acts.append(button(T('Bu kanalda ara'), () => openTelegram('@'+channel[1]))); what.append(el('p',r.url,'url'), acts, warn); const old = el('div'); old.id = 'archive'; what.append(old); }
    if (r.status === 'blocked' || maybeWall(r)) { const b = el('div',null,'bot'); b.append(el('p',T(r.status === 'blocked' ? BOT_TEXT : WALL_TEXT))); if (isWeb(r.url)) { const a = el('div',null,'actions'); a.append(button(T('Sayfayı aç ve elle geç'), () => openInside(r.url, r.site, warn))); b.append(a); } what.append(b); }
    if (!r.info && r.cat === 'reputation') what.append(el('p',T(MAP_NOTE),'help'));
    box.append(what); showArchive(r);
    if (isCard(r)) box.append(...numberCard(r));
    box.append(...insightCards(r));
    const twins = r.fields.similar_image_on, former = r.fields.former_names, facts = Object.entries(r.fields).filter(([k]) => !['similar_image_on','saved_evidence','former_names','mutual_links','linked_from','conflict_note','date_note'].includes(k));
    if (twins) { const s = el('section',null,'same'); s.append(el('h3',T`Aynı profil görseli: ${twins.replaceAll('\n',', ')}`), el('p',T('Görseller neredeyse aynı. Bu güçlü bir ipucudur, ama fotoğraf kopyalanmış veya bir marka logosu olabilir.'),'help')); box.append(s); }
    if (former) { const s = el('section'), ol = el('ul'); for (const n of former.split('\n')) ol.append(el('li',n)); s.append(el('h3',T('Önceki adları')), ol, el('p',T('Sitenin kendi kaydından, en yenisi üstte. Tarih varsa adın kullanılmaya başlandığı gündür. Bunlar ipucudur: eski ad bugün başka birine ait olabilir.')+(/steam/i.test(r.url) ? T(' Steam\'de bunlar görünen adlardır, başkaları da aynı adı kullanabilir.') : ''),'help')); box.append(s); }
    if (facts.length && !isCard(r)) { const s = el('section'), dl = el('dl'); for (const [k,v] of facts) dl.append(el('dt', T(FIELD_NAMES[k.toLowerCase()]) || k.replaceAll('_',' ')), el('dd', v === 'true' ? T('Evet') : v === 'false' ? T('Hayır') : v.length > 90 && !/\s/.test(v) ? v.slice(0,87)+'…' : /_note$/.test(k) ? TX(v) : v)); s.append(el('h3',T('Sitenin verdiği bilgiler')), dl); box.append(s); }
    if (isHit(r)) {
      const same = facts.flatMap(([k,v]) => { const o = [...(shared.get(norm(v)) || [])].filter(x => x !== r); return o.length ? [[k,v,o]] : []; });
      if (same.length) { const s = el('section'), dl = el('dl'); for (const [k,v,o] of same) dl.append(el('dt', T(FIELD_NAMES[k.toLowerCase()]) || k.replaceAll('_',' ')), el('dd', `${v.slice(0,90)}\n${o.slice(0,8).map(x => x.site).join(', ')}`)); s.append(el('h3',T('Aynı bilgi başka sitelerde de var')), el('p',T('Farklı sitelerde tekrarlanan bilgi, hesapların aynı kişiye ait olma olasılığını artırır.'),'help'), dl); box.append(s); }
      const rare = lastSearch?.kind === 'username' ? rarityOf(r.query || query) : null; if (rare && rare.level < 2) box.append(el('p',rareText(rare),'help'));
      const check = el('section'), ol = el('ol'); for (const t of isListing(r) ? [T('Sayfa güncel mi, numara hâlâ orada mı?'),T('Ad gerçekten bu numaraya mı ait, yoksa sayfada yan yana mı duruyor?'),T('İkinci bir bağımsız kaynak aynı bilgiyi veriyor mu?')] : [T('Sayfa gerçekten bir profil mi, yoksa giriş ya da hata ekranı mı?'),T('Fotoğraf, ad veya biyografi bildiğin kişiyle uyuşuyor mu?'),T('Konum, dil, bağlantılar ve açılış tarihi mantıklı mı?')]) ol.append(el('li',t)); check.append(el('h3',T('Kendin doğrula')), ol); box.append(check);
    }
    const v = el('section',null,'verdict'), acts = el('div',null,'actions'), note = el('textarea'), saved = el('p',T('Kararın ve notun kaydedeceğin rapora eklenir.'),'help'); note.value = r.note || ''; note.placeholder = T('Notun, örneğin: profil fotoğrafı aynı'); note.setAttribute('aria-label',T('İnceleme notu'));
    if (running || r.i == null) v.append(el('h3',T('Kararın')), el('p',T('Tarama bitince bu bulgu için karar verebilirsin.'),'help'));
    else { const store = async () => { r.note = note.value; const ok = await api().review(r.i, r.decision || 'unreviewed', r.note); saved.textContent = ok ? T('Karar kaydedildi, rapora eklenecek.') : T('Kaydedilemedi. Taramayı yeniden başlatman gerekebilir.'); counts(); paint(); };
      const opts = [['relevant',T('Eşleşiyor')],['unrelated',T('İlgisiz')],['unreviewed',T('Emin değilim')]].map(([k,t]) => { const b = button(t, () => { r.decision = k; opts.forEach(o => o.setAttribute('aria-pressed', o === b)); store(); }); b.setAttribute('aria-pressed', r.decision === k); return b; });
      note.oninput = () => { r.note = note.value; clearTimeout(noteTimer); noteTimer = setTimeout(store, 600); }; acts.append(...opts); v.append(el('h3',T('Kararın: aradığın kişi veya hesap mı?')), acts, note, saved); }
    if (!isCard(r)) box.append(v);
    if (isWeb(r.url) && !running && r.i != null) box.append(evidenceCard(r));
    const tech = el('details'), dl = el('dl'); for (const [k,x] of [[T('Motorun açıklaması'),r.explain],[T('Güven puanı'),r.conf == null ? '' : '%'+Math.round(r.conf*100)],[T('Hata'),r.err],[T('Kaynak'),r.src],[T('Aranan'),r.query]]) if (x) dl.append(el('dt',k), el('dd',x)); tech.append(el('summary',T('Teknik ayrıntılar')), dl); box.append(tech);
  }
  paint(); redraw();
}
function counts() {
  const c = {}; let review = 0, decided = 0, done = 0, hit = 0;
  for (const r of rows) if (!r.info) { done++; c[r.status] = (c[r.status]||0)+1; if (r.status === 'found') { hit++; if (r.label === 'Needs review') review++; if (r.decision && r.decision !== 'unreviewed') decided++; } }
  const items = [[T('Bulundu'),hit-review,'hit'],[T('İncele'),review,'hit'],[T('Eşleşme yok'),c.not_found||0],[T('Yanıt alınamadı'),(c.blocked||0)+(c.rate_limited||0)+(c.error||0)+(c.unknown||0)]]; if (hit && !running) items.push([T('Karar verilen'),`${decided} / ${hit}`]);
  $('counts').replaceChildren(...(done ? items : []).map(([k,v,cls]) => { const d = el('div',null,cls); d.append(el('dt',k), el('dd',typeof v === 'number' ? num(v) : v)); return d; })); return done;
}
function showLinks(s) {
  const box = $('links'); box.replaceChildren(); const names = s.names?.length ? s.names : [s.query], groups = s.platforms.slice(0,6).flatMap(([id,name]) => names.map(q => [names.length > 1 ? `${name}: ${q}` : name, manualLinks(id,s.kind,q)])).slice(0,12).filter(g => g[1].length); box.hidden = !groups.length; if (!groups.length) return;
  const warn = el('p',null,'warning'); warn.hidden = true; box.append(el('h3',T('Elle bakabileceğin bağlantılar')), el('p',T('Program bunları taramadı. Tıkladığın sayfa programın içinde açılır, bazıları giriş isteyebilir veya boş çıkabilir.'),'help'), warn);
  for (const [name,links] of groups) { const d = el('div'); d.append(el('b',name), ...links.map(([t,u]) => { const b = button(T(t), () => openInside(u, name+', '+T(t), warn)); b.title = u; return b; })); box.append(d); }
}
function setRunning(on, keep) { running = on; if (on && !keep) insight = null; showInsight(); $('pause').hidden = $('stop').hidden = !on; if (!keep) $('stop').disabled = false; $('export').disabled = on || !rows.length; showCase(); $('back').textContent = on ? T('Taramayı bırak') : T('Yeni arama'); if (!on) { paused = false; $('pause').textContent = T('Duraklat'); } }
function log(text, cls) { logs.push([text,cls]); if (logs.length > 400) logs.splice(0, logs.length-400); }
function paintLog() { const box = $('log'), end = box.scrollHeight-box.scrollTop-box.clientHeight < 40; box.replaceChildren(...logs.map(([t,c]) => el('div',t,c))); if (end) box.scrollTop = box.scrollHeight; }

function handle(ev) {
  switch (ev.t) {
    case 'started': say(() => T('Tarama hazırlanıyor.')); break;
    case 'total': total += ev.n; break;
    case 'row': rows.push(ev); if (!handle.final) log(`${label(ev).padEnd(14)} ${ev.site}${ev.err ? '  '+easyError(ev.err) : ''}`, isHit(ev) ? 'found' : ''); break;
    case 'log': log('» '+TX(ev.text), ev.warn ? 'warn' : ''); break;
    case 'insight': insight = ev.data; showInsight(); if (selected && !running && document.activeElement?.tagName !== 'TEXTAREA' && $('detail').scrollTop === 0) select(selected); break;
    case 'reset': rows = []; handle.final = true; select(null); break;
    case 'deep_step': deepening = true; say(() => T`Bulunan profiller okunuyor, ${num(ev.done)} / ${num(ev.total)}.`); $('pause').hidden = true; break;
    case 'deep': deepInfo = ev.found > ev.total ? T` En güçlü ${num(ev.total)} bulgunun profili ayrıntılı okundu.` : ''; if (ev.total) log(T`» ${ev.read} / ${ev.total} profil okundu, ${ev.added} ek bilgi, ${ev.pairs} görsel eşleşmesi`); break;
    case 'step': deepening = true; say(() => TX(ev.text)); $('pause').hidden = true; break;
    case 'preview': $('botNotice').hidden = !ev.bot; if (ev.bot) $('botNotice').textContent = T('Açılan sayfada bot koruması var. Program bunu aşmaz: inceleme penceresinde doğrulamayı elle geçmelisin, sonra sayfa kendiliğinden devam eder.'); break;
    case 'page': if (ev.error) { const n = $('pageNote'); if (n) { n.textContent = TX(ev.error); n.hidden = false; } } else { buildShared(); const r = rows.find(x => x.i === ev.i); if (r) select(r); } break;
    case 'case_saved': caseWaiting = false; currentCase = ev.case; $('caseName').close(); showCase(); caseSaved?.(); caseSaved = null; break;
    case 'case_failed': caseWaiting = false; if ($('caseName').open) $('caseError').textContent = TX(ev.text); else $('caseState').textContent = TX(ev.text); break;
    case 'evidence': { const r = rows.find(x => x.i === ev.i); if (r) { r.evidence = ev.evidence; r.keep = null; if (r === selected) select(r); } break; }
    case 'evidence_failed': { const r = rows.find(x => x.i === ev.i); if (r) keepState(r, T`Kanıt saklanamadı. ${TX(ev.text)}`, true); break; }
    case 'closing': $('closeBox').showModal(); break;
    case 'archive': { const r = rows.find(x => x.i === ev.i); if (r) { r.archive = ev; if (r === selected) showArchive(r); } break; }
    case 'done': { deepening = false; total = 0; setRunning(false); buildShared(); const n = rows.filter(isHit).length;
      say(() => (ev.stopped ? T('Tarama durduruldu.') : T('Tarama bitti.'))+' '+(n ? T`${num(n)} bulgu var. Soldan birini seçip incele.`+deepInfo : T('Bulgu çıkmadı.'))); if (ev.case) { currentCase = ev.case; showCase(); say(() => T`Vaka açıldı: ${ev.case.name}. ${num(n)} bulgu, ${num(ev.case.decided)} karar, ${num(ev.case.evidence)} kanıt.`+(ev.broken ? T` DİKKAT: ${ev.broken} kanıt dosyası sonradan değişmiş veya silinmiş.` : '')); } const card = rows.find(isCard), walls = rows.filter(r => r.status === 'blocked' || maybeWall(r)).length;
      if (walls) { const before = stateText; say(() => before()+T` ${num(walls)} site bot koruması nedeniyle yanıt vermedi. Bakmak istersen "Sonuçsuz" sekmesinden açıp elle geçmelisin.`); }
      if (card) { refilter(); select(card); } else if (!n && tab === 'found' && rows.some(r => PROBLEM.has(r.status))) setTab('problem'); break; }
    case 'failed': case 'engine_failed': setRunning(false); $('export').disabled = true; say(() => T`Tarama tamamlanamadı. ${TX(ev.text)}`); log(TX(ev.text),'warn'); refreshInfo(); break;
    case 'exported': $('saved').textContent = T`Kaydedildi: ${ev.path}`+(ev.missing ? T`. PDF yazı tipinde olmayan ${ev.missing} farklı karakter □ olarak yazıldı, özgün hali HTML raporundadır.` : ''); break;
    case 'export_failed': $('saved').textContent = T`Kaydedilemedi: ${TX(ev.text)}`; break;
  }
}
/* ---- Karşılaştırma: worker'daki insight.py sonucunu gösterir ---- */
let insight = null;
const rowOf = i => rows.find(r => r.i === i), who = i => { const r = rowOf(i); return r ? siteName(r)+(r.query && r.query !== query ? ', '+r.query : '') : ''; };
const goTo = i => button(who(i), () => { $('insightBox').close(); const r = rowOf(i); if (r) select(r); }, 'quiet');
const FIELD_TITLE = {name:'Ad', location:'Konum'}, EVENT = {created:'Hesap açılışı', seen:'Son etkinlik', breach:'Sızıntı'};
const PAIR = {mutual:['Birbirine bağlantı veren profiller','İki hesap da diğerini kendi sayfasında göstermiş. Bu güçlü bir ipucudur, ama kimin kullandığını kanıtlamaz.'], image:['Aynı profil görseli','Görseller neredeyse aynı. Fotoğraf kopyalanmış veya bir logo olabilir.'], claim:['Tek yönlü bağlantı','Bir profil diğerine bağlantı vermiş, karşılığı görülmedi. Herkes herkese bağlantı verebilir. Karşılığın görülmemesi de aleyhte kanıt değildir.']};
function leadButtons(l, warn) { const a = el('div',null,'actions'); a.append(button(T('Sayfayı aç'), () => openInside(l.url, l.host, warn))); if (l.handle && !running) a.append(button(T`"${l.handle}" adını ara`, () => { $('insightBox').close(); document.querySelector('input[name=kind][value=username]').checked = true; $('query').value = l.handle; view('home'); $('query').focus(); })); return a; }
function insightCards(r) {
  if (!insight || r.i == null) return []; const out = [];
  for (const [kind,title] of [['mutual',T('Karşılıklı bağlantı')],['claim',T('Tek yönlü bağlantı')]]) { const ps = insight.pairs.filter(p => p.kind === kind && (p.a === r.i || p.b === r.i)); if (!ps.length) continue;
    const s = el('section',null,kind === 'mutual' ? 'same' : null), a = el('div',null,'actions'); a.append(...ps.slice(0,12).map(p => goTo(p.a === r.i ? p.b : p.a))); s.append(el('h3',title), el('p',T(PAIR[kind][1]),'help'), a); out.push(s); }
  const odd = insight.conflicts.filter(c => c.a === r.i || c.b === r.i), dates = insight.flags.filter(f => f.i.includes(r.i));
  if (odd.length || dates.length) { const s = el('section',null,'bot'); s.append(el('h3',T('Uyuşmayan bilgi')), ...odd.map(c => el('p',T(FIELD_TITLE[c.field])+': '+who(c.a)+' "'+c.left+'", '+who(c.b)+' "'+c.right+'"')), ...dates.map(f => el('p',TX(f.text)))); out.push(s); }
  return out;
}
function showInsight() {
  const b = $('insightOpen'), d = insight, n = d ? d.pairs.length+d.leads.length+d.conflicts.length+d.flags.length : 0; b.hidden = running || !d || !(n || d.events.length); b.textContent = n ? T`Karşılaştırma (${num(n)})` : T('Karşılaştırma'); if (!d) return;
  const box = $('insightList'), warn = $('insightNote'), part = (title, help, items) => { if (!items.length) return; box.append(el('h3',title), el('p',help,'help'), ...items); }; warn.hidden = true; box.replaceChildren();
  const line = (...nodes) => { const e = el('div',null,'entry'); e.append(...nodes); return e; }, both = p => { const a = el('div',null,'actions'); a.append(goTo(p.a), el('span',p.kind === 'claim' ? '→' : '↔'), goTo(p.b)); return line(a); };
  for (const kind of ['mutual','image','claim']) part(...PAIR[kind].map(x => T(x)), d.pairs.filter(p => p.kind === kind).map(both));
  part(T('Uyuşmayan bilgiler'),T('Birbirine bağlanan veya "Eşleşiyor" dediğin hesaplar farklı bilgi veriyor. Hesaplar farklı kişilere ait olabilir ya da bilgi eskimiştir.'), d.conflicts.map(c => { const a = el('div',null,'actions'); a.append(goTo(c.a), goTo(c.b)); return line(el('b',T(FIELD_TITLE[c.field])+(c.severity === 'major' ? T(', hiç benzemiyor') : '')), el('p',`${c.left}  |  ${c.right}`), a); }));
  part(T('Yeni ipuçları'),T('Bulunan profillerin bağlantı verdiği, bu aramada bulunmayan adresler. Program bunları denetlemedi.'), d.leads.map(l => line(el('b',l.url), el('p',T`Bağlantıyı veren: ${l.from.map(who).join(', ')}`,'help'), leadButtons(l, warn))));
  part(T('Tarihlerde tutarsızlık'),T('Kaynaklar yanılmış veya hesap yeniden açılmış olabilir.'), d.flags.map(f => { const a = el('div',null,'actions'); a.append(...f.i.map(i => goTo(i))); return line(el('p',TX(f.text)), a); }));
  part(T('Zaman çizelgesi'),T('Sitelerin verdiği tarihler, eskiden yeniye. Tarih vermeyen siteler burada görünmez.'), d.events.map(e => { const p = el('p'); p.append(el('b',e.date), ' '+T(EVENT[e.kind])+': '+e.subject); return line(p); }));
  if (!box.children.length) box.append(el('p',T('Karşılaştırılacak ortak bilgi çıkmadı.'),'help'));
}
$('insightOpen').onclick = () => { showInsight(); $('insightBox').showModal(); };

/* ---- IP ve alan adı ---- */
let net = null;
let ipList = null;
/* Sonucu çizer; adresin kaydına bakıldıktan sonra metinden çıkan listeye dönülebilir. */
function netShow(res) {
  res = netLocal(res); net = res; const local = res.kind === 'mail' || res.kind === 'text', warn = el('p',null,'warning'); warn.hidden = true; $('netCopy').hidden = false; $('netCopy').textContent = T('Sonucu kopyala'); $('netList').replaceChildren(warn);
  const a = el('div',null,'actions'); if (local) ipList = res; else if (ipList) a.append(button(T('Bulunan adreslere dön'), () => { if (!netSearch.busy && ipList) netShow(ipList); }));
  a.append(...res.ips.map(ip => button(T`${ip} kaydına bak`, () => netSearch(ip))), ...($('netTor').checked ? [] : res.links.map(([t,u]) => button(T`${t} sayfasını aç`, () => openInside(u, t, warn)))));
  if (local) { $('netNote').textContent = res.title+': '+(res.ips.length ? T('kaydına bakmak için bir adres seç.') : T('internete açık adres bulunamadı.')); $('netList').append(a); }
  for (const s of res.sections) { const e = el('section',null,'entry'); e.append(el('h3',s.title)); if (s.error) e.append(el('p',s.error,'warning')); if (s.rows?.length) { const dl = el('dl'); for (const [k,v] of s.rows) dl.append(el('dt',k), el('dd',v)); e.append(dl); } if (s.list) e.append(el('pre',s.list.join('\n'))); if (s.note) e.append(el('p',s.note,'help')); $('netList').append(e); }
  if (!local) $('netList').append(a); if (local || ipList) $('netNote').scrollIntoView({block:'start'});
}
async function netSearch(text) {
  if (netSearch.busy) return; netSearch.busy = true; if (text) $('netQuery').value = text; $('netGo').disabled = $('ipFind').disabled = true; $('netCopy').hidden = true; $('netList').replaceChildren(); $('netNote').textContent = T('Kayıtlara bakılıyor, yarım dakika sürebilir.');
  try { const res = await api().network($('netQuery').value, $('netTor').checked); if (res.error) { $('netNote').textContent = TX(res.error); return; }
    const bad = res.sections.filter(s => s.error).length; $('netNote').textContent = TX(res.title)+': '+(bad ? T`${res.sections.length-bad} kaynak yanıt verdi, ${bad} kaynak vermedi.` : T`${res.sections.length} kaynak yanıt verdi.`); netShow(res);
  } catch (e) { console.error(e); $('netNote').textContent = T('Sorgu tamamlanamadı. Yeniden dene.'); } finally { netSearch.busy = false; $('netGo').disabled = $('ipFind').disabled = false; }
}
$('ipFind').onclick = async () => {
  if (netSearch.busy) return; netSearch.busy = true; $('netGo').disabled = $('ipFind').disabled = true; $('netCopy').hidden = true; $('netList').replaceChildren(); $('netNote').textContent = T('Metin okunuyor.');
  try { const res = await api().ip_text($('ipPaste').value); if (res.error) { ipList = null; $('netNote').textContent = TX(res.error); } else netShow(res); }
  catch (e) { console.error(e); $('netNote').textContent = T('Metin okunamadı. Yeniden dene.'); } finally { netSearch.busy = false; $('netGo').disabled = $('ipFind').disabled = false; }
};
$('ipClear').onclick = () => { if (netSearch.busy) return; $('ipPaste').value = ''; ipList = net = null; $('netList').replaceChildren(); $('netNote').textContent = ''; $('netCopy').hidden = true; $('ipPaste').focus(); };
$('netForm').onsubmit = e => { e.preventDefault(); netSearch(); };
$('netOpen').onclick = () => { $('netTor').checked = $('tor').checked; $('netBox').showModal(); $('netQuery').focus(); };
$('netCopy').onclick = async () => { const text = [net.title, ...net.sections.flatMap(s => ['', s.title, ...(s.error ? [s.error] : []), ...(s.rows || []).map(r => r.join(': ')), ...(s.list || []), ...(s.note ? [s.note] : [])])].join('\n'); try { await navigator.clipboard.writeText(text); $('netCopy').textContent = T('Kopyalandı'); } catch { $('netCopy').textContent = T('Kopyalanamadı'); } };

/* ---- Vaka ve kanıt ---- */
let currentCase = null, caseSaved = null, caseWaiting = false;
const when = t => { const d = new Date(t); return isNaN(d) ? '' : d.toLocaleString(LOCALE(),{dateStyle:'short',timeStyle:'short'}); };
function showCase() {
  const ready = !running && rows.some(r => r.i != null); $('saveCase').disabled = !ready; $('saveCase').textContent = currentCase ? T('Vaka adını değiştir') : T('Vakayı kaydet'); $('saveCase').className = currentCase ? '' : 'primary';
  $('caseState').textContent = currentCase ? T`"${currentCase.name}" kayıtlı. Değişiklikler kendiliğinden saklanır.` : T('Kaydetmezsen program kapanınca sonuçlar silinir.');
  api().set_unsaved(ready && !currentCase && rows.some(r => isHit(r) || r.decision));
}
function askCase(why, then) { caseSaved = then || null; caseWaiting = false; $('caseWhy').textContent = why || ''; $('caseError').textContent = ''; $('caseTitle').value = currentCase?.name || `${query} ${new Date().toLocaleDateString(LOCALE())}`; $('caseName').showModal(); $('caseTitle').select(); }
$('saveCase').onclick = () => askCase();
$('caseForm').onsubmit = async e => { e.preventDefault(); if (caseWaiting) return; caseWaiting = true; $('caseError').textContent = ''; const res = await api().save_case(currentCase?.id || '', $('caseTitle').value); if (res.error) { caseWaiting = false; $('caseError').textContent = TX(res.error); } };
$('closeSave').onclick = () => { $('closeBox').close(); askCase(T('Kaydedilince program kapanacak.'), () => api().close_program()); };
$('closeAnyway').onclick = () => api().close_program();
async function drawCases(note) {
  const list = await api().cases(); $('casesNote').textContent = note || (list.length ? T('Kayıtlar yalnızca bu bilgisayarda durur.') : T('Henüz kayıtlı vaka yok. Bir tarama bitince "Vakayı kaydet" düğmesine bas.'));
  $('caseList').replaceChildren(...list.map(c => { const d = el('div',null,'entry'), a = el('div',null,'actions'), here = currentCase?.id === c.id;
    const del = button(T('Sil'), () => { a.replaceChildren(el('span',T('Sonuçlar ve kanıtlar kalıcı olarak silinir.'),'warning'), button(T('Kalıcı olarak sil'), async () => { const res = await api().delete_case(c.id); drawCases(TX(res.error) || T('Vaka silindi.')); }), button(T('Vazgeç'), () => drawCases())); });
    a.append(button(here ? T('Şu an açık') : T('Vakayı aç'), () => openCase(c), 'primary'), del); a.firstChild.disabled = here || running; del.disabled = here; if (here) del.title = T('Açık vaka silinemez');
    d.append(el('b',c.name), el('p',T`${T(KIND[c.kind]?.[0]) || ''}: ${c.query}. ${num(c.hits)} bulgu, ${num(c.decided)} karar, ${num(c.evidence)} kanıt. Son değişiklik ${when(c.updated)}`,'help'), a); return d; }));
}
async function openCase(c) {
  if (!currentCase && !running && rows.some(r => r.i != null && isHit(r)) && openCase.warned !== c.id) { openCase.warned = c.id; $('casesNote').textContent = T('Ekrandaki sonuçlar kaydedilmedi ve silinecek. Yine de açmak için "Vakayı aç"a yeniden bas.'); return; }
  openCase.warned = null; const res = await api().open_case(c.id); if (res.error) { $('casesNote').textContent = TX(res.error); return; }
  $('casesBox').close(); currentCase = null; query = c.query; lastSearch = {kind:c.kind, query:c.query, platforms:[]}; deepInfo = ''; deepening = false; rows = []; logs = []; total = 0; handle.final = true; $('saved').textContent = ''; $('botNotice').hidden = true; $('filter').value = '';
  setTab('found'); select(null); counts(); showLinks(lastSearch); view('scan'); setRunning(true); $('pause').hidden = $('stop').hidden = true; say(() => T('Vaka açılıyor.'));
}
$('casesOpen').onclick = () => { openCase.warned = null; drawCases(); $('casesBox').showModal(); };
function keepState(r, text, bad) { r.keep = text && {text, bad}; const n = $('keepNote'); if (n && r === selected) { n.textContent = text || ''; n.className = bad ? 'warning' : 'help'; } }
async function keepEvidence(r) {
  if (!currentCase) { askCase(T('Kanıt bir vakanın içinde saklanır. Önce vakayı kaydet, sonra sayfa alınacak.'), () => keepEvidence(r)); return; }
  if (r.keeping) return; r.keeping = true; keepState(r, T('Sayfa açılıyor ve saklanıyor. İnceleme penceresini kapatma.'));
  try { const res = await api().keep_evidence(r.i, r.url, r.site); if (res.error) keepState(r, TX(res.error), true); } finally { r.keeping = false; }
}
function evidenceCard(r) {
  const s = el('section'), acts = el('div',null,'actions'), note = el('p',r.keep?.text || '',r.keep?.bad ? 'warning' : 'help'); note.id = 'keepNote'; note.setAttribute('role','status');
  acts.append(button(T('Kanıt sakla'), () => keepEvidence(r))); s.append(el('h3',T('Kanıt')), el('p',T('Sayfanın şu anki kopyasını, görünen bölümünün görüntüsünü ve özet kodunu vakaya ekler. Sayfa sonradan silinse bile sende kalır.'),'help'), acts, note);
  for (const e of [...(r.evidence || [])].reverse()) { const d = el('div',null,'entry'), a = el('div',null,'actions'), warn = el('p',null,'warning'), open = async shot => { const res = await api().open_evidence(currentCase.id, e.n, shot); warn.hidden = !res.error; warn.textContent = TX(res.error) || ''; }; warn.hidden = true;
    if (e.sha256['ekran.png']) a.append(button(T('Görüntüyü aç'), () => open(true))); a.append(button(T('Kanıt klasörünü aç'), () => open(false)));
    d.append(el('b',when(e.captured_at)), el('p',e.title || e.url), ...(e.url !== e.requested ? [el('p',T`Saklanan adres: ${e.url}`,'url')] : []), ...(e.intact === false ? [el('p',T('Bu kanıtın dosyaları saklandıktan sonra değişmiş veya silinmiş.'),'warning')] : []), a, warn); s.append(d); }
  return s;
}

/* ---- Telegram kanalı ---- */
let tg = null;
async function tgSearch(more) {
  if (tgSearch.busy) return; tgSearch.busy = true; $('tgGo').disabled = $('tgMore').disabled = true; $('tgNote').textContent = T('Kanal aranıyor.');
  if (!more) { tg = {channel:$('tgChannel').value, words:$('tgWords').value, tor:$('tgTor').checked, messages:new Map(), before:null}; $('tgList').replaceChildren(); $('tgMore').hidden = true; }
  try { const res = await api().telegram(tg.channel, tg.words, tg.before, tg.tor); if (res.error) { $('tgNote').textContent = TX(res.error); return; }
    const fresh = res.messages.filter(m => !tg.messages.has(m.id)), warn = el('p',null,'warning'); warn.hidden = true; for (const m of fresh) tg.messages.set(m.id, m);
    $('tgList').append(warn, ...fresh.map(m => { const d = el('div',null,'entry'), a = el('div',null,'actions'), copy = button(T('Bağlantıyı kopyala'), async () => { try { await navigator.clipboard.writeText(m.url); copy.textContent = T('Kopyalandı'); } catch { copy.textContent = m.url; } });
      if (!tg.tor) a.append(button(T('Gönderiyi aç'), () => openInside(m.url, res.title, warn))); a.append(copy); d.append(el('small',m.date+' UTC'+(m.views ? T`, ${m.views} görüntülenme` : '')), el('p',m.text || T('Metin yok, yalnızca medya.')), a); return d; }));
    tg.before = res.before; $('tgMore').hidden = !res.before; const n = tg.messages.size; $('tgNote').textContent = n ? (res.before ? T`${res.title}: ${num(n)} gönderi bulundu, daha eskileri de var.` : T`${res.title}: ${num(n)} gönderi bulundu.`) : T`${res.title} kanalında bu arama için gönderi yok.`;
  } catch (e) { console.error(e); $('tgNote').textContent = T('Arama tamamlanamadı. Yeniden dene.'); } finally { tgSearch.busy = false; $('tgGo').disabled = $('tgMore').disabled = false; }
}
$('tgForm').onsubmit = e => { e.preventDefault(); tgSearch(false); }; $('tgMore').onclick = () => tgSearch(true);
function openTelegram(channel) { if (channel) $('tgChannel').value = channel; $('tgTor').checked = $('tor').checked; $('tgBox').showModal(); $(channel ? 'tgWords' : 'tgChannel').focus(); }
$('tgOpen').onclick = () => openTelegram();

document.addEventListener('click', e => { if (!$('engineMenu').contains(e.target)) $('engineMenu').open = false; });
async function refreshInfo() {
  const i = await api().info(); $('engine').textContent = T`Motor ${i.engine}`; $('auto').checked = i.auto; $('rollback').hidden = !i.previous; $('rollback').textContent = i.previous ? T`${i.previous} sürümüne dön` : '';
  if (i.engine !== engine) { engine = i.engine; loadCatalog(); } return i;
}
async function poll() {
  try {
    const p = await api().poll();
    if (p.events.length) { p.events.forEach(handle); const done = counts(); if (running && !paused && !deepening && total) say(() => T`${num(Math.min(done,total))} / ${num(total)} kontrol tamamlandı.`); refilter(); redraw(); if (tab === 'log') paintLog(); }
    const key = p.update.state+p.update.text;
    if (key !== updateKey) { updateKey = key; const u = $('update'); u.textContent = u.title = TX(p.update.text); u.dataset.state = p.update.state; $('install').hidden = p.update.state !== 'available'; $('check').disabled = ['checking','installing'].includes(p.update.state); refreshInfo(); }
  } catch (e) { console.error(e); }
  setTimeout(poll, 200);
}
$('home').addEventListener('submit', async e => {
  e.preventDefault(); if (running || $('start').disabled) return;
  const p = plan(), value = $('query').value.trim(); query = value; lastSearch = {kind:p.kind, query:value, names:namesToScan(), platforms:p.scope === 'platform' ? [...chosen.values()] : []};
  deepInfo = ''; deepening = false; rows = []; logs = []; total = 0; handle.final = false; $('saved').textContent = ''; $('botNotice').hidden = true; $('filter').value = ''; setTab('found'); select(null); counts(); showLinks(lastSearch); view('scan');
  currentCase = null; insight = null; showCase();
  if (!p.n) { await api().stop(); setRunning(false); say(() => T('Bu platform için otomatik kontrol yok. Aşağıdaki bağlantıları elle aç.')); refilter(); return; }
  setRunning(true); say(() => T('Motor hazırlanıyor.')); refilter();
  const res = await api().start({query:value, queries:lastSearch.names, kind:p.kind, platforms:lastSearch.platforms.map(x => x[0]), category:p.scope === 'category' ? p.cat : null, fast:p.scope !== 'platform' && p.all > 300 && picked('depth') === 'fast', wide:p.scope !== 'platform' && picked('depth') === 'wide', deep:p.kind === 'username' && $('deep').checked, concurrency:+$('pace').value, recursive:$('recursive').checked, verify:$('verify').checked, tor:$('tor').checked, nsfw:p.scope === 'all' && $('nsfw').checked});
  if (res.error) { setRunning(false); view('home'); $('problem').textContent = TX(res.error); $('query').focus(); }
});
$('back').onclick = async () => { if (running) { $('stop').click(); return; } view('home'); $('query').focus(); };
$('pause').onclick = async () => { paused = !paused; await api()[paused?'pause':'resume'](); $('pause').textContent = paused ? T('Sürdür') : T('Duraklat'); say(() => paused ? T('Duraklatıldı. Başlamış istekler tamamlanabilir.') : T('Tarama sürüyor.')); };
$('stop').onclick = async () => { $('stop').disabled = true; say(() => T('Durduruluyor.')); if (!await api().stop()) $('stop').disabled = false; };
function setTab(name) { tab = name; document.querySelectorAll('[data-tab]').forEach(x => x.setAttribute('aria-selected', x.dataset.tab === name)); $('tabHelp').textContent = T(TAB_HELP[name]); $('log').hidden = name !== 'log'; $('list').hidden = $('filter').hidden = name === 'log'; $('list').scrollTop = 0; if (name === 'log') paintLog(); else refilter(); }
document.querySelectorAll('[data-tab]').forEach(b => b.onclick = () => setTab(b.dataset.tab));
$('filter').oninput = () => { $('list').scrollTop = 0; refilter(); };
$('export').onclick = async () => { $('saved').textContent = ''; if (await api().export($('format').value, $('everything').checked) && !$('saved').textContent) $('saved').textContent = T('Kaydediliyor'); };
$('auto').onchange = e => api().set_auto(e.target.checked); $('check').onclick = () => api().check_update(); $('install').onclick = () => api().install_update(); $('rollback').onclick = () => api().rollback();
$('guide').onclick = () => $('guideBox').showModal(); $('fullGuide').onclick = () => { $('guideBox').close(); api().open_guide(); }; $('about').onclick = () => $('aboutBox').showModal(); document.querySelectorAll('[data-close]').forEach(b => b.onclick = () => b.closest('dialog').close()); document.querySelectorAll('[data-link]').forEach(b => b.onclick = () => api().open_url(b.dataset.link)); $('source').onclick = () => api().open_url('https://github.com/OSINT-Experts-Society/Consensus-OSINT');
$('agree').onchange = e => $('accept').disabled = !e.target.checked; $('terms').addEventListener('cancel', e => e.preventDefault());
$('accept').onclick = async () => { await api().accept_terms(); $('terms').close(); $('query').focus(); };
/* ---- Dil ---- */
function setLanguage(lang, save) {
  LANG = LANGS.includes(lang) ? lang : langGuess(); $('lang').value = $('termsLang').value = LANG; if (save) api().set_lang(LANG);
  applyStatic(); if (catalog) drawCategories(); refreshHome(); $('tabHelp').textContent = T(TAB_HELP[tab]); refilter(); counts(); $('state').textContent = stateText(); $('saved').textContent = '';
  setRunning(running, true); if (paused) $('pause').textContent = T('Sürdür'); if (lastSearch) showLinks(lastSearch); select(selected); refreshInfo(); updateKey = '';
  ipList = net = tg = null; $('netList').replaceChildren(); $('tgList').replaceChildren(); $('netCopy').hidden = $('tgMore').hidden = true; $('netNote').textContent = $('tgNote').textContent = '';
}
for (const id of ['lang','termsLang']) $(id).onchange = e => setLanguage(e.target.value, true);
async function boot() { collectStatic(); setTab('found'); const i = await refreshInfo(); setLanguage(i.lang || (i.terms ? 'tr' : ''), !i.lang); if (!i.terms) $('terms').showModal(); poll(); }
if (window.pywebview?.api?.info) boot(); else window.addEventListener('pywebviewready', boot, {once:true});
