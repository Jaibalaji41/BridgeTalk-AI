from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.language import Language

INITIAL_LANGUAGES = [
    {
        "code": "en",
        "name": "English",
        "native_name": "English",
        "script": "Latin",
        "region_hint": "Global",
        "is_asr_supported": True,
        "is_tts_supported": True,
        "is_active": True,
    },
    {
        "code": "ta",
        "name": "Tamil",
        "native_name": "தமிழ்",
        "script": "Tamil",
        "region_hint": "Tamil Nadu / Sri Lanka / Singapore",
        "is_asr_supported": True,
        "is_tts_supported": True,
        "is_active": True,
    },
    {
        "code": "hi",
        "name": "Hindi",
        "native_name": "हिन्दी",
        "script": "Devanagari",
        "region_hint": "India",
        "is_asr_supported": True,
        "is_tts_supported": True,
        "is_active": True,
    },
    {
        "code": "te",
        "name": "Telugu",
        "native_name": "తెలుగు",
        "script": "Telugu",
        "region_hint": "Andhra Pradesh / Telangana",
        "is_asr_supported": True,
        "is_tts_supported": True,
        "is_active": True,
    },
    {
        "code": "ml",
        "name": "Malayalam",
        "native_name": "മലയാളം",
        "script": "Malayalam",
        "region_hint": "Kerala",
        "is_asr_supported": True,
        "is_tts_supported": True,
        "is_active": True,
    },
    {
        "code": "kn",
        "name": "Kannada",
        "native_name": "ಕನ್ನಡ",
        "script": "Kannada",
        "region_hint": "Karnataka",
        "is_asr_supported": True,
        "is_tts_supported": True,
        "is_active": True,
    },
]


def ensure_languages_seeded(db: Session) -> None:
    """Idempotently ensure the initial 6 BridgeTalk languages exist in the DB."""
    existing_codes = set(db.scalars(select(Language.code)).all())
    added = False
    for lang_data in INITIAL_LANGUAGES:
        if lang_data["code"] not in existing_codes:
            db.add(Language(**lang_data))
            added = True
    if added:
        db.commit()


def validate_language_codes(db: Session, *codes: str) -> None:
    """Verify all given language codes exist and are active."""
    unique_codes = {code.lower() for code in codes if code}
    if not unique_codes:
        return

    found = set(
        db.scalars(
            select(Language.code).where(
                Language.code.in_(unique_codes), Language.is_active.is_(True)
            )
        ).all()
    )
    missing = unique_codes - found
    if missing:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unsupported or inactive language code(s): {', '.join(sorted(missing))}.",
        )
