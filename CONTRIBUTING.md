# Katkıda Bulunma Rehberi

Bu projeye katkıda bulunmak istediğiniz için teşekkürler! Yeni özellik önerileri, hata bildirimleri ve pull request'ler her zaman memnuniyetle karşılanır.

## Geliştirme Akışı

1. Depoyu **Fork** edin ve bilgisayarınıza klonlayın:
   ```bash
   git clone https://github.com/<kullanici-adiniz>/klasor-duzenleyici.git
   cd klasor-duzenleyici
   ```
2. Yeni bir dal (branch) oluşturun:
   ```bash
   git checkout -b feat/yeni-ozellik
   ```
3. Değişikliklerinizi yapın ve gerektiğinde `tests/` altına yeni birim testleri ekleyin.
4. Tüm testlerin geçtiğinden emin olun:
   ```bash
   python -m unittest discover -s tests -v
   ```
5. Değişikliklerinizi açıklayıcı bir commit mesajıyla kaydedin ve **Pull Request** açın.

## Kodlama İlkeleri

- Proje **sıfır harici bağımlılık** (yalnızca Python 3.10+ standart kütüphanesi) ilkesini korur.
- Dosya sistemi işlemlerinde veri kaybını önleyen güvenlik kontrolleri (çakışma koruması, dry-run, geri alma kaydı) mutlaka korunmalıdır.
- Yeni CLI bayrakları veya yapılandırma seçenekleri eklendiğinde `README.md` güncellenmelidir.
