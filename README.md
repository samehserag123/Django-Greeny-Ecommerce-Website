# Greeny - متجر إلكتروني عربي / إنجليزي

متجر Django ثنائي اللغة: واجهة عربية من اليمين لليسار وإنجليزية من اليسار لليمين، مع سلة وأكواد خصم ودفع عند الاستلام أو بالبطاقة ومتابعة للطلبات.

A bilingual (Arabic RTL / English LTR) store built with Django and Django REST Framework.

## التشغيل / Run it

```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_store
python manage.py runserver
```

`seed_store` adds the sample Arabic/English catalogue and hides the random products made by `dummy_data.py`
(nothing is deleted; use `--keep-dummy` to leave them visible). The sample prices and discounts are examples: edit them in `/admin/`.

In the admin, every product, category and brand has an Arabic field next to the English one.
A field left empty in Arabic falls back to the English text.

## الثيمات / Themes

The store has two looks that share the same products, cart and orders:

- **modern**: the new design (`templates/base.html`, `static/store/`)
- **classic**: the original Greeny template, translated (`templates/themes/classic/`, `static/classic/`, `static/en`, `static/ar`)

Visitors switch with the button at the top of the page. In `/admin/`, open "store details" to pick the default look or to hide the button.

To add a theme: add it to `THEMES` in `settings/themes.py`, then put the templates that differ in `templates/themes/<name>/`.
Anything missing there falls back to the normal template.

## Stock, articles and pages

- **Stock**: fill in a product's stock to count it down with each order; cancelled orders put it back. Empty means "not counted".
- **Specifications**: added on the product's admin page. Use the same English name on similar products so the comparison page can line them up.
- **Blog**: articles are under "Articles and pages" in the admin. A future publish date schedules an article.
- **Pages**: privacy, returns and terms. `seed_store` adds the returns and terms pages as hidden drafts with blanks in
  [square brackets]: fill them in, then tick "published" and they appear in the footer. Have the policies checked for your country.
- `/sitemap.xml` and `/robots.txt` are ready for search engines.

## Settings (environment variables)

| Variable | Use |
| --- | --- |
| `DEBUG` | `True` by default; set `False` in production |
| `SECRET_KEY`, `ALLOWED_HOSTS` | Required when `DEBUG=False` (hosts are comma separated) |
| `CSRF_TRUSTED_ORIGINS`, `BEHIND_HTTPS_PROXY` | For HTTPS behind a proxy, e.g. `https://shop.example.com` and `True` |
| `DATABASE_URL` | Default is the local `db.sqlite3` |
| `REDIS_URL` | Cache and Celery |
| `STRIPE_SECRET_KEY` | Turns on card payment |
| `STRIPE_WEBHOOK_SECRET` | Signing secret for `/orders/payment/webhook`. Send it the events `checkout.session.completed` and `checkout.session.expired`; without the second, products in unpaid card orders stay out of stock |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL` | Real email. Once set, new accounts are activated with an emailed code, and buyers get an email when they order and when the order's status changes |
| `ORDERS_EMAIL`, `ORDERS_EMAIL_LANGUAGE` | Where the store is told about new orders, and in which language (`ar` by default) |

In production also run `python manage.py collectstatic`, and serve `/media/` from the web server.

## Translations and tests

```bash
python manage.py makemessages -l ar -i frontend -i static -i staticfiles
python manage.py compilemessages -l ar
python manage.py test
```
