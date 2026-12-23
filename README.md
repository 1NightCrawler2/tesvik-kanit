# Akademik Teşvik Kanıt Hazırlayıcı

Akademik teşvik başvurusunda istenen kanıtları toplar. Yayınlarınızı ve o yıl aldığınız atıfları listeler, her kayıt için
gereken belgeleri gösterir, yüklediğiniz makalelerde atıfı **hem metinde hem kaynakçada** bulup işaretler.

> Resmî bir program değildir; hiçbir üniversite, YÖK ya da TÜBİTAK adına yayımlanmamıştır.

## Kurulum

**Windows (önerilen, Python gerekmez)**
1. Bu deponun “Releases” bölümünden `Tesvik_Kanit_Windows.zip` dosyasını indirin.
2. Zip'in tamamını bir klasöre çıkarın ve `TesvikKanit.exe` dosyasını açın.
3. Program henüz imzasız olduğu için Windows uyarı gösterebilir. Dosyayı yalnız buradan indirin; dilerseniz sürüm sayfasındaki SHA-256 özetiyle karşılaştırın.

**Windows (kaynak koddan)**
1. Python 3.10 ya da üstünü [python.org](https://www.python.org/downloads/) adresinden kurun. Kurulumda “Add python.exe to PATH” kutusunu işaretleyin.
2. Kaynak kodunu bir klasöre indirin.
3. `baslat.bat` dosyasına çift tıklayın. İlk açılışta gerekli kütüphaneler kurulur; internet gerekir.

**macOS / Linux:** terminalde `bash baslat.sh`. (Bu sistemlerde henüz denenmedi.)

## Kullanım

1. **Bilgilerim.** ORCID'inizi ve teşvik yılını yazın, “Kayıtlarımı getir”e basın.
2. **Belgeler.** Listeden bir kayıt seçin; sağda hangi belgelerin gerektiği yazar.
   - Derginin indeksini kontrol edin. Öneri yanlışsa değiştirin; seçim aynı dergideki bütün kayıtlara uygulanır.
   - “Makaleyi aç” ile atıf yapan makalenin PDF'ini indirin.
   - “PDF yükle” ile indirdiklerinizi topluca seçin. Program her PDF'in hangi kayda ait olduğunu bulur ve atıfı işaretler.
   - WoS, Scopus gibi web sayfalarını tarayıcınızda Ctrl+P → “PDF olarak kaydet” ile kaydedip ilgili satıra yükleyin.
3. **Başvuru dosyası.** Eksikleri ve tahmini puanı görün, Excel kanıt listesini oluşturun.

### İşaret renkleri

| Renk | Anlamı |
|---|---|
| Sarı | Kaynakçadaki eseriniz |
| Yeşil | Metin içindeki atıf: `[12]`, `[10–14]`, üst simge ya da (Soyadı, 2025) |
| Mavi | Adınız ve yazdığınız diğer anahtar kelimeler |

Atıf yalnız bir yerde bulunursa ya da hiç bulunmazsa kayıt “kontrol edilmeli” olarak kalır; PDF'e bakıp kendiniz onaylarsınız.
Taranmış (görüntü) PDF'lerde metin olmadığı için arama yapılamaz.

## Dosyalarınız

```
Akademik_Tesvik/2026_<ORCID>/
  Kanit_listesi.xlsx
  kayitlar.json
  01_…  02_…  03_Atiflar/A01_…/A01_ATIF_TAM_METIN.pdf  …
```

İndirdiğiniz özgün PDF'ler değiştirilmez; işaretli kopya bu klasöre yazılır.

## Gizlilik

PDF'leriniz ve kayıtlarınız bilgisayarınızda kalır. İnternete yalnız ORCID'iniz ve DOI'ler, OpenAlex ve Crossref sorgusu için
gönderilir. Program parola istemez ve WoS ya da Scopus hesabınıza erişmez.

## Bilmeniz gerekenler

- Kurallar İTÜ'nün 2026 Uygulama Usul ve İlkeleri ile komisyon yardım dokümanına göre hazırlandı. Üniversiteniz farklı belge isteyebilir.
- İndeks önerisi TÜBİTAK UBYT 2026 dergi listesinden gelir. Listede olmayan bir dergi yine de WoS'ta olabilir; “Kontrol et” ile bakın.
- OpenAlex'in atıf sayısı WoS'tan farklı olabilir. Beyanda WoS'ta filtre sonrası kalan sayı esastır.
- Puan bir tahmindir; fen, mühendislik ve sağlık alanlarının katsayılarını kullanır.
- OpenAlex günlük sorgu sınırı koyar. Sınır dolarsa ertesi gün yeniden deneyin ya da ücretsiz OpenAlex anahtarınızı girin.
- İşaretleri, indeksleri ve puanı başvurudan önce kendiniz kontrol edin.

## Lisans

Copyright (C) 2026 Kürşat Hasözdemir. Kod, [GNU AGPL-3.0](LICENSE) ya da sonraki sürümüyle dağıtılır; hiçbir garanti verilmez.
`veri/dergi_listesi.csv`, TÜBİTAK'ın UBYT 2026 dergi listesinden türetilmiştir ve bu lisansın kapsamında değildir.

## Kullanılan açık kaynak bileşenler

PyMuPDF (AGPL-3.0 ya da ticari lisans), Requests (Apache-2.0), openpyxl (MIT). Veri: OpenAlex (CC0), Crossref, TÜBİTAK UBYT dergi listesi.
