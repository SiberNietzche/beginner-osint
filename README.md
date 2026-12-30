# Beginner OSINT

OSINT Experts Society'nin [Consensus](https://github.com/OSINT-Experts-Society/Consensus-OSINT) motoru için resmî olmayan Windows arayüzü: Türkçe, English, Kurdî (Kurmancî). Değiştirilmiş sürümdür; GPL-3.0-or-later ile lisanslıdır, garanti verilmez.

Yalnızca kendi hesapların, izin aldığın kişiler veya yetkili araştırmalar için kullan.

## Çalıştırma
`dist\BeginnerOSINT\BeginnerOSINT.exe`. Klasörü bütün olarak taşı; EXE tek başına çalışmaz. Microsoft Edge WebView2 gerekir (Windows 11'de hazırdır).

## Kullanım
1. **Ne arıyorsun?** Kullanıcı adı, e-posta veya telefon.
2. **Nerede arayalım?** Tek platform (örneğin yalnızca Telegram), bir kategori ya da her yer. Tek platformda yalnızca o platformun kontrolleri çalışır; "Elle bakabileceğin bağlantılar" taranmaz, tıklarsan açılır.
3. **Nasıl arayalım?** Her seçeneğin artısı ve eksisi yanında yazar.

Bulguya tıklayınca açıklaması, sitenin verdiği bilgiler ve karar bölümü açılır. Karar ve not, kaydedilen rapora girer. "Sayfayı programda aç" sayfayı ayrı pencerede gösterir ve kendi IP adresini kullanır; Tor ile yapılan aramalarda bu yüzden kapalıdır.

Platform listesi motorun kataloğundan üretilir (`app/catalog.py`) ve motor güncellenince yenilenir.

## Diller ve kılavuz
- Dil üst çubuktan seçilir ve hatırlanır. Kaynak dil Türkçedir; `app/ui/lang.js` her Türkçe metnin İngilizce ve Kurmancî karşılığını tutar. Arayüz bunu `app/ui/i18n.js`, Python tarafı `app/i18n.py` ile okur. Rapora giren program notları seçili dilde yazılır; raporun sabit başlıkları motordan İngilizce gelir.
- Yeni bir metin eklersen `lang.js` içine de ekle; `tests/test_i18n.py` eksik çeviriyi bulur.
- Görsel kılavuz (`app/ui/guide`) programda "Rehber", "Görsel kılavuzu aç" ile açılır. PDF halleri `kilavuz` klasöründedir. Metinler `tools/guide/*.txt` içindedir. Görüntüler uydurma verilerle üretilir: `tools/guide_shots.py`, ardından `tools/build_guide.py`.

## Güvenlik ve dağıtım
- Ana pencere yalnızca programın kendi arayüzünü açar. İncelenen siteler programa ileti gönderemez, `file://` veya ağ paylaşımı açtıramaz. Sayfa indirici, yerel ağa çevrilen adların yanıtını okumaz. Denetim: `tests/test_security.py`.
- Otomatik motor güncellemesi kapalı gelir; açıkken PyPI'daki yeni kod sorulmadan çalışır. Menüde, ilk açılışta ve kılavuzda anlatılır.
- Linux (`app/shell.py`, Qt WebEngine) paketleri Ubuntu 22.04'te `tools/dist/linux/build.sh` ile üretilir. Tarayıcı koruması hiç kapatılmaz; Ubuntu 24.04 ve sonrasında gereken AppArmor profilini `.deb` kurar. macOS başlatıcısı `tools/dist/mac` içindedir; `requirements.txt` içindeki sürümleri özet denetimiyle kurar.
- Dağıtım paketleri: derlemeden sonra `python tools/package.py 1.0`. `dagitim` klasörüne program ve kaynak ZIP'ini, SHA-256 listesiyle yazar; içinde kullanıcı adın geçerse paketi oluşturmaz. GPL gereği iki ZIP birlikte sunulur.

## Ayrıntılı okuma, arşiv ve geniş arama
- **Profilleri ayrıntılı oku** (`app/enrich.py`): bulunan sayfanın yayımladığı bilgileri ve GitHub'ın açık API verisini ekler, profil görsellerini 64 bitlik özetle karşılaştırır. Yüz tanıma yapmaz, giriş istemez. Sayfaların verdiği yerel ağ adreslerine istek göndermez.
- **Önceki adlar**: aynı seçenek Bluesky (`plc.directory`) ve Steam (`ajaxaliases`, belgelenmemiş) kayıtlarını doğrudan okur. Hesap ve anahtar istemez. Okunamazsa bulguda "Okunamadı" yazar. Roblox eklenmedi: ad geçmişi giriş çerezi ister, girişsiz istek boş liste döndürür.
- **Arşivde ara**: yalnızca düğmeye basınca Wayback Machine'e sorar. Servis sık sık istek sınırı koyar.
- **Geniş arama** (`app/wide.json`): Maigret'in (MIT) listesindeki, motorda olmayan siteler. Bir site ancak bilinen bir hesabı bulup iki uydurma adı reddederse eklenir. Yenilemek için `tools/build_wide.py` dosyasının başındaki adımları izle.

## Karşılaştırma, ad yaygınlığı ve e-posta dizinleri
- **Karşılaştırma** (`app/insight.py`): hiçbir yere istek göndermez. Birbirine bağlantı veren profilleri, bulunan profillerin gösterdiği yeni adresleri, bağlı hesaplardaki farklı ad ve ülkeyi, tarih sırasını ve imkânsız tarihleri gösterir. Yalnızca aynı kullanıcı adını taşımak bağ sayılmaz. "İlgisiz" denen bulgular katılmaz. Bağlantı, çelişki ve tarih uyarıları kaydedilen rapora girer; yeni ipuçları ve zaman çizelgesi yalnızca programda görünür.
- **Ad yaygınlığı** (`app/ui/rarity.js`): kullanıcı adının ne kadar ayırt edici olduğunu İngilizce ve Türkçe kelime listeleriyle tahmin eder.
- **E-posta dizinleri** (`app/emailkeys.py`): "Her yer" kapsamındaki e-posta aramasında keys.openpgp.org, Ubuntu anahtar sunucusu ve ORCID'e bakar. Ubuntu sunucusu adresi doğrulamadığı için sonucu "İncele" olur.

## IP ve alan adı (`app/netinfo.py`)
Üstteki "IP ve alan adı" düğmesi RDAP, DNS (dns.google), RIPEstat, ipwho.is, urlscan.io, AlienVault OTX ve crt.sh kayıtlarını gösterir. Anahtar istemez, hedefe bağlanmaz, kapı taramaz. Yerel adresleri hiçbir yere göndermez. RDAP'taki gerçek kişi adlarını göstermez. Sonuç vakaya ve rapora girmez, "Sonucu kopyala" ile alınır.

**IP adresi elde yoksa** (`app/iptext.py`): aynı pencereye yapıştırılan e-posta başlığından postanın yolunu, SPF/DKIM/DMARC sonuçlarını ve IP adreslerini; başka metinlerden (sunucu veya modem kaydı) yalnızca IP adreslerini çıkarır. Metin bilgisayardan çıkmaz. Başlıkta yalnızca alıcının sunucusunun yazdığı satır güvenilirdir, daha eski satırlar uydurulabilir. Program, kişilerin IP adresini habersiz toplayan izleme bağlantısı üretmez.

## Telefon araması (`app/phonecard.py`)
- **Numara kartı** üç bölümdür: numaradan kesin bilinen, web'de yayımlanmış, doğrulanmamış.
- **İşletme kaydı:** Numara OpenStreetMap'te (ODbL) aranır. Yalnızca dükkân, kurum gibi herkese açık yerler gösterilir. Yalnızca "Her yer" kapsamında çalışır.
- **Açık sayfadaki bilgiyi al:** Kullanıcının program içinde açtığı sayfada yalnızca numaranın geçtiği bölümü okur. Arama sayfalarından ve kişi rehberi hizmetlerinden (Truecaller, GetContact...) bilgi almaz.
- **Bağlı hesaplar:** Numarayla gizli hesap yoklaması yapılmaz. WhatsApp ve Telegram bağlantısını kullanıcı açar; açılan sayfada numarayla aynı bölümde yayımlanan profiller listelenir ve kullanıcı adı olarak aranabilir.
- **Bot koruması:** Program aşmaya çalışmaz; kullanıcıyı uyarır ve doğrulamayı elle geçmesini ister.

## Motora çalışma anında yapılan düzeltmeler
`app/worker.py`, motor dosyalarını değiştirmeden iki hatayı giderir: `decoded_responses` (YouTube, TikTok, Medium gibi sitelerde yanıtın ikinci kez açılmaya çalışılması) ve `telegram_identity` (var olan Telegram hesaplarının "belirsiz" sayılması).

## Görseller
Simgeleri, kapak görselini ve program simgesini `python art/tema.py` üretir; sonuçlar `app/ui/art` ve `app/icon.ico` içindedir. Renkler `app/ui/style.css` başındadır. Önceki Blender teması (`art/scene.py`) ve görselleri `art/onceki-tema` içinde durur, programda kullanılmaz.

## Güncelleme
Program açılışta ve açık kaldığı sürece 6 saatte bir PyPI'daki `consensus-osint` paketini denetler. Paket SHA-256 ile doğrulanır, ayrı işlemde denenir ve sonraki taramada kullanılır. Sorun olursa eski motor kalır; "sürümüne dön" düğmesi önceki motora geçer.

Yeni motor farklı kütüphane sürümleri isterse program bunu bildirir. O durumda EXE'yi yeniden derle:

    powershell -ExecutionPolicy Bypass -File build.ps1 -Latest

## Tor
Tor'un 127.0.0.1:9050 üzerinde çalışması gerekir. Tor kipinde site adları Tor üzerinden çözülür, Python'dan yapılan doğrudan bağlantılar reddedilir ve e-posta alan adının DNS analizi yapılmaz. Tor kapalıysa kontroller hata verir, doğrudan bağlantıya geçilmez.

## Veriler
Ayarlar ve indirilen motorlar `%LOCALAPPDATA%\ConsensusGUI` altındadır. Tarama sonuçları yalnızca "Raporu kaydet" ile diske yazılır. Komut satırı sürümünün `~/.consensus` ayarları ve API anahtarları kullanılmaz.

## Geliştirme
    uv venv --python 3.13 .venv
    uv pip install --python .venv\Scripts\python.exe "consensus-osint[modules,pdf]" pywebview pyinstaller packaging
    .venv\Scripts\python.exe tests\test_updater.py
    .venv\Scripts\python.exe tests\test_catalog.py
    .venv\Scripts\python.exe tests\test_worker.py
    .venv\Scripts\python.exe tests\test_enrich.py
    .venv\Scripts\python.exe tests\test_phonecard.py
    .venv\Scripts\python.exe tests\test_insight.py
    .venv\Scripts\python.exe tests\test_netinfo.py
    .venv\Scripts\python.exe tests\test_iptext.py
    .venv\Scripts\python.exe tests\test_i18n.py
    powershell -ExecutionPolicy Bypass -File build.ps1

EXE'yi başkasına verirsen bu klasördeki kaynağı (`.venv`, `build`, `dist` hariç) ve lisans dosyalarını da sun.

## Vaka, kanıt ve Telegram kanalı

- **Vakalar** `%LOCALAPPDATA%\ConsensusGUI\vakalar` altında, şifrelenmeden durur. Kaydedilen vakada karar, not ve kanıtlar kendiliğinden saklanır.
- **Kanıt** sayfa kopyası, ekran görüntüsü ve SHA-256 özetleridir. Sayfa kopyası betik çalıştırmasın diye `.html.txt` uzantılıdır. Özet, dosyanın saklandıktan sonra değişip değişmediğini gösterir; içeriğin doğruluğunu veya tarihini üçüncü bir tarafa kanıtlamaz.
- **Telegram araması** yalnızca `t.me/s/<kanal>` web önizlemesini doğrudan okur; aracı servis ve hesap kullanmaz.

## Ad soyad ve geçici numara

- **Ad soyad** `app/ui/names.js` içinde olası kullanıcı adlarına çevrilir; seçilen en çok 8 ad tek taramada aranır.
- **Geçici numara** düğmesi yalnızca hazır bir Google araması açar.
