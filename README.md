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

## Settings (environment variables)

| Variable | Use |
| --- | --- |
| `DEBUG` | `True` by default; set `False` in production |
| `SECRET_KEY`, `ALLOWED_HOSTS` | Required when `DEBUG=False` (hosts are comma separated) |
| `CSRF_TRUSTED_ORIGINS`, `BEHIND_HTTPS_PROXY` | For HTTPS behind a proxy, e.g. `https://shop.example.com` and `True` |
| `DATABASE_URL` | Default is the local `db.sqlite3` |
| `REDIS_URL` | Cache and Celery |
| `STRIPE_SECRET_KEY` | Turns on card payment |
| `STRIPE_WEBHOOK_SECRET` | Signing secret for `/orders/payment/webhook` (event `checkout.session.completed`) |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL` | Real email. Once set, new accounts are activated with an emailed code |

In production also run `python manage.py collectstatic`, and serve `/media/` from the web server.

## Translations and tests

```bash
python manage.py makemessages -l ar -i frontend -i static -i staticfiles
python manage.py compilemessages -l ar
python manage.py test
```
