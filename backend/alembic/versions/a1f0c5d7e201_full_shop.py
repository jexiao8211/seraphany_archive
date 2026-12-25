"""Stock, payments, shipping, tax, email, login sessions and messages

Revision ID: a1f0c5d7e201
Revises: 10bc8a133989
Create Date: 2026-12-24

"""

import sqlalchemy as sa
from alembic import op

revision = "a1f0c5d7e201"
down_revision = "10bc8a133989"
branch_labels = None
depends_on = None

TIME = sa.DateTime(timezone=True)
MONEY = sa.Numeric(10, 2)


def upgrade() -> None:
    # Two accounts could differ only by capitals. The oldest keeps the address. The others are
    # renamed, not merged: nothing proves they belong to the same person.
    op.execute(
        """
        UPDATE users SET email = 'duplicate-' || id || '-' || email
        WHERE id NOT IN (SELECT min(id) FROM users GROUP BY lower(email))
        """
    )
    op.create_index("ix_users_email_lower", "users", [sa.text("lower(email)")], unique=True)
    # The new index and the primary keys already do what these did.
    op.drop_index("ix_users_email", table_name="users")
    for table in ("users", "products", "orders", "order_items"):
        op.drop_index(f"ix_{table}_id", table_name=table)

    op.create_table(
        "login_sessions",
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column(
            "user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("expires_at", TIME, nullable=False),
    )
    op.create_index("ix_login_sessions_user_id", "login_sessions", ["user_id"])
    op.create_table(
        "password_resets",
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column(
            "user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("expires_at", TIME, nullable=False),
    )
    op.create_index("ix_password_resets_user_id", "password_resets", ["user_id"])
    op.create_table(
        "rate_limits",
        sa.Column("key", sa.String(200), primary_key=True),
        sa.Column("count", sa.Integer, nullable=False),
        sa.Column("expires_at", TIME, nullable=False),
    )

    # Every existing product counts as one of a kind until an admin says otherwise.
    op.add_column("products", sa.Column("stock", sa.Integer, nullable=False, server_default="1"))
    op.create_check_constraint("ck_products_stock", "products", "stock >= 0")

    rates = op.create_table(
        "shipping_rates",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("countries", sa.Text, nullable=False),
        sa.Column("price", MONEY, nullable=False),
        sa.Column("free_over", MONEY),
        sa.Column("min_days", sa.Integer),
        sa.Column("max_days", sa.Integer),
        sa.Column("is_active", sa.Boolean, nullable=False),
    )
    # What the shop promised so far: free, everywhere.
    op.bulk_insert(
        rates, [{"name": "Standard shipping", "countries": "[]", "price": 0, "is_active": True}]
    )
    op.create_table(
        "tax_rates",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("country", sa.String(2), nullable=False),
        sa.Column("state", sa.String(100), nullable=False),
        sa.Column("percent", sa.Numeric(6, 3), nullable=False),
        sa.Column("applies_to_shipping", sa.Boolean, nullable=False),
        sa.UniqueConstraint("country", "state", name="uq_tax_rates_place"),
    )

    # Old orders charged only for the items, took nothing out of stock and never expire.
    op.add_column("orders", sa.Column("checkout_key", sa.String(36)))
    op.create_unique_constraint("orders_checkout_key_key", "orders", ["checkout_key"])
    op.add_column("orders", sa.Column("subtotal", MONEY))
    op.execute("UPDATE orders SET subtotal = total_amount")
    op.alter_column("orders", "subtotal", nullable=False)
    for name in ("shipping_amount", "tax_amount"):
        op.add_column("orders", sa.Column(name, MONEY, nullable=False, server_default="0"))
        op.alter_column("orders", name, server_default=None)
    op.add_column("orders", sa.Column("shipping_method", sa.String(100)))
    op.add_column(
        "orders", sa.Column("holds_stock", sa.Boolean, nullable=False, server_default=sa.false())
    )
    op.alter_column("orders", "holds_stock", server_default=None)
    op.add_column("orders", sa.Column("expires_at", TIME))
    op.add_column(
        "orders", sa.Column("payment_status", sa.String, nullable=False, server_default="UNPAID")
    )
    op.alter_column("orders", "payment_status", server_default=None)
    op.add_column("orders", sa.Column("payment_provider", sa.String(20)))
    op.add_column("orders", sa.Column("payment_session_id", sa.String(255)))
    op.create_unique_constraint("orders_payment_session_id_key", "orders", ["payment_session_id"])
    op.add_column("orders", sa.Column("payment_ref", sa.String(255)))
    op.add_column("orders", sa.Column("paid_at", TIME))
    op.add_column("orders", sa.Column("carrier", sa.String(50)))
    op.add_column("orders", sa.Column("tracking_number", sa.String(100)))
    for name in ("shipped_at", "delivered_at", "cancelled_at"):
        op.add_column("orders", sa.Column(name, TIME))

    op.create_table(
        "payment_events",
        sa.Column("id", sa.String(255), primary_key=True),
        sa.Column("type", sa.String(100), nullable=False),
        sa.Column("received_at", TIME, nullable=False, server_default=sa.func.now()),
    )
    op.create_table(
        "refunds",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "order_id", sa.Integer, sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("provider", sa.String(20), nullable=False),
        sa.Column("payment_ref", sa.String(255), nullable=False, unique=True),
        sa.Column("amount", MONEY, nullable=False),
        sa.Column("status", sa.String, nullable=False),
        sa.Column("provider_refund_id", sa.String(255)),
        sa.Column("error", sa.Text),
        sa.Column("round", sa.Integer, nullable=False),
        sa.Column("attempts", sa.Integer, nullable=False),
        sa.Column("next_attempt_at", TIME, nullable=False),
        sa.Column("created_at", TIME, server_default=sa.func.now()),
        sa.Column("updated_at", TIME, server_default=sa.func.now()),
    )
    op.create_index("ix_refunds_order_id", "refunds", ["order_id"])

    op.create_table(
        "emails",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("dedupe_key", sa.String(100), unique=True),
        sa.Column("recipient", sa.String(320), nullable=False),
        sa.Column("reply_to", sa.String(320)),
        sa.Column("subject", sa.String(300), nullable=False),
        sa.Column("body", sa.Text, nullable=False),
        sa.Column("status", sa.String, nullable=False),
        sa.Column("attempts", sa.Integer, nullable=False),
        sa.Column("next_attempt_at", TIME, nullable=False),
        sa.Column("created_at", TIME, nullable=False),
    )
    op.create_index("ix_emails_status", "emails", ["status"])
    op.create_table(
        "contact_messages",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("topic", sa.String(20), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("message", sa.Text, nullable=False),
        sa.Column("preferred_date", sa.Date),
        sa.Column("is_done", sa.Boolean, nullable=False),
        sa.Column("created_at", TIME, nullable=False),
    )
    op.create_table(
        "newsletter_subscribers",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("email", sa.String(320), nullable=False, unique=True),
        sa.Column("unsubscribe_token", sa.String(64), nullable=False, unique=True),
        sa.Column("is_subscribed", sa.Boolean, nullable=False),
        sa.Column("created_at", TIME, nullable=False),
    )


def downgrade() -> None:
    for table in (
        "newsletter_subscribers",
        "contact_messages",
        "emails",
        "refunds",
        "payment_events",
        "tax_rates",
        "shipping_rates",
        "rate_limits",
        "password_resets",
        "login_sessions",
    ):
        op.drop_table(table)
    for column in (
        "cancelled_at",
        "delivered_at",
        "shipped_at",
        "tracking_number",
        "carrier",
        "paid_at",
        "payment_ref",
        "payment_session_id",
        "payment_provider",
        "payment_status",
        "expires_at",
        "holds_stock",
        "shipping_method",
        "tax_amount",
        "shipping_amount",
        "subtotal",
        "checkout_key",
    ):
        op.drop_column("orders", column)
    op.drop_constraint("ck_products_stock", "products")
    op.drop_column("products", "stock")
    for table in ("users", "products", "orders", "order_items"):
        op.create_index(f"ix_{table}_id", table, ["id"])
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.drop_index("ix_users_email_lower", table_name="users")
