"""Autorizações temporárias para o scanner do computador do operador."""
from datetime import UTC, date, datetime, timedelta
from hashlib import sha256
from secrets import compare_digest, token_urlsafe
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Header, HTTPException, UploadFile
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.access import user_has_module
from pydantic import BaseModel, Field
from app.customers.router import _customer_or_404, upload_document as upload_customer_document
from app.auth.dependencies import require_any_module, require_module
from app.auth.models import User
from app.core.db import get_db
from app.laboratory.models import LaboratoryScan
from app.laboratory.router import _work_order_or_404, upload_document

router = APIRouter(prefix="/laboratory")
Db = Annotated[AsyncSession, Depends(get_db)]
Operator = Annotated[User, Depends(require_module("laboratorio"))]
CustomerOperator = Annotated[User, Depends(require_any_module("laboratorio", "comercial", "financeiro"))]


class CaptureFields(BaseModel):
    category: Literal["nfe", "nfse", "nfd", "quote", "purchase_order", "contract", "other"]
    reference_number: str | None = Field(default=None, max_length=120)
    issue_date: date | None = None
    expiration_date: date | None = None
    notes: str | None = None


Auth = Annotated[str, Header(alias="Authorization")]
Category = Literal["nf_entrada", "nf_saida", "nfse", "canhoto"]


@router.post("/work-orders/{order_id}/scans")
async def start_scan(order_id: int, category: Category, db: Db, user: Operator):
    order = await _work_order_or_404(db, order_id)
    if order.is_inactive:
        raise HTTPException(409, "A OS está inativa.")
    return await create_scan(db, user, category, work_order_id=order.id)


@router.post("/customers/{customer_id}/scans")
async def start_customer_scan(customer_id: int, fields: CaptureFields, db: Db, user: CustomerOperator):
    await _customer_or_404(db, customer_id)
    return await create_scan(db, user, fields.category, customer_id=customer_id,
                             document_fields=fields.model_dump(mode="json", exclude={"category"}, exclude_none=True))


async def create_scan(db, user, category, **target):
    now = datetime.now(UTC)
    await db.execute(delete(LaboratoryScan).where(LaboratoryScan.expires_at < now - timedelta(hours=1)))
    token = token_urlsafe(32)
    job = LaboratoryScan(id=uuid4().hex, secret_hash=sha256(token.encode()).hexdigest(),
                         category=category, user_id=user.id, **target,
                         state="pending", expires_at=now + timedelta(minutes=5))
    db.add(job)
    await db.commit()
    return {"id": job.id, "token": token}


async def scan_job(db, job_id, *, lock=False):
    query = select(LaboratoryScan).where(LaboratoryScan.id == job_id)
    job = await db.scalar(query.with_for_update() if lock else query)
    if not job or job.expires_at < datetime.now(UTC):
        raise HTTPException(410, "Captura expirada. Inicie outra digitalização.")
    return job


@router.get("/scans/{job_id}")
async def scan_status(job_id: str, db: Db, user: CustomerOperator):
    job = await scan_job(db, job_id)
    if job.user_id != user.id:
        raise HTTPException(404)
    return {"state": job.state}


@router.delete("/scans/{job_id}")
async def cancel_scan(job_id: str, db: Db, user: CustomerOperator):
    job = await scan_job(db, job_id, lock=True)
    if job.user_id != user.id:
        raise HTTPException(404)
    if job.state == "pending":
        job.state = "cancelled"
        await db.commit()
    return {"state": job.state}


async def authorized_capture(db, job_id, authorization):
    job = await scan_job(db, job_id, lock=True)
    scheme, _, value = authorization.partition(" ")
    if scheme != "Bearer" or not compare_digest(sha256(value.encode()).hexdigest(), job.secret_hash):
        raise HTTPException(403)
    return job


@router.post("/scans/{job_id}/failed")
async def failed_scan(job_id: str, db: Db, authorization: Auth):
    job = await authorized_capture(db, job_id, authorization)
    if job.state == "pending":
        job.state = "failed"
        await db.commit()
    return {"state": job.state}


@router.post("/scans/{job_id}/image")
async def receive_scan(job_id: str, db: Db, authorization: Auth, file: Annotated[UploadFile, File()]):
    job = await authorized_capture(db, job_id, authorization)
    if job.state == "complete":
        return {"state": "complete"}
    if job.state != "pending":
        raise HTTPException(409, "Captura encerrada.")
    user = await db.get(User, job.user_id)
    modules = ("laboratorio", "comercial", "financeiro") if job.customer_id is not None else ("laboratorio",)
    if not user or not user.is_active or not any(user_has_module(user.role, user.modules, m) for m in modules):
        raise HTTPException(403)
    if job.customer_id is not None:
        fields = CaptureFields(category=job.category, **(job.document_fields or {}))
        job.state = "complete"
        await upload_customer_document(job.customer_id, file, fields.category, db, user,
                                       fields.reference_number, fields.issue_date, fields.expiration_date, fields.notes)
        return {"state": "complete"}
    order = await _work_order_or_404(db, job.work_order_id, for_update=True)
    if order.is_inactive:
        raise HTTPException(409, "A OS está inativa.")
    job.state = "complete"
    # O anexo e o encerramento da captura são gravados no mesmo commit.
    await upload_document(order.id, file, job.category, user, db)
    return {"state": "complete"}
