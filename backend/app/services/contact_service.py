import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.deps import ensure_owner_or_admin
from app.models.contact import Contact
from app.models.report import UserReport
from app.models.user import User
from app.schemas.contact import ContactCreate, ContactOut, ContactUpdate
from app.schemas.user import BlockStatusOut, UserReportCreate, UserReportOut
from app.services.user_service import to_user_summary


def _contact_to_out(contact: Contact) -> ContactOut:
    return ContactOut(
        id=contact.id,
        owner_id=contact.owner_id,
        contact_user_id=contact.contact_user_id,
        nickname=contact.nickname,
        is_favorite=contact.is_favorite,
        is_blocked=contact.is_blocked,
        created_at=contact.created_at,
        contact_user=to_user_summary(contact.contact_user),
    )


def list_user_contacts(
    db: Session, owner: User, search: str = ""
) -> list[ContactOut]:
    stmt = (
        select(Contact)
        .options(
            joinedload(Contact.contact_user).joinedload(User.language_preference)
        )
        .where(Contact.owner_id == owner.id)
        .order_by(Contact.is_favorite.desc(), Contact.created_at.desc())
    )
    contacts = db.scalars(stmt).unique().all()
    needle = search.strip().lower()
    if needle:
        contacts = [
            c
            for c in contacts
            if needle in c.contact_user.full_name.lower()
            or needle in c.contact_user.username.lower()
            or (c.nickname and needle in c.nickname.lower())
        ]
    return [_contact_to_out(c) for c in contacts]


def add_contact(
    db: Session, owner: User, payload: ContactCreate
) -> ContactOut:
    if payload.contact_user_id == owner.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot add yourself as a contact.",
        )

    target_user = db.get(User, payload.contact_user_id)
    if target_user is None or not target_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Target user not found.",
        )

    existing = db.scalar(
        select(Contact).where(
            Contact.owner_id == owner.id,
            Contact.contact_user_id == payload.contact_user_id,
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This user is already in your contacts.",
        )

    contact = Contact(
        owner_id=owner.id,
        contact_user_id=payload.contact_user_id,
        nickname=payload.nickname.strip() if payload.nickname else None,
        is_favorite=payload.is_favorite,
    )
    db.add(contact)
    db.commit()

    loaded = db.scalar(
        select(Contact)
        .options(
            joinedload(Contact.contact_user).joinedload(User.language_preference)
        )
        .where(Contact.id == contact.id)
    )
    assert loaded is not None
    return _contact_to_out(loaded)


def get_contact_for_user(
    db: Session, contact_id: uuid.UUID, current_user: User
) -> ContactOut:
    contact = db.scalar(
        select(Contact)
        .options(
            joinedload(Contact.contact_user).joinedload(User.language_preference)
        )
        .where(Contact.id == contact_id)
    )
    if contact is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Contact not found.",
        )
    ensure_owner_or_admin(contact.owner_id, current_user)
    return _contact_to_out(contact)


def update_contact_for_user(
    db: Session, contact_id: uuid.UUID, current_user: User, payload: ContactUpdate
) -> ContactOut:
    contact = db.scalar(
        select(Contact)
        .options(
            joinedload(Contact.contact_user).joinedload(User.language_preference)
        )
        .where(Contact.id == contact_id)
    )
    if contact is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Contact not found.",
        )
    ensure_owner_or_admin(contact.owner_id, current_user)

    if payload.nickname is not None:
        contact.nickname = payload.nickname.strip() or None
    if payload.is_favorite is not None:
        contact.is_favorite = payload.is_favorite
    if payload.is_blocked is not None:
        contact.is_blocked = payload.is_blocked

    db.add(contact)
    db.commit()
    db.refresh(contact)
    return _contact_to_out(contact)


def delete_contact_for_user(
    db: Session, contact_id: uuid.UUID, current_user: User
) -> None:
    contact = db.get(Contact, contact_id)
    if contact is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Contact not found.",
        )
    ensure_owner_or_admin(contact.owner_id, current_user)
    db.delete(contact)
    db.commit()


def set_user_block_status(
    db: Session, owner: User, target_user_id: uuid.UUID, blocked: bool
) -> BlockStatusOut:
    """Block or unblock another user (auto-creating a contact record if absent)."""
    if target_user_id == owner.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot block or unblock yourself.",
        )

    target_user = db.get(User, target_user_id)
    if target_user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Target user not found.",
        )

    contact = db.scalar(
        select(Contact).where(
            Contact.owner_id == owner.id,
            Contact.contact_user_id == target_user_id,
        )
    )
    if contact is None:
        contact = Contact(
            owner_id=owner.id,
            contact_user_id=target_user_id,
            is_blocked=blocked,
        )
    else:
        contact.is_blocked = blocked
    db.add(contact)
    db.commit()
    return BlockStatusOut(user_id=target_user_id, is_blocked=blocked)


def submit_user_report(
    db: Session, reporter: User, payload: UserReportCreate
) -> UserReportOut:
    """Submit a safety report against another user and optionally block them."""
    if payload.reported_user_id == reporter.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot report yourself.",
        )
    target = db.get(User, payload.reported_user_id)
    if target is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Reported user not found.",
        )

    report = UserReport(
        reporter_id=reporter.id,
        reported_user_id=payload.reported_user_id,
        call_session_id=payload.call_session_id,
        reason=payload.reason.strip(),
        details=payload.details.strip() if payload.details else None,
        status="submitted",
    )
    db.add(report)
    db.commit()
    db.refresh(report)

    if payload.also_block:
        set_user_block_status(db, reporter, payload.reported_user_id, True)

    return UserReportOut.model_validate(report)
