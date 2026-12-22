# Deployment guide

## 1. Environment variables (never commit `.env`)

| Variable | Notes |
|---|---|
| `DJANGO_DEBUG` | `0` in production |
| `DJANGO_SECRET_KEY` | Long random string: `python -c "import secrets;print(secrets.token_urlsafe(60))"` |
| `DJANGO_ALLOWED_HOSTS` | `www.yourdomain.in,yourdomain.in` |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://www.yourdomain.in,https://yourdomain.in` |
| `DATABASE_URL` | `postgres://USER:PASSWORD@HOST:5432/DBNAME` |
| `DJANGO_BEHIND_PROXY` | `1` when nginx/Caddy/a PaaS terminates HTTPS and sets `X-Forwarded-Proto` / `X-Forwarded-For` |
| `DJANGO_MEDIA_ROOT` | Absolute path for uploaded photos (must be persistent and backed up) |
| `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET` | From the Razorpay dashboard. Leave empty to hide online payment |

With `DJANGO_DEBUG=0` the app turns on HTTPS redirect, secure cookies and HSTS (30 days). `python manage.py check --deploy` should report only the optional HSTS-preload note.

## 2. Install and start

```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py seed_categories
python manage.py create_shopkeeper --username shop --email you@example.com
gunicorn config.wsgi -b 127.0.0.1:8000 --workers 3
```

WhiteNoise serves static files. Serve `MEDIA_ROOT` at `/media/` from nginx/Caddy (Django does not serve media when `DEBUG=0`):

```nginx
location /media/ { alias /var/www/rajputi/media/; expires 30d; }
location / { proxy_pass http://127.0.0.1:8000; proxy_set_header Host $host;
             proxy_set_header X-Forwarded-Proto $scheme; proxy_set_header X-Forwarded-For $remote_addr; }
```

The upload page can send up to about 60 MB at once (many photos). Raise nginx's default limit of 1 MB, for example `client_max_body_size 80m;` inside `server { }`, and give gunicorn a generous `--timeout 120`.

If you use several gunicorn workers, switch `CACHES` in `config/settings.py` to Redis or Memcached so rate limits are shared between workers.

## 3. Razorpay

1. Add the three keys above. Start in **test mode**.
2. In Razorpay > Webhooks add `https://yourdomain.in/payments/webhook/razorpay/` with the same secret as `RAZORPAY_WEBHOOK_SECRET`, and tick `payment.captured`, `payment.failed`, `order.paid`, `refund.created`, `refund.processed`, `refund.failed`.
3. Place a test order with Razorpay's test UPI/card details and confirm it shows Paid in the dashboard **before** going live.
4. Card data never reaches your server. An order is marked paid only after the server verifies Razorpay's signature (checkout) or the webhook signature.

## 4. Scheduled jobs

Online orders that are never paid keep their stock reserved until released. Add a cron entry every 10 minutes:

```
*/10 * * * * cd /path/to/project && venv/bin/python manage.py release_unpaid_orders --minutes 30
```

## 5. Backups

* Database: nightly `pg_dump -Fc dbname > backup-$(date +%F).dump`, kept off the server for at least 14 days.
* Photos: back up `DJANGO_MEDIA_ROOT` (rsync or object storage).
* Test a restore once. A backup that was never restored is a guess.

## 6. Go-live checklist

- [ ] `DJANGO_DEBUG=0`, new secret key, HTTPS working
- [ ] Shop settings filled in, WhatsApp number tested from a phone
- [ ] Shopkeeper password is strong; no other staff accounts
- [ ] Razorpay test payment and refund completed; live keys swapped in last
- [ ] Policies (shipping, returns, privacy, terms) written
- [ ] Backups and the cron job in place
