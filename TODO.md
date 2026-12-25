# Before the shop goes live

Everything below needs an account, money or a decision, so it is switched off for now. The code for
the first three is finished and waits for its settings, which `backend/.example_env` explains.

| What | How | Until then |
|---|---|---|
| **Card payments** | Open a Stripe account. Set `STRIPE_SECRET_KEY` and `STRIPE_WEBHOOK_SECRET`. | Checkout is closed, or pretend when `DEBUG` is on |
| **Email** | Choose any mail provider with SMTP. Set the `SMTP_*` settings, `MAIL_FROM` and `SHOP_EMAIL`. | Mails are recorded in the database but not sent. Nobody can reset a password. |
| **Hosting** | See "Hosting" in the README: one container, a PostgreSQL database, a volume, a domain. | Runs on your own computer |
| **Shipping prices** | Admin, Settings. | One free worldwide rate |
| **Tax** | Admin, Settings. Ask a tax adviser which rates you must charge. | No tax |
| **Returns, privacy and terms** | Write the pages. Shops usually need them by law. | Missing |

## Try before the first real sale

The tests use a stand-in for Stripe, so do one run with Stripe's own test keys:

1. Pay with card `4242 4242 4242 4242`. The order turns to Paid, and a mail arrives.
2. Pay with `4000 0000 0000 0002`. It is declined, and you can try again.
3. Cancel the paid order. The refund shows up in the Stripe dashboard.
4. Open one tracking link of each carrier with a real number.

## Ideas for later

- Shipping prices and labels straight from a carrier
- Tax worked out by a service
- Error tracking and uptime alerts
- Photos on cloud storage or a CDN, needed once more than one server runs
