"""
Idempotent development seed script for BridgeTalk AI.

Run with:
    python -m app.db.seed
"""

from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.call import CallSession, CallTranscriptEntry
from app.models.contact import Contact
from app.models.language import UserLanguagePreference
from app.models.user import User
from app.services.language_catalog import ensure_languages_seeded

SAMPLE_USERS = [
    {
        "email": "ananya@bridgetalk.ai",
        "username": "ananya_r",
        "full_name": "Ananya Raman",
        "role": "user",
        "bio": "Product lead collaborating across Chennai, Bengaluru, and San Francisco.",
        "status_message": "Available for multilingual calls",
        "spoken_language_code": "ta",
        "caption_language_code": "en",
        "voice_output_language_code": "ta",
    },
    {
        "email": "rohan@bridgetalk.ai",
        "username": "rohan_m",
        "full_name": "Rohan Mehta",
        "role": "user",
        "bio": "Architect & design partner based in Mumbai.",
        "status_message": "Speaking Hindi & English",
        "spoken_language_code": "hi",
        "caption_language_code": "hi",
        "voice_output_language_code": "hi",
    },
    {
        "email": "sneha@bridgetalk.ai",
        "username": "sneha_k",
        "full_name": "Sneha Kulkarni",
        "role": "user",
        "bio": "Clinical researcher working across regional hospitals.",
        "status_message": "In deep work until 4 PM",
        "spoken_language_code": "kn",
        "caption_language_code": "kn",
        "voice_output_language_code": "kn",
    },
    {
        "email": "arjun@bridgetalk.ai",
        "username": "arjun_n",
        "full_name": "Arjun Nair",
        "role": "user",
        "bio": "Supply chain operations coordinator in Kochi.",
        "status_message": "Ready for quick sync",
        "spoken_language_code": "ml",
        "caption_language_code": "ml",
        "voice_output_language_code": "ml",
    },
    {
        "email": "kavya@bridgetalk.ai",
        "username": "kavya_v",
        "full_name": "Kavya Varma",
        "role": "user",
        "bio": "Community operations lead in Hyderabad.",
        "status_message": "Prefer live translated captions",
        "spoken_language_code": "te",
        "caption_language_code": "te",
        "voice_output_language_code": "te",
    },
    {
        "email": "alex@bridgetalk.ai",
        "username": "alex_morgan",
        "full_name": "Alex Morgan",
        "role": "user",
        "bio": "Engineering partner in Seattle.",
        "status_message": "Online",
        "spoken_language_code": "en",
        "caption_language_code": "en",
        "voice_output_language_code": "en",
    },
    {
        "email": "admin@bridgetalk.ai",
        "username": "bridgetalk_admin",
        "full_name": "BridgeTalk Admin",
        "role": "admin",
        "bio": "Platform operations administrator.",
        "status_message": "System administration",
        "spoken_language_code": "en",
        "caption_language_code": "en",
        "voice_output_language_code": "en",
    },
]


def seed_database(db: Session) -> None:
    ensure_languages_seeded(db)

    users_by_email: dict[str, User] = {}
    default_pw_hash = hash_password("BridgeTalk123!")

    for entry in SAMPLE_USERS:
        user = db.scalar(select(User).where(User.email == entry["email"]))
        if user is None:
            user = User(
                email=entry["email"],
                username=entry["username"],
                full_name=entry["full_name"],
                password_hash=default_pw_hash,
                role=entry["role"],
                bio=entry["bio"],
                status_message=entry["status_message"],
                onboarding_completed=True,
            )
            db.add(user)
            db.flush()

            pref = UserLanguagePreference(
                user_id=user.id,
                spoken_language_code=entry["spoken_language_code"],
                preferred_caption_language_code=entry["caption_language_code"],
                preferred_voice_output_language_code=entry["voice_output_language_code"],
                voice_gender_preference="neutral",
                auto_play_translated_audio=True,
                show_original_captions=True,
            )
            db.add(pref)
        users_by_email[entry["email"]] = user

    db.commit()

    ananya = users_by_email["ananya@bridgetalk.ai"]
    rohan = users_by_email["rohan@bridgetalk.ai"]
    sneha = users_by_email["sneha@bridgetalk.ai"]
    arjun = users_by_email["arjun@bridgetalk.ai"]
    kavya = users_by_email["kavya@bridgetalk.ai"]
    alex = users_by_email["alex@bridgetalk.ai"]

    contact_pairs = [
        (ananya, rohan, "Rohan (Mumbai)", True),
        (ananya, sneha, None, True),
        (ananya, arjun, "Arjun Kochi", False),
        (ananya, kavya, None, False),
        (ananya, alex, "Alex (Seattle)", True),
        (rohan, ananya, None, True),
        (alex, ananya, None, True),
    ]

    for owner, target, nickname, is_fav in contact_pairs:
        existing = db.scalar(
            select(Contact).where(
                Contact.owner_id == owner.id, Contact.contact_user_id == target.id
            )
        )
        if existing is None:
            db.add(
                Contact(
                    owner_id=owner.id,
                    contact_user_id=target.id,
                    nickname=nickname,
                    is_favorite=is_fav,
                )
            )
    db.commit()

    existing_calls = db.scalars(select(CallSession)).all()
    if not existing_calls:
        now = datetime.now(timezone.utc)
        call_1 = CallSession(
            caller_id=ananya.id,
            callee_id=rohan.id,
            call_type="video",
            status="completed",
            caller_language_code="ta",
            callee_language_code="hi",
            translation_mode="captions_and_voice",
            integration_status="PENDING_INTEGRATION",
            started_at=now - timedelta(hours=3, minutes=15),
            ended_at=now - timedelta(hours=3, minutes=7),
            duration_seconds=480,
        )
        call_2 = CallSession(
            caller_id=alex.id,
            callee_id=ananya.id,
            call_type="voice",
            status="completed",
            caller_language_code="en",
            callee_language_code="ta",
            translation_mode="captions_and_voice",
            integration_status="PENDING_INTEGRATION",
            started_at=now - timedelta(days=1, hours=2),
            ended_at=now - timedelta(days=1, hours=1, minutes=54),
            duration_seconds=360,
        )
        call_3 = CallSession(
            caller_id=kavya.id,
            callee_id=ananya.id,
            call_type="voice",
            status="missed",
            caller_language_code="te",
            callee_language_code="ta",
            translation_mode="captions_only",
            integration_status="PENDING_INTEGRATION",
            started_at=now - timedelta(days=2),
            ended_at=now - timedelta(days=2),
            duration_seconds=0,
        )
        db.add_all([call_1, call_2, call_3])
        db.flush()

        db.add_all(
            [
                CallTranscriptEntry(
                    call_session_id=call_1.id,
                    speaker_id=ananya.id,
                    source_language_code="ta",
                    target_language_code="hi",
                    original_text="வணக்கம் ரோஹன், திட்டத்தின் நிலை என்ன?",
                    translated_text="नमस्ते रोहन, प्रोजेक्ट की स्थिति क्या है?",
                    is_simulated=True,
                ),
                CallTranscriptEntry(
                    call_session_id=call_1.id,
                    speaker_id=rohan.id,
                    source_language_code="hi",
                    target_language_code="ta",
                    original_text="डिज़ाइन समीक्षा आज दोपहर के लिए तैयार है।",
                    translated_text="வடிவமைப்பு மதிப்பாய்வு இன்று மதியம் தயாராக உள்ளது.",
                    is_simulated=True,
                ),
                CallTranscriptEntry(
                    call_session_id=call_2.id,
                    speaker_id=alex.id,
                    source_language_code="en",
                    target_language_code="ta",
                    original_text="Can we review the release checklist tomorrow morning?",
                    translated_text="நாளை காலை வெளியீட்டு சரிபார்ப்பு பட்டியலை மதிப்பாய்வு செய்யலாமா?",
                    is_simulated=True,
                ),
            ]
        )
        db.commit()


def main() -> None:
    db = SessionLocal()
    try:
        seed_database(db)
        print("BridgeTalk AI sample development data seeded successfully.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
