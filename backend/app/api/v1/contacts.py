import uuid

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.contact import ContactCreate, ContactOut, ContactUpdate
from app.services.contact_service import (
    add_contact,
    delete_contact_for_user,
    get_contact_for_user,
    list_user_contacts,
    update_contact_for_user,
)

router = APIRouter(prefix="/contacts", tags=["Contacts"])


@router.get(
    "",
    response_model=list[ContactOut],
    summary="List current user's contacts",
)
def list_contacts(
    q: str = Query(default="", max_length=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ContactOut]:
    """Return contacts owned by the authenticated user, optionally filtered by query."""
    return list_user_contacts(db, current_user, search=q)


@router.post(
    "",
    response_model=ContactOut,
    status_code=status.HTTP_201_CREATED,
    summary="Add a contact to the current user's address book",
)
def create_contact(
    payload: ContactCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ContactOut:
    """Create a new contact link owned by the authenticated user."""
    return add_contact(db, current_user, payload)


@router.get(
    "/{contact_id}",
    response_model=ContactOut,
    summary="Get a contact by ID (owner or admin only)",
)
def get_contact(
    contact_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ContactOut:
    """Retrieve a single contact after validating ownership."""
    return get_contact_for_user(db, contact_id, current_user)


@router.patch(
    "/{contact_id}",
    response_model=ContactOut,
    summary="Update a contact (owner or admin only)",
)
def update_contact(
    contact_id: uuid.UUID,
    payload: ContactUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ContactOut:
    """Update nickname, favorite, or blocked status after validating ownership."""
    return update_contact_for_user(db, contact_id, current_user, payload)


@router.delete(
    "/{contact_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a contact (owner or admin only)",
)
def delete_contact(
    contact_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Delete a contact after validating ownership."""
    delete_contact_for_user(db, contact_id, current_user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
