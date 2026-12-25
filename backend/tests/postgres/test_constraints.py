"""The last line of defence: what the database refuses even if a lock in the code is forgotten."""

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError


@pytest.mark.parametrize(
    "change, rule",
    [
        ("UPDATE products SET stock = -1", "ck_products_stock"),
        ("UPDATE orders SET checkout_key = 'same'", "orders_checkout_key_key"),
        ("UPDATE orders SET payment_session_id = 'same'", "orders_payment_session_id_key"),
        ("UPDATE refunds SET payment_ref = 'same'", "refunds_payment_ref_key"),
        ("UPDATE emails SET dedupe_key = 'same'", "emails_dedupe_key_key"),
    ],
)
def test_the_database_refuses(send, login, paid_order, make_product, db, change, rule):
    for email in ("alice@example.com", "bob@example.com"):
        headers = login(email)
        order_id = paid_order(headers, make_product())
        assert send(f"/orders/{order_id}/cancel", headers).status_code == 200
    with pytest.raises(IntegrityError, match=rule):
        db.execute(text(change))
