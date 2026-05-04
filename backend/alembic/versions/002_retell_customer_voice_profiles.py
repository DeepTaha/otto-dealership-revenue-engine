import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = "002"
down_revision = "001"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "organisation_phone_numbers",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("uuid_generate_v4()"),
        ),
        sa.Column(
            "org_id",
            UUID(as_uuid=True),
            sa.ForeignKey("organisations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("phone_number_e164", sa.String(32), nullable=False),
        sa.Column("label", sa.String(100)),
        sa.Column("retell_agent_id", sa.String(255)),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("phone_number_e164", name="uq_organisation_phone_numbers_phone"),
    )
    op.create_index("idx_org_phone_numbers_org_id", "organisation_phone_numbers", ["org_id"])
    op.create_index(
        "idx_org_phone_numbers_phone", "organisation_phone_numbers", ["phone_number_e164"]
    )
    op.create_index(
        "idx_org_phone_numbers_retell_agent", "organisation_phone_numbers", ["retell_agent_id"]
    )
    op.create_index("idx_org_phone_numbers_active", "organisation_phone_numbers", ["is_active"])

    op.create_table(
        "customers",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("uuid_generate_v4()"),
        ),
        sa.Column(
            "org_id",
            UUID(as_uuid=True),
            sa.ForeignKey("organisations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("first_name", sa.String(100)),
        sa.Column("last_name", sa.String(100)),
        sa.Column("date_of_birth", sa.Date()),
        sa.Column("primary_phone_e164", sa.String(32), nullable=False),
        sa.Column("email", sa.String(255)),
        sa.Column("sms_consent", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("email_consent", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("phone_consent", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("notes", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("org_id", "primary_phone_e164", name="uq_customers_org_phone"),
    )
    op.create_index("idx_customers_org_id", "customers", ["org_id"])
    op.create_index("idx_customers_phone", "customers", ["primary_phone_e164"])
    op.create_index("idx_customers_email", "customers", ["email"])

    op.create_table(
        "vehicles",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("uuid_generate_v4()"),
        ),
        sa.Column(
            "org_id",
            UUID(as_uuid=True),
            sa.ForeignKey("organisations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "customer_id",
            UUID(as_uuid=True),
            sa.ForeignKey("customers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("vin", sa.String(32)),
        sa.Column("registration_plate", sa.String(32)),
        sa.Column("make", sa.String(100)),
        sa.Column("model", sa.String(100)),
        sa.Column("year", sa.Integer()),
        sa.Column("last_service_at", sa.Date()),
        sa.Column("next_service_due_at", sa.Date()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("org_id", "vin", name="uq_vehicles_org_vin"),
        sa.UniqueConstraint("org_id", "registration_plate", name="uq_vehicles_org_registration"),
    )
    op.create_index("idx_vehicles_org_id", "vehicles", ["org_id"])
    op.create_index("idx_vehicles_customer_id", "vehicles", ["customer_id"])
    op.create_index("idx_vehicles_vin", "vehicles", ["vin"])
    op.create_index("idx_vehicles_registration", "vehicles", ["registration_plate"])

    op.create_table(
        "dashboard_queue",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("uuid_generate_v4()"),
        ),
        sa.Column(
            "org_id",
            UUID(as_uuid=True),
            sa.ForeignKey("organisations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "customer_id",
            UUID(as_uuid=True),
            sa.ForeignKey("customers.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "assigned_to_user_id",
            UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
        sa.Column("source_type", sa.String(32), nullable=False),
        sa.Column("source_id", UUID(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="open"),
        sa.Column("priority", sa.String(32), nullable=False, server_default="normal"),
        sa.Column("department", sa.String(100)),
        sa.Column("reason", sa.String(255)),
        sa.Column("summary", sa.Text()),
        sa.Column("tags", JSONB()),
        sa.Column("sentiment", sa.String(32)),
        sa.Column("opened_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("assigned_at", sa.DateTime(timezone=True)),
        sa.Column("resolved_at", sa.DateTime(timezone=True)),
        sa.Column("ignored_at", sa.DateTime(timezone=True)),
        sa.Column("metadata", JSONB()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True)),
    )
    op.create_index("idx_dashboard_queue_org_id", "dashboard_queue", ["org_id"])
    op.create_index("idx_dashboard_queue_customer_id", "dashboard_queue", ["customer_id"])
    op.create_index(
        "idx_dashboard_queue_assigned_to_user_id",
        "dashboard_queue",
        ["assigned_to_user_id"],
    )
    op.create_index("idx_dashboard_queue_source_type", "dashboard_queue", ["source_type"])
    op.create_index("idx_dashboard_queue_source_id", "dashboard_queue", ["source_id"])
    op.create_index("idx_dashboard_queue_status", "dashboard_queue", ["status"])
    op.create_index("idx_dashboard_queue_priority", "dashboard_queue", ["priority"])
    op.create_index("idx_dashboard_queue_department", "dashboard_queue", ["department"])
    op.create_index("idx_dashboard_queue_sentiment", "dashboard_queue", ["sentiment"])

    op.create_table(
        "calls",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("uuid_generate_v4()"),
        ),
        sa.Column(
            "org_id",
            UUID(as_uuid=True),
            sa.ForeignKey("organisations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "customer_id",
            UUID(as_uuid=True),
            sa.ForeignKey("customers.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "dashboard_queue_id",
            UUID(as_uuid=True),
            sa.ForeignKey("dashboard_queue.id", ondelete="SET NULL"),
        ),
        sa.Column("retell_call_id", sa.String(255), unique=True),
        sa.Column("from_number_e164", sa.String(32), nullable=False),
        sa.Column("to_number_e164", sa.String(32), nullable=False),
        sa.Column("direction", sa.String(32)),
        sa.Column("call_status", sa.String(64)),
        sa.Column("event_type", sa.String(64)),
        sa.Column("agent_id", sa.String(255)),
        sa.Column("agent_version", sa.Integer()),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("ended_at", sa.DateTime(timezone=True)),
        sa.Column("disconnection_reason", sa.String(255)),
        sa.Column("analysis_summary", sa.Text()),
        sa.Column("transcript_text", sa.Text()),
        sa.Column("transcript_json", JSONB()),
        sa.Column("audio_s3_key", sa.Text()),
        sa.Column("audio_s3_url", sa.Text()),
        sa.Column("audio_storage_status", sa.String(64)),
        sa.Column("recording_url_external", sa.Text()),
        sa.Column("dynamic_variables_snapshot", JSONB()),
        sa.Column("metadata", JSONB()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True)),
    )
    op.create_index("idx_calls_org_id", "calls", ["org_id"])
    op.create_index("idx_calls_customer_id", "calls", ["customer_id"])
    op.create_index("idx_calls_dashboard_queue_id", "calls", ["dashboard_queue_id"])
    op.create_index(
        "idx_calls_retell_call_id",
        "calls",
        ["retell_call_id"],
        unique=True,
    )
    op.create_index("idx_calls_from_number", "calls", ["from_number_e164"])
    op.create_index("idx_calls_to_number", "calls", ["to_number_e164"])
    op.create_index("idx_calls_agent_id", "calls", ["agent_id"])


def downgrade():
    op.drop_table("calls")
    op.drop_table("dashboard_queue")
    op.drop_table("vehicles")
    op.drop_table("customers")
    op.drop_table("organisation_phone_numbers")
