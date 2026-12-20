# UI SÖZLÜĞÜ (tek kaynak: BulutUi.kt)
Sen kısa tarif ver, karşılığı aşağıda. Listede yoksa önce buraya eklenir, sonra BulutTokens/BulutUi'ye.

| Sen dersin | Kod karşılığı |
|---|---|
| ana buton / mavi buton | `BulutUi.button(ctx, "Metin", BulutKind.PRIMARY)` |
| ikincil / soluk buton | `BulutUi.button(ctx, "Metin", BulutKind.SECONDARY)` |
| sil / tehlikeli buton | `BulutUi.button(ctx, "Metin", BulutKind.DANGER)` |
| büyük / küçük buton | `size = BulutSize.LARGE / SMALL` |
| başlık / alt başlık / normal yazı / küçük yazı | `BulutUi.text(ctx, "x", BulutTextStyle.TITLE / SUBTITLE / BODY / CAPTION)` |
| kart | `BulutUi.card(ctx)` ; tıklanabilir kart: `card(ctx, clickable = true)` |
| etiket / hap | `BulutUi.chip(ctx, "x")` |
| + düğmesi | `BulutUi.fab(ctx)` |
| yeşil/kırmızı nokta (bağlı/çevrimdışı) | `BulutUi.statusDot(ctx, isOnline)` |
| giriş kutusu | `BulutUi.input(ctx, "ipucu")` |
| uyarı penceresi | `BulutUi.dialog(ctx)` |
| rengi/köşeyi/boyutu değiştir | sadece `BulutTokens` içinde |

Kamera/video alanı (PlayerView, TextureView, ızgara, tam ekran) bu sistemin DIŞINDA; o kod `// bulut:video-begin` / `// bulut:video-end` arasında kalır.