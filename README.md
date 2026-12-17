# CoinDrop (demo)

Virtual bulcoin bilan ishlaydigan sayt: keyslar, o'yinlar, vazifalar, promokodlar va admin panel.
**Haqiqiy pul yo'q.** Bulcoin pulga almashtirilmaydi.

## Ishga tushirish
```
pip install -r requirements.txt
set SECRET_KEY=uzun-tasodifiy-matn
set ADMIN_EMAIL=sizning@emailingiz.uz
set ADMIN_PASSWORD=kuchli-parol
python app.py
```
(Linux/Mac: `set` o'rniga `export`.) Sayt: http://127.0.0.1:5000

## Hosting (Render va shunga o'xshash)
Build: `pip install -r requirements.txt`, Start: `gunicorn app:app`.
Muhit o'zgaruvchilari: SECRET_KEY, ADMIN_EMAIL, ADMIN_PASSWORD.
Doimiy saqlash uchun DB_PATH ni disk papkasiga yo'naltiring.

## Admin
Birinchi ishga tushishda ADMIN_EMAIL / ADMIN_PASSWORD bilan admin yaratiladi. Kirgach /admin ga o'ting.

## Google orqali kirish
Hozir email+parol ishlaydi. Google kirishni qo'shish uchun Google Cloud Console'da OAuth Client ID oling va Authlib kutubxonasi bilan /login/google yo'lini qo'shing.
