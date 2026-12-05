import secrets
import uuid
from typing import Literal

from fastapi import APIRouter, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select

from app.config import ALLOWED_UPLOAD_TYPES, settings
from app.database import utcnow
from app.deps import ClaimantUser, CurrentUser, DbSession
from app.models import Claim, ClaimDocument, ClaimHistory, ClaimStatus, Role, User
from app.schemas import ClaimCreate, ClaimDetail, ClaimSummary, DocumentOut
from app.workflow import OPEN_STATUSES

router = APIRouter(prefix="/claims", tags=["claims"])

QueueView = Literal["unassigned", "mine", "awaiting_claimant", "assessment", "all"]


def get_visible_claim(db, claim_id: uuid.UUID, user: User) -> Claim:
    """Claimants only ever see their own claims; anything else looks like it doesn't exist."""
    claim = db.get(Claim, claim_id)
    if claim is None or (user.role == Role.CLAIMANT and claim.claimant_id != user.id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Claim not found")
    return claim


def to_detail(claim: Claim, viewer: User) -> ClaimDetail:
    detail = ClaimDetail.model_validate(claim)
    if viewer.role != Role.STAFF:
        detail = detail.model_copy(
            update={
                "history": [h for h in detail.history if not h.internal],
                "assigned_to": None,
                "estimated_liability": None,
                "assessment_notes": None,
                "assessed_at": None,
                "decided_by": None,
            }
        )
    return detail


def new_reference(db) -> str:
    while True:
        ref = f"CLM-{utcnow():%Y%m%d}-{secrets.token_hex(2).upper()}"
        if db.scalar(select(Claim.id).where(Claim.reference == ref)) is None:
            return ref


@router.post("", response_model=ClaimDetail, status_code=201)
def submit_claim(body: ClaimCreate, user: ClaimantUser, db: DbSession):
    claim = Claim(reference=new_reference(db), claimant_id=user.id, status=ClaimStatus.SUBMITTED, **body.model_dump())
    db.add(claim)
    db.flush()
    db.add(ClaimHistory(claim_id=claim.id, actor_id=user.id, action="Claim submitted", to_status=ClaimStatus.SUBMITTED))
    db.commit()
    db.refresh(claim)
    return to_detail(claim, user)


@router.get("", response_model=list[ClaimSummary])
def list_claims(user: CurrentUser, db: DbSession, view: QueueView = "all"):
    stmt = select(Claim).order_by(Claim.submitted_at.desc())
    if user.role == Role.CLAIMANT:
        stmt = stmt.where(Claim.claimant_id == user.id)  # claimants: own claims only, view ignored
    elif view == "unassigned":
        stmt = stmt.where(Claim.assigned_to_id.is_(None), Claim.status.in_(OPEN_STATUSES)).order_by(None).order_by(
            Claim.submitted_at
        )
    elif view == "mine":
        stmt = stmt.where(Claim.assigned_to_id == user.id, Claim.status.in_(OPEN_STATUSES))
    elif view == "awaiting_claimant":
        stmt = stmt.where(Claim.status == ClaimStatus.INFORMATION_REQUIRED)
    elif view == "assessment":
        stmt = stmt.where(Claim.status == ClaimStatus.ASSESSMENT)
    return db.scalars(stmt).all()


@router.get("/{claim_id}", response_model=ClaimDetail)
def get_claim(claim_id: uuid.UUID, user: CurrentUser, db: DbSession):
    return to_detail(get_visible_claim(db, claim_id, user), user)


@router.post("/{claim_id}/documents", response_model=DocumentOut, status_code=201)
async def upload_document(claim_id: uuid.UUID, file: UploadFile, user: CurrentUser, db: DbSession):
    claim = get_visible_claim(db, claim_id, user)
    if claim.status not in OPEN_STATUSES:
        raise HTTPException(status.HTTP_409_CONFLICT, "Documents cannot be added to a closed claim")
    if user.role == Role.STAFF and claim.assigned_to_id != user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the assigned staff member can add documents")

    ext = ALLOWED_UPLOAD_TYPES.get(file.content_type or "")
    if ext is None:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Allowed file types: PDF, JPEG, PNG, TXT")
    data = await file.read(settings.max_upload_bytes + 1)
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "File is larger than 10 MB")
    if not data:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "File is empty")

    # Stored under a random name outside any public folder; served only via the endpoint below.
    storage_key = f"{uuid.uuid4().hex}{ext}"
    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    (settings.storage_dir / storage_key).write_bytes(data)

    filename = (file.filename or "document").replace("\\", "/").rsplit("/", 1)[-1][:255]
    doc = ClaimDocument(
        claim_id=claim.id,
        uploaded_by_id=user.id,
        original_filename=filename,
        content_type=file.content_type,
        size_bytes=len(data),
        storage_key=storage_key,
    )
    db.add(doc)
    db.add(ClaimHistory(claim_id=claim.id, actor_id=user.id, action="Document uploaded", note=filename))
    db.commit()
    db.refresh(doc)
    return doc


@router.get("/{claim_id}/documents/{doc_id}")
def download_document(claim_id: uuid.UUID, doc_id: uuid.UUID, user: CurrentUser, db: DbSession):
    claim = get_visible_claim(db, claim_id, user)
    doc = db.get(ClaimDocument, doc_id)
    if doc is None or doc.claim_id != claim.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found")
    return FileResponse(
        settings.storage_dir / doc.storage_key, media_type=doc.content_type, filename=doc.original_filename
    )
