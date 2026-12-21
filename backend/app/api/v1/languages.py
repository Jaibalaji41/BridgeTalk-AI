from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.language import Language
from app.schemas.language import LanguageOut
from app.services.language_catalog import ensure_languages_seeded

router = APIRouter(prefix="/languages", tags=["Languages"])


@router.get(
    "",
    response_model=list[LanguageOut],
    summary="List supported BridgeTalk languages",
)
def list_languages(db: Session = Depends(get_db)) -> list[LanguageOut]:
    """Return the active language catalog (English, Tamil, Hindi, Telugu, Malayalam, Kannada)."""
    ensure_languages_seeded(db)
    languages = db.scalars(
        select(Language).where(Language.is_active.is_(True)).order_by(Language.name)
    ).all()
    return [LanguageOut.model_validate(lang) for lang in languages]
