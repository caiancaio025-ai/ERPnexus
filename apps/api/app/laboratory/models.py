from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Column,
    Table,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    JSON,
    LargeBinary,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.models import Base


class LaboratoryCustomer(Base):
    __tablename__ = "laboratory_customers"
    __table_args__ = (
        UniqueConstraint("company_code", "document", name="uq_lab_customer_company_document"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    company_code: Mapped[str] = mapped_column(String(40), index=True)
    document: Mapped[str | None] = mapped_column(String(20), index=True)
    legal_name: Mapped[str] = mapped_column(String(180), index=True)
    serasa_color: Mapped[str | None] = mapped_column(String(10))
    serasa_checked_on: Mapped[date | None] = mapped_column(Date)
    quote_payment_terms: Mapped[str | None] = mapped_column(String(200))
    trade_name: Mapped[str | None] = mapped_column(String(180), index=True)
    state_registration: Mapped[str | None] = mapped_column(String(30))
    municipal_registration: Mapped[str | None] = mapped_column(String(30))
    phone: Mapped[str | None] = mapped_column(String(40))
    whatsapp: Mapped[str | None] = mapped_column(String(40))
    email: Mapped[str | None] = mapped_column(String(180), index=True)
    website: Mapped[str | None] = mapped_column(String(255))
    postal_code: Mapped[str | None] = mapped_column(String(12))
    address: Mapped[str | None] = mapped_column(String(220))
    address_number: Mapped[str | None] = mapped_column(String(30))
    complement: Mapped[str | None] = mapped_column(String(120))
    district: Mapped[str | None] = mapped_column(String(120))
    city: Mapped[str | None] = mapped_column(String(120))
    state: Mapped[str | None] = mapped_column(String(2))
    notes: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class LaboratoryTechnician(Base):
    __tablename__ = "laboratory_technicians"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_code: Mapped[str] = mapped_column(String(40), index=True)
    name: Mapped[str] = mapped_column(String(160), index=True)
    specialty: Mapped[str | None] = mapped_column(String(180))
    phone: Mapped[str | None] = mapped_column(String(40))
    email: Mapped[str | None] = mapped_column(String(180), index=True)
    color: Mapped[str | None] = mapped_column(String(12))
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class LaboratoryWorkflowOption(Base):
    __tablename__ = "laboratory_workflow_options"
    __table_args__ = (
        UniqueConstraint("kind", "code", name="uq_lab_workflow_option_kind_code"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(20), index=True)
    code: Mapped[str] = mapped_column(String(40), index=True)
    label: Mapped[str] = mapped_column(String(100))
    sort_order: Mapped[int] = mapped_column(Integer, default=0, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    is_system: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )



class LaboratoryArea(Base):
    __tablename__ = "laboratory_areas"
    __table_args__ = (UniqueConstraint("code", name="uq_laboratory_area_code"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(8), index=True)
    name: Mapped[str] = mapped_column(String(120))
    sort_order: Mapped[int] = mapped_column(Integer, default=0, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class LaboratoryRack(Base):
    __tablename__ = "laboratory_racks"
    __table_args__ = (
        UniqueConstraint("code", name="uq_laboratory_rack_code"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    area_id: Mapped[int] = mapped_column(
        ForeignKey("laboratory_areas.id", ondelete="RESTRICT"), index=True
    )
    code: Mapped[str] = mapped_column(String(12), index=True)
    name: Mapped[str] = mapped_column(String(120))
    position_prefix: Mapped[str] = mapped_column(String(4))
    rows: Mapped[int] = mapped_column(Integer, default=3)
    columns: Mapped[int] = mapped_column(Integer, default=2)
    layout_row: Mapped[int] = mapped_column(Integer, default=1)
    layout_column: Mapped[int] = mapped_column(Integer, default=1)
    layout_span: Mapped[int] = mapped_column(Integer, default=1)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class LaboratoryLocation(Base):
    __tablename__ = "laboratory_locations"
    __table_args__ = (UniqueConstraint("code", name="uq_laboratory_location_code"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    area_id: Mapped[int] = mapped_column(
        ForeignKey("laboratory_areas.id", ondelete="RESTRICT"), index=True
    )
    rack_id: Mapped[int | None] = mapped_column(
        ForeignKey("laboratory_racks.id", ondelete="RESTRICT"), index=True
    )
    code: Mapped[str] = mapped_column(String(8), index=True)
    name: Mapped[str] = mapped_column(String(120))
    sort_order: Mapped[int] = mapped_column(Integer, default=0, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class LaboratoryEquipment(Base):
    __tablename__ = "laboratory_equipment"
    __table_args__ = (
        UniqueConstraint(
            "company_code", "serial_normalized", name="uq_laboratory_equipment_company_serial"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    company_code: Mapped[str] = mapped_column(String(40), index=True)
    customer_id: Mapped[int | None] = mapped_column(
        ForeignKey("laboratory_customers.id"), index=True
    )
    customer_name: Mapped[str] = mapped_column(String(180), index=True)
    serial_number: Mapped[str | None] = mapped_column(String(120))
    serial_normalized: Mapped[str | None] = mapped_column(String(120), index=True)
    manufacturer: Mapped[str | None] = mapped_column(String(120), index=True)
    model: Mapped[str | None] = mapped_column(String(160), index=True)
    equipment_type: Mapped[str | None] = mapped_column(String(120), index=True)
    power: Mapped[str | None] = mapped_column(String(80))
    voltage: Mapped[str | None] = mapped_column(String(80))
    notes: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


work_order_team = Table(
    "laboratory_work_order_team", Base.metadata,
    Column("work_order_id", ForeignKey("laboratory_work_orders.id", ondelete="CASCADE"), primary_key=True),
    Column("technician_id", ForeignKey("laboratory_technicians.id"), primary_key=True, index=True),
)


class LaboratoryWorkOrder(Base):
    __tablename__ = "laboratory_work_orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    number: Mapped[str] = mapped_column(String(30), unique=True, index=True)
    company_code: Mapped[str] = mapped_column(String(40), index=True)
    equipment_id: Mapped[int] = mapped_column(ForeignKey("laboratory_equipment.id"), index=True)
    customer_id: Mapped[int | None] = mapped_column(
        ForeignKey("laboratory_customers.id"), index=True
    )
    customer_name: Mapped[str] = mapped_column(String(180), index=True)
    equipment_serial: Mapped[str | None] = mapped_column(String(120), index=True)
    status: Mapped[str] = mapped_column(String(40), default="received", index=True)
    priority: Mapped[str] = mapped_column(String(20), default="normal", index=True)
    reported_defect: Mapped[str] = mapped_column(Text)
    entry_condition: Mapped[str | None] = mapped_column(Text)
    accessories_received: Mapped[str | None] = mapped_column(Text)
    assigned_technician_id: Mapped[int | None] = mapped_column(
        ForeignKey("laboratory_technicians.id"), index=True
    )
    opened_at: Mapped[date] = mapped_column(Date, index=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    invoiced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    internal_notes: Mapped[str | None] = mapped_column(Text)
    customer_notes: Mapped[str | None] = mapped_column(Text)
    entry_invoice: Mapped[str | None] = mapped_column(String(80), index=True)
    entry_invoice_2: Mapped[str | None] = mapped_column(String(80), index=True)
    entry_invoice_3: Mapped[str | None] = mapped_column(String(80), index=True)
    entry_invoice_access_key: Mapped[str | None] = mapped_column(String(44), index=True)
    exit_invoice: Mapped[str | None] = mapped_column(String(80), index=True)
    exit_invoice_2: Mapped[str | None] = mapped_column(String(80), index=True)
    exit_invoice_3: Mapped[str | None] = mapped_column(String(80), index=True)
    exit_invoice_access_key: Mapped[str | None] = mapped_column(String(44), index=True)
    warranty_invoice: Mapped[str | None] = mapped_column(String(80), index=True)
    warranty_invoice_2: Mapped[str | None] = mapped_column(String(80), index=True)
    warranty_invoice_3: Mapped[str | None] = mapped_column(String(80), index=True)
    warranty_entry_invoice_1: Mapped[str | None] = mapped_column(String(80), index=True)
    warranty_entry_invoice_2: Mapped[str | None] = mapped_column(String(80), index=True)
    warranty_entry_invoice_3: Mapped[str | None] = mapped_column(String(80), index=True)
    warranty_exit_invoice_1: Mapped[str | None] = mapped_column(String(80), index=True)
    warranty_exit_invoice_2: Mapped[str | None] = mapped_column(String(80), index=True)
    warranty_exit_invoice_3: Mapped[str | None] = mapped_column(String(80), index=True)
    warranty_entry_invoice_access_key_1: Mapped[str | None] = mapped_column(String(44), nullable=True)
    warranty_entry_invoice_access_key_2: Mapped[str | None] = mapped_column(String(44), nullable=True)
    warranty_entry_invoice_access_key_3: Mapped[str | None] = mapped_column(String(44), nullable=True)
    warranty_exit_invoice_access_key_1: Mapped[str | None] = mapped_column(String(44), nullable=True)
    warranty_exit_invoice_access_key_2: Mapped[str | None] = mapped_column(String(44), nullable=True)
    warranty_exit_invoice_access_key_3: Mapped[str | None] = mapped_column(String(44), nullable=True)
    is_inactive: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False, index=True)
    inactivated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    inactivated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    inactivation_reason: Mapped[str | None] = mapped_column(String(500))
    storage_location: Mapped[str | None] = mapped_column(String(8), index=True)
    analysis_description: Mapped[str | None] = mapped_column(Text)
    suggested_part_value: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    analysis_confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    analysis_confirmed_by: Mapped[str | None] = mapped_column(String(255))
    parts_cost: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    quoted_value: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    approved_value: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    tracking_token: Mapped[str | None] = mapped_column(String(32), unique=True, index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    is_cancelled: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    equipment: Mapped[LaboratoryEquipment] = relationship(lazy="joined")
    additional_technicians: Mapped[list[LaboratoryTechnician]] = relationship(
        secondary=work_order_team, lazy="selectin", order_by=LaboratoryTechnician.id,
    )

    @property
    def additional_technician_ids(self) -> list[int]:
        return [member.id for member in self.additional_technicians]

    technician: Mapped[LaboratoryTechnician | None] = relationship(lazy="joined")
    history: Mapped[list["LaboratoryStatusHistory"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="LaboratoryStatusHistory.created_at"
    )
    quotes: Mapped[list["LaboratoryQuote"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="LaboratoryQuote.revision.desc()"
    )
    documents: Mapped[list["LaboratoryDocument"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin"
    )
    substatuses: Mapped[list["LaboratoryWorkOrderSubstatus"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin"
    )
    location_history: Mapped[list["LaboratoryLocationHistory"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="LaboratoryLocationHistory.assigned_at"
    )


class LaboratoryLocationHistory(Base):
    __tablename__ = "laboratory_location_history"

    id: Mapped[int] = mapped_column(primary_key=True)
    work_order_id: Mapped[int] = mapped_column(
        ForeignKey("laboratory_work_orders.id", ondelete="CASCADE"), index=True
    )
    location: Mapped[str] = mapped_column(String(8), index=True)
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    changed_by: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)


class LaboratoryStatusHistory(Base):
    __tablename__ = "laboratory_status_history"

    id: Mapped[int] = mapped_column(primary_key=True)
    work_order_id: Mapped[int] = mapped_column(
        ForeignKey("laboratory_work_orders.id", ondelete="CASCADE"), index=True
    )
    previous_status: Mapped[str | None] = mapped_column(String(40))
    new_status: Mapped[str] = mapped_column(String(40), index=True)
    note: Mapped[str | None] = mapped_column(String(500))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class LaboratoryReleaseEvent(Base):
    __tablename__ = "laboratory_release_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    work_order_id: Mapped[int] = mapped_column(
        ForeignKey("laboratory_work_orders.id", ondelete="CASCADE"), index=True
    )
    technician_id: Mapped[int | None] = mapped_column(
        ForeignKey("laboratory_technicians.id", ondelete="SET NULL"), nullable=True, index=True
    )
    technician_name: Mapped[str | None] = mapped_column(String(160))
    released_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
    released_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    previous_status: Mapped[str | None] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class LaboratoryAuditEvent(Base):
    __tablename__ = "laboratory_audit_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    work_order_id: Mapped[int | None] = mapped_column(
        ForeignKey("laboratory_work_orders.id", ondelete="SET NULL"), index=True
    )
    action: Mapped[str] = mapped_column(String(50), index=True)
    description: Mapped[str] = mapped_column(String(500))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class LaboratoryWorkOrderSubstatus(Base):
    __tablename__ = "laboratory_work_order_substatuses"
    __table_args__ = (
        UniqueConstraint("work_order_id", "code", name="uq_lab_work_order_substatus_code"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    work_order_id: Mapped[int] = mapped_column(
        ForeignKey("laboratory_work_orders.id", ondelete="CASCADE"), index=True
    )
    code: Mapped[str] = mapped_column(String(40), index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )



class LaboratoryMechanicalPaintingDispatch(Base):
    __tablename__ = "laboratory_mechanical_painting_dispatches"

    id: Mapped[int] = mapped_column(primary_key=True)
    work_order_id: Mapped[int] = mapped_column(
        ForeignKey("laboratory_work_orders.id", ondelete="CASCADE"), index=True
    )
    status: Mapped[str] = mapped_column(String(20), default="draft", index=True)
    provider: Mapped[str | None] = mapped_column(String(180))
    notes: Mapped[str | None] = mapped_column(Text)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    returned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    sent_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    returned_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class LaboratoryMechanicalPaintingItem(Base):
    __tablename__ = "laboratory_mechanical_painting_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    dispatch_id: Mapped[int] = mapped_column(
        ForeignKey("laboratory_mechanical_painting_dispatches.id", ondelete="CASCADE"),
        index=True,
    )
    position: Mapped[int] = mapped_column(Integer, default=1)
    description: Mapped[str] = mapped_column(String(300))
    returned: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    return_note: Mapped[str | None] = mapped_column(String(300))
    returned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class LaboratoryMechanicalPaintingPhoto(Base):
    __tablename__ = "laboratory_mechanical_painting_photos"
    __table_args__ = (
        UniqueConstraint("dispatch_id", "document_id", name="uq_lab_mech_paint_photo_document"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    dispatch_id: Mapped[int] = mapped_column(
        ForeignKey("laboratory_mechanical_painting_dispatches.id", ondelete="CASCADE"),
        index=True,
    )
    document_id: Mapped[int] = mapped_column(
        ForeignKey("laboratory_documents.id", ondelete="RESTRICT"), index=True
    )
    # Nulo somente para fotos historicas do controle, sem vinculo por peca.
    item_id: Mapped[int | None] = mapped_column(
        ForeignKey("laboratory_mechanical_painting_items.id", ondelete="RESTRICT"),
        nullable=True, index=True,
    )
    phase: Mapped[str] = mapped_column(String(20), default="outbound", index=True)
    position: Mapped[int] = mapped_column(Integer, default=1)
    caption: Mapped[str | None] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class LaboratoryQuote(Base):
    __tablename__ = "laboratory_quotes"
    email_history: Mapped[dict | None] = mapped_column(JSON)
    emailed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    issued_simple_pdf: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
    issued_customer_id: Mapped[int | None] = mapped_column(Integer)
    issued_pdf: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
    payment_terms_fixed: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    __table_args__ = (
        UniqueConstraint("work_order_id", "revision", name="uq_lab_quote_work_order_revision"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    work_order_id: Mapped[int] = mapped_column(
        ForeignKey("laboratory_work_orders.id", ondelete="CASCADE"), index=True
    )
    revision: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(30), default="draft", index=True)
    service_code: Mapped[str] = mapped_column(String(50), default="3312102 / 14.01")
    technical_report: Mapped[str] = mapped_column(Text)
    services_description: Mapped[str | None] = mapped_column(Text)
    delivery_days: Mapped[int] = mapped_column(Integer, default=20)
    billing_days: Mapped[int] = mapped_column(Integer, default=21)
    billing_terms: Mapped[str | None] = mapped_column(String(200))
    warranty_months: Mapped[int] = mapped_column(Integer, default=3)
    warranty_terms: Mapped[str | None] = mapped_column(String(200))
    payment_terms: Mapped[str] = mapped_column(String(500))
    validity_days: Mapped[int] = mapped_column(Integer, default=30)
    return_condition: Mapped[str] = mapped_column(String(500))
    consumer_clause: Mapped[str] = mapped_column(Text)
    supply_clause: Mapped[str] = mapped_column(Text)
    estimate_clause: Mapped[str] = mapped_column(Text)
    discount_type: Mapped[str] = mapped_column(String(20), default="none")
    discount_value: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0)
    subtotal: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0)
    total: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0)
    company_snapshot: Mapped[str | None] = mapped_column(Text)
    emitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    items: Mapped[list["LaboratoryQuoteItem"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="LaboratoryQuoteItem.position"
    )
    photos: Mapped[list["LaboratoryQuotePhoto"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="LaboratoryQuotePhoto.position"
    )


class LaboratoryQuoteItem(Base):
    __tablename__ = "laboratory_quote_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    quote_id: Mapped[int] = mapped_column(
        ForeignKey("laboratory_quotes.id", ondelete="CASCADE"), index=True
    )
    position: Mapped[int] = mapped_column(Integer, default=1)
    description: Mapped[str] = mapped_column(String(500))
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), default=1)
    unit_value: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class LaboratoryQuotePhoto(Base):
    __tablename__ = "laboratory_quote_photos"
    __table_args__ = (
        UniqueConstraint("quote_id", "document_id", name="uq_lab_quote_photo_document"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    quote_id: Mapped[int] = mapped_column(
        ForeignKey("laboratory_quotes.id", ondelete="CASCADE"), index=True
    )
    document_id: Mapped[int] = mapped_column(
        ForeignKey("laboratory_documents.id", ondelete="RESTRICT"), index=True
    )
    position: Mapped[int] = mapped_column(Integer, default=1)
    caption: Mapped[str | None] = mapped_column(String(300))
    document: Mapped["LaboratoryDocument"] = relationship(lazy="joined")


class LaboratoryScan(Base):
    __tablename__ = "laboratory_scans"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    secret_hash: Mapped[str] = mapped_column(String(64))
    work_order_id: Mapped[int | None] = mapped_column(ForeignKey("laboratory_work_orders.id", ondelete="CASCADE"))
    customer_id: Mapped[int | None] = mapped_column(ForeignKey("laboratory_customers.id", ondelete="CASCADE"))
    document_fields: Mapped[dict | None] = mapped_column(JSON)
    __table_args__ = (CheckConstraint("(work_order_id IS NULL) <> (customer_id IS NULL)", name="ck_scan_single_target"),)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    category: Mapped[str] = mapped_column(String(40))
    state: Mapped[str] = mapped_column(String(16))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class LaboratoryDocument(Base):
    __tablename__ = "laboratory_documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    work_order_id: Mapped[int] = mapped_column(
        ForeignKey("laboratory_work_orders.id", ondelete="CASCADE"), index=True
    )
    category: Mapped[str] = mapped_column(String(40), default="general", index=True)
    original_name: Mapped[str] = mapped_column(String(255))
    storage_path: Mapped[str] = mapped_column(String(1000))
    mime_type: Mapped[str] = mapped_column(String(100))
    size_bytes: Mapped[int] = mapped_column(Integer)
    checksum_sha256: Mapped[str] = mapped_column(String(64), index=True)
    uploaded_by: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class LaboratoryQuoteGroup(Base):
    """Identidade permanente de um orçamento conjunto, independentemente da revisão."""
    __tablename__ = "laboratory_quote_groups"
    payment_terms_fixed: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    __table_args__ = (UniqueConstraint("created_by", "creation_key", name="uq_lab_quote_group_creation_key"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(50), unique=True)
    company_code: Mapped[str] = mapped_column(String(40), index=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("laboratory_customers.id", ondelete="RESTRICT"), index=True)
    customer_name: Mapped[str] = mapped_column(String(180))
    creation_key: Mapped[str | None] = mapped_column(String(128))
    creation_fingerprint: Mapped[str] = mapped_column(String(64))
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class LaboratoryGroupedQuote(Base):
    __tablename__ = "laboratory_grouped_quotes"
    email_history: Mapped[dict | None] = mapped_column(JSON)
    emailed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        UniqueConstraint("group_id", "revision", name="uq_lab_grouped_quote_revision"),
        CheckConstraint("revision > 0 AND version > 0", name="ck_lab_grouped_quote_version"),
        CheckConstraint("status IN ('draft','emitted')", name="ck_lab_grouped_quote_status"),
        CheckConstraint("subtotal >= 0 AND discount_amount >= 0 AND total >= 0 AND total = subtotal - discount_amount", name="ck_lab_grouped_quote_totals"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("laboratory_quote_groups.id", ondelete="RESTRICT"), index=True)
    revision: Mapped[int] = mapped_column(Integer)
    version: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(20), default="draft", index=True)
    # Validação tipada é feita pelo contrato HTTP antes de persistir o cabeçalho.
    content: Mapped[dict] = mapped_column(JSON)
    subtotal: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0)
    discount_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0)
    total: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0)
    document_snapshot: Mapped[dict | None] = mapped_column(JSON)
    pdf_content: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
    pdf_sha256: Mapped[str | None] = mapped_column(String(64))
    emitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    group: Mapped[LaboratoryQuoteGroup] = relationship(lazy="joined")
    work_orders: Mapped[list["LaboratoryGroupedQuoteWorkOrder"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="LaboratoryGroupedQuoteWorkOrder.position",
    )
    items: Mapped[list["LaboratoryGroupedQuoteItem"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="LaboratoryGroupedQuoteItem.position",
        foreign_keys="LaboratoryGroupedQuoteItem.quote_id",
    )


class LaboratoryGroupedQuoteWorkOrder(Base):
    __tablename__ = "laboratory_grouped_quote_work_orders"
    __table_args__ = (
        UniqueConstraint("quote_id", "work_order_id", name="uq_lab_grouped_quote_os"),
        UniqueConstraint("quote_id", "position", name="uq_lab_grouped_quote_os_position"),
        CheckConstraint("position > 0", name="ck_lab_grouped_quote_os_position"),
        CheckConstraint("subtotal >= 0 AND discount_amount >= 0 AND total >= 0 AND total = subtotal - discount_amount", name="ck_lab_grouped_quote_os_totals"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    quote_id: Mapped[int] = mapped_column(ForeignKey("laboratory_grouped_quotes.id", ondelete="CASCADE"), index=True)
    work_order_id: Mapped[int] = mapped_column(ForeignKey("laboratory_work_orders.id", ondelete="RESTRICT"), index=True)
    position: Mapped[int] = mapped_column(Integer)
    subtotal: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    discount_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    total: Mapped[Decimal] = mapped_column(Numeric(14, 2))


class LaboratoryGroupedQuoteItem(Base):
    __tablename__ = "laboratory_grouped_quote_items"
    __table_args__ = (
        ForeignKeyConstraint(
            ["quote_id", "work_order_id"],
            ["laboratory_grouped_quote_work_orders.quote_id", "laboratory_grouped_quote_work_orders.work_order_id"],
            ondelete="CASCADE", name="fk_lab_grouped_quote_item_os",
        ),
        UniqueConstraint("quote_id", "position", name="uq_lab_grouped_quote_item_position"),
        CheckConstraint("position > 0 AND quantity > 0 AND unit_value >= 0", name="ck_lab_grouped_quote_item_values"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    quote_id: Mapped[int] = mapped_column(ForeignKey("laboratory_grouped_quotes.id", ondelete="CASCADE"), index=True)
    work_order_id: Mapped[int] = mapped_column(Integer, index=True)
    position: Mapped[int] = mapped_column(Integer)
    description: Mapped[str] = mapped_column(String(500))
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3))
    unit_value: Mapped[Decimal] = mapped_column(Numeric(14, 2))
