# Django M-Pesa STK Push

[__TOC__]

A small Django site that accepts a Kenyan Safaricom phone number and KES amount, sends an M-Pesa STK Push prompt, and records the asynchronous Daraja callback. The payer enters their PIN only on their phone; this application never receives or stores it.

The implementation follows the supplied reference manual's core flow: obtain an OAuth token, base64 encode `shortcode + passkey + timestamp`, submit an STK request, save its `CheckoutRequestID`, and update that record when Safaricom calls back. C2B registration is intentionally outside this single-page STK checkout.

## Payment lifecycle

1. The customer enters a Safaricom number and a whole-KES amount.
2. Django normalizes the number to `2547...`, creates a `PENDING` payment, and sends an STK request to Daraja.
3. Daraja displays a PIN prompt on the customer's phone.
4. Safaricom posts the final result to the callback URL. The existing payment becomes `SUCCESS` or `FAILED`; successful payments retain the M-Pesa receipt number.

Entering the PIN, receiving the initial STK acknowledgement, and completing the payment are separate events. Treat the callback's final status—not the first browser message—as the source of truth.

## Included

- Checkout page at `/`, with Kenyan number normalisation.
- `Payment` records for pending, successful, failed, and cancelled attempts, viewable in Django admin.
- POST-only callback at `/callbacks/mpesa/stk/`, safe when Safaricom retries it.
- Tests that mock Daraja: no real payment or network is needed during tests.
- `uv` project metadata and lock file. Use `uv`, never `pip`, for this project.

## Requirements

- Python 3.12+ and [uv](https://docs.astral.sh/uv/).
- Safaricom Daraja consumer key/secret, shortcode, and Lipa na M-Pesa Online passkey.
- A public HTTPS callback address for actual STK pushes. Safaricom cannot call `localhost`.

## Local setup

Run from this project directory:

```bash
uv sync
cp .env.example .env
```

Edit `.env` with sandbox credentials. Create a secret key with:

```bash
uv run python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Initialize the database and serve the app:

```bash
uv run python manage.py migrate
uv run python manage.py runserver
```

Open `http://127.0.0.1:8000/`. The initial response only means Daraja accepted the prompt request; the callback is the payment result. Create an admin user to inspect payments:

```bash
uv run python manage.py createsuperuser
```

## Receive callbacks locally with ngrok

Daraja sends the payment result from Safaricom's servers. It cannot reach `localhost`, so expose the local Django server through an HTTPS tunnel before submitting a real sandbox STK request.

1. Install and authenticate [ngrok](https://ngrok.com/download), then keep this terminal running:

   ```bash
   ngrok http 8000
   ```

2. Copy ngrok's HTTPS forwarding address. For example, if it shows `https://abc123.ngrok-free.app`, update `.env` as follows:

   ```env
   MPESA_CALLBACK_URL=https://abc123.ngrok-free.app/callbacks/mpesa/stk/
   DJANGO_CSRF_TRUSTED_ORIGINS=https://abc123.ngrok-free.app
   ```

   The callback URL must include the exact trailing route `/callbacks/mpesa/stk/`. Do not use `http://localhost:8000/...` as the callback URL.

3. Restart Django after editing `.env`:

   ```bash
   uv run python manage.py runserver
   ```

4. Submit the form. Watch the ngrok inspection interface (normally `http://127.0.0.1:4040`) for a POST request to `/callbacks/mpesa/stk/`. A `200` response means the callback reached Django; check `/admin/` for the final payment status and receipt.

Free ngrok URLs commonly change when the tunnel restarts. Update `MPESA_CALLBACK_URL` and restart Django whenever that happens. `DJANGO_CSRF_TRUSTED_ORIGINS` is optional for the ordinary local form at `localhost`; it is useful when you open the website through the HTTPS ngrok address.

## `.env` variables

`.env` is Git-ignored; `.env.example` is the configuration template.

| Variable | Description |
| --- | --- |
| `MPESA_ENVIRONMENT` | `sandbox` for development, `production` for live Daraja. |
| `MPESA_CONSUMER_KEY`, `MPESA_CONSUMER_SECRET` | Daraja OAuth application credentials. |
| `MPESA_SHORTCODE` | PayBill/Till shortcode for STK Push. |
| `MPESA_PASSKEY` | Lipa na M-Pesa Online passkey for that shortcode. |
| `MPESA_CALLBACK_URL` | Exact public HTTPS URL ending in `/callbacks/mpesa/stk/`. |
| `DJANGO_SECRET_KEY` | Unique Django secret; generate one, do not reuse the example. |
| `DJANGO_DEBUG` | `True` locally and `False` in production. |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated, exact allowed hostnames. |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | Comma-separated HTTPS origins used by the browser. |

## Testing

Automated tests mock the external API:

```bash
uv run python manage.py test
```

For a sandbox end-to-end test, follow the ngrok steps above, submit a sandbox-enabled test number, and keep the tunnel running until the callback arrives. Inspect `/admin/` for `SUCCESS`, failure/cancellation details, and a receipt number. Test cancellation too; repeated callbacks update the existing record rather than create another one.

## Callback troubleshooting

- **STK prompt arrives but payment stays `PENDING`:** confirm ngrok is running, its URL matches `MPESA_CALLBACK_URL` exactly, and ngrok recorded a callback request.
- **ngrok shows `404`:** ensure the callback ends with `/callbacks/mpesa/stk/` and Django is running from this project.
- **ngrok shows `500`:** inspect the Django terminal error before retrying; callbacks may be retried by Safaricom.
- **No phone prompt:** verify sandbox credentials, shortcode/passkey pairing, the Daraja environment, amount, and test number eligibility. The initial web message is only Daraja's request acknowledgement.
- **Callback says failed/cancelled:** this is an M-Pesa result, not necessarily an application error. Open the payment in `/admin/` and check its saved result description.

## Production

1. Provision TLS for the final domain. Set the exact live public callback URL and use production Daraja credentials only after Safaricom enables them.
2. Store all environment values in your provider's secret manager or protected server environment. Set `DJANGO_DEBUG=False`, an original secret, exact allowed hosts, and trusted HTTPS origins. Do not use wildcard hosts.
3. Replace SQLite with managed PostgreSQL before accepting real money, restrict access, and arrange backups.
4. Deploy locked packages and run the production checks:

```bash
uv sync --frozen
uv run python manage.py migrate
uv run python manage.py collectstatic --noinput
uv run python manage.py check --deploy
uv run gunicorn config.wsgi:application --bind 127.0.0.1:8000
```

5. Place Nginx, Caddy, or the hosting platform's TLS proxy in front of Gunicorn. It must forward public POST requests to the callback route. Monitor callback errors and pending payments.

The callback is CSRF-exempt because Safaricom sends it server-to-server. It is deliberately narrow (POST-only), parses only expected data, and always acknowledges safely. Do not enable Django debug pages in production. Do not use an ngrok URL for live payments: production must use your stable, controlled HTTPS domain.

## Common commands

```bash
uv run python manage.py makemigrations
uv run python manage.py migrate
uv run python manage.py test
uv run python manage.py check --deploy
```
