# Seraphany Archive

A complete online shop for archival designer clothing: FastAPI and PostgreSQL behind, React in front.

![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)
![React](https://img.shields.io/badge/React-19-61DAFB.svg)
![TypeScript](https://img.shields.io/badge/TypeScript-5+-3178C6.svg)
![License](https://img.shields.io/badge/License-MIT-green.svg)

https://github.com/user-attachments/assets/c3bd0f1f-5bbf-4a27-b25a-306245682745

The shop is not online at the moment. Everything runs on your own computer, with pretend payments and
printed emails. [TODO.md](TODO.md) lists what to switch on before it goes live.

## What it does

**Customers** browse, filter and search, order with live stock, shipping and tax, pay by card, follow
the parcel, cancel for a refund, ask for a rental or a showroom visit, and manage their account.

**Admins** ship and refund orders, print packing slips, manage products, photos and stock, answer
messages, set shipping prices and tax rates, and choose who else is an admin.

## How an order moves

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Pending: order placed,<br/>items held
    Pending --> Confirmed: paid
    Confirmed --> Shipped
    Shipped --> Delivered
    Pending --> Cancelled: cancelled,<br/>or not paid in time
    Confirmed --> Cancelled: cancelled,<br/>money refunded
```

- **Items are held while someone pays**, about half an hour. If they don't, the items go back on sale.
- **The payment company decides what is paid**, never the browser. Its messages are checked for a
  valid signature, may arrive twice or late, and always end in the same result.
- **Refunds and emails are written down first and sent afterwards**, so a crash can't lose them.
- `backend/app/ordering.py` holds all of these rules and explains them at the top.

## Run it

You need Python 3.11+, Node.js 22.12+ or 24, PostgreSQL 14+ and
[Poetry](https://python-poetry.org).

```bash
# The API, on port 8000
cd backend
poetry install
createdb -U postgres vintage_store_dev     # an empty database
cp .example_env .env                       # then set DATABASE_URL in it
poetry run alembic upgrade head            # creates the tables
poetry run python seed_products.py         # sample products
poetry run python create_admin.py          # your admin account
poetry run uvicorn app.main:app --reload --port 8000
```

```bash
# The website, on http://localhost:5173
cd frontend
npm install
npm run dev
```

The API's own documentation is at http://localhost:8000/api/docs while `DEBUG` is on. Every setting is
explained in [backend/.example_env](backend/.example_env).

## Check it

```bash
cd backend
poetry run pytest             # tests
poetry run ruff check .       # lint
poetry run mypy app           # types

cd frontend
npm test                      # tests
npm run lint                  # lint
npm run build                 # types and production build
npm run format                # formatting
```

The tests in `backend/tests/postgres` prove that things like two people buying the last item at the
same moment go right. They need a PostgreSQL database that they may empty:
`TEST_POSTGRES_URL=postgresql://.../test_shop`. Without it they are skipped.

CI runs everything on each pull request and on each push to `main`, and also builds and starts the
Docker image.

## Where things are

```
backend/
  app/
    routers/          one file per part of the API
    ordering.py       what happens to an order: placed, paid, sent, cancelled, refunded
    payments.py       Stripe, and the pretend payments for trying things out
    pricing.py        shipping and tax
    emails.py         what the mails say, and sending them
    maintenance.py    background jobs: expired orders, refunds, emails, clean-up
    models.py         the database tables
    schemas.py        what the API accepts and returns
    auth.py           passwords and logins
  alembic/            database changes, see ALEMBIC_GUIDE.md
frontend/src/
  pages/              one file per page, admin pages in pages/admin
  components/         the parts pages are made of
  services/           API client and cache keys
  contexts/           login, cart and notifications
  styles/             plain CSS, see CSS_ORGANIZATION.md
Dockerfile            the whole shop in one image
```

## Hosting

One container serves the website and the API, so any host that runs containers will do.

1. Create a PostgreSQL database and a volume for the photos, mounted at `/data`.
2. Set `DATABASE_URL` and `SITE_URL` (your `https://` address). Leave `DEBUG` off.
3. Deploy the `Dockerfile`. It brings the database up to date each time it starts. `/api/health` tells
   whether it runs.
4. Create your admin account from inside the container: `python create_admin.py`.
5. If the host puts a proxy in front, set `FORWARDED_ALLOW_IPS` to the proxy's address. Otherwise all
   visitors look like one, and share one limit on login attempts.

Then work through [TODO.md](TODO.md).

## Good to know

- **Removed products stay in the database**, because past orders refer to them. An admin can put them
  back.
- **Logins** are random tokens in a cookie that scripts can't read. They last 30 days since the last
  visit, and end when the password changes.
- **The cart** lives in the browser. Prices and stock are always checked again by the API.
- **Photos** are stored on disk as WebP in two sizes, without hidden data such as location. Ones that no
  product uses are put aside in `unused` after a day, and deleted a month later.
- **Background jobs** run inside the API. Several copies can run side by side.
- **Emails** that can't be sent are tried for about three days. After that, the admin pages say so.
