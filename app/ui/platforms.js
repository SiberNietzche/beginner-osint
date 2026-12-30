'use strict';
/* Elle açılacak bağlantılar. Program bunlara istek göndermez; kullanıcı tıklayınca açılır.
   {q}: kullanıcı adı, {n}: telefon numarasının rakamları. */
const MANUAL = {
  telegram: {host:'t.me', username:[['Profil veya kanal','https://t.me/{q}'],['Kanal gönderilerinin web önizlemesi','https://t.me/s/{q}'],['Fragment kullanıcı adı kaydı','https://fragment.com/username/{q}'],['TGStat kanal istatistikleri','https://tgstat.com/channel/@{q}']], phone:[['Numaranın sohbet bağlantısı','https://t.me/+{n}']]},
  whatsapp: {host:'whatsapp.com', phone:[['Numaranın sohbet bağlantısı','https://wa.me/{n}']]},
  instagram: {host:'instagram.com', username:[['Profil','https://www.instagram.com/{q}/'],['Etiketlendiği gönderiler','https://www.instagram.com/{q}/tagged/']]},
  x: {host:'x.com', username:[['Profil','https://x.com/{q}'],['Yanıtları','https://x.com/{q}/with_replies'],['Adının geçtiği gönderiler','https://x.com/search?q=%40{q}&f=live']]},
  facebook: {host:'facebook.com', username:[['Profil','https://www.facebook.com/{q}'],['Hakkında sayfası','https://www.facebook.com/{q}/about']]},
  tiktok: {host:'tiktok.com', username:[['Profil','https://www.tiktok.com/@{q}']]},
  snapchat: {host:'snapchat.com', username:[['Herkese açık profil','https://www.snapchat.com/add/{q}']]},
  threads: {host:'threads.net', username:[['Profil','https://www.threads.net/@{q}']]},
  linkedin: {host:'linkedin.com', username:[['Kişi profili','https://www.linkedin.com/in/{q}'],['Şirket sayfası','https://www.linkedin.com/company/{q}']]},
  reddit: {host:'reddit.com', username:[['Profil','https://www.reddit.com/user/{q}/'],['Yorumları','https://www.reddit.com/user/{q}/comments/'],['Gönderileri','https://www.reddit.com/user/{q}/submitted/']]},
  youtube: {host:'youtube.com', username:[['Kanal','https://www.youtube.com/@{q}'],['Videoları','https://www.youtube.com/@{q}/videos']]},
  twitch: {host:'twitch.tv', username:[['Kanal','https://www.twitch.tv/{q}'],['Hakkında','https://www.twitch.tv/{q}/about']]},
  github: {host:'github.com', username:[['Profil','https://github.com/{q}'],['Depoları','https://github.com/{q}?tab=repositories'],['Gist notları','https://gist.github.com/{q}']]},
  steam: {host:'steamcommunity.com', username:[['Özel adresli profil','https://steamcommunity.com/id/{q}']]},
  spotify: {host:'open.spotify.com', username:[['Profil','https://open.spotify.com/user/{q}']]},
  pinterest: {host:'pinterest.com', username:[['Profil','https://www.pinterest.com/{q}/']]},
  vk: {host:'vk.com', username:[['Profil','https://vk.com/{q}']]},
  medium: {host:'medium.com', username:[['Profil','https://medium.com/@{q}']]},
  soundcloud: {host:'soundcloud.com', username:[['Profil','https://soundcloud.com/{q}']]},
  discord: {host:'discord.com'}
};
function manualLinks(id, kind, query) {
  const entry = MANUAL[id] || (/^[\w-]+(\.[\w-]+)+$/.test(id) ? {host:id} : {}), q = encodeURIComponent(query.replace(/^@/, '')), n = query.replace(/\D/g, '');
  const links = (entry[kind] || []).map(([t,u]) => [t, u.replaceAll('{q}', q).replaceAll('{n}', n)]);
  if (entry.host) links.push(['Bu sitede geçen sayfalar (DuckDuckGo)', 'https://duckduckgo.com/?q=' + encodeURIComponent(`site:${entry.host} "${query.replace(/^@/, '')}"`)]);
  if (kind === 'username' && entry.username) links.push(['Profilin eski kayıtları (Wayback Machine)', 'https://web.archive.org/web/*/' + entry.username[0][1].replaceAll('{q}', q)]);
  return links;
}
const FIELD_NAMES = {pgp_created:'Anahtarın oluşturulduğu gün',pgp_fingerprint:'Anahtar parmak izi',pgp_revoked:'Anahtar iptal edilmiş',other_addresses:'Aynı anahtardaki diğer adresler',institutions:'Kurumlar',other_records:'Diğer kayıtlar',former_names:'Önceki adları',former_names_note:'Önceki adları',published_name:'Yayımlanan ad',linked_accounts:'Birlikte yayımlanan hesaplar',published_title:'Unvan',published_kind:'Tür',published_address:'Yayımlanan adres',context:'Sayfada geçtiği yer',map_position:'Yerin koordinatı',opening_hours:'Çalışma saatleri',source_note:'Veri kaynağı',name:'Ad',fullname:'Ad soyad',full_name:'Ad soyad',display_name:'Görünen ad',username:'Kullanıcı adı',nickname:'Takma ad',bio:'Biyografi',description:'Açıklama',about:'Hakkında',headline:'Başlık',location:'Konum',city:'Şehir',country:'Ülke',company:'Şirket',website:'Web sitesi',url:'Adres',links:'Bağlantılar',email:'E-posta',emails:'E-postalar',phone:'Telefon',phones:'Telefonlar',avatar:'Profil görseli adresi',image:'Görsel adresi',id:'Hesap numarası',uid:'Hesap numarası',user_id:'Hesap numarası',followers:'Takipçi',follower_count:'Takipçi',following:'Takip edilen',following_count:'Takip edilen',posts:'Gönderi',created_at:'Açılış tarihi',joined:'Katılım tarihi',birthday:'Doğum günü',gender:'Cinsiyet',language:'Dil',verified:'Doğrulanmış',is_verified:'Doğrulanmış',is_private:'Gizli hesap',carrier:'Operatör',timezone:'Saat dilimi',timezones:'Saat dilimi',type:'Tür',valid:'Geçerli numara',e164:'Uluslararası biçim',domain:'Alan adı',disposable:'Geçici e-posta',page_title:'Sayfa başlığı',page_description:'Sayfa açıklaması',job_title:'Meslek',founded:'Kuruluş tarihi',twitter:'X (Twitter)',instagram:'Instagram',repositories:'Depo sayısı',languages:'Yazılım dilleri',popular_repositories:'Öne çıkan depolar',last_activity:'Son etkinlik',last_online:'Son görülme',status:'Durum',media:'Medya',handle:'Kullanıcı adı',channel_url:'Kanal adresi',keywords:'Anahtar kelimeler',mx_provider:'E-posta sağlayıcısı'};
