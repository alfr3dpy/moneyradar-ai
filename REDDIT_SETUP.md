# Reddit günlük taraması
Reddit'in [Responsible Builder Policy](https://support.reddithelp.com/hc/en-us/articles/42728983564564-Responsible-Builder-Policy) ve [Data API erişim](https://support.reddithelp.com/hc/en-us/articles/14945211791892-Developer-Platform-Accessing-Reddit-Data) kurallarına göre, bu kullanım senaryosu için erişim ve (kamusal Pages çıktısı dahil) gösterim izinlerini alın. Onay olmadan otomatik Reddit taraması yapılmaz; anonim JSON, proxy veya scraping yedeği yoktur.

GitHub deposunun Settings > Secrets and variables > Actions bölümünde:
- **Secrets:** `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET`, `REDDIT_USER_AGENT` (Reddit'in onayladığı tanımlayıcı).
- **Variables:** `REDDIT_APPROVED=true` yalnızca izin alındıktan ve izin gösterim kapsamını da karşıladıktan sonra.
- Actions > MoneyRadar - Veri topla ve yayınla > Run workflow.

[Python Reddit API Wrapper](https://github.com/praw-dev/praw) salt okunur OAuth kullanılır. Günde üç dönüşümlü topluluk grubu, en çok 12 sorgu ve sorgu başına en çok 20 kayıt; 7 günlük talep filtresi ve 365 günlük konu benzerliği hafızası vardır. Ödeme ifadeleri ödeme kanıtı değildir. Gönderi gövdeleri ve kullanıcı adları saklanmaz; günlük kaynak başlığı/linki Pages artifact'ında bulunur, Git arşivine eklenmez. Tarihsel hafızada yalnızca URL ve kelime özetleri kalır. Sayfa eski Reddit raporunu göstermez. Veri erişimi veya gösterim izni kaldırıldığında değişkeni kapatıp workflow'u yeniden çalıştırın; Reddit içeriği bir sonraki yayında temizlenir. Onay kapsamının gerektirdiği ek silme/retention prosedürleri varsa dağıtımdan önce uygulanmalıdır.
