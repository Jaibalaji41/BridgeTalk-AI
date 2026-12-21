# BridgeTalk AI — PostgreSQL Schema & Migrations

## Entity Overview (8 Tables)

1. **`languages`**: `code` (`en`, `ta`, `hi`, `te`, `ml`, `kn`), `name`, `native_name`, `script`, `region_hint`, `is_asr_supported`, `is_tts_supported`, `is_active`.
2. **`users`**: `id` (`UUID`), `email`, `username`, `full_name`, `password_hash`, `role` (`user` | `admin`), `avatar_url`, `bio`, `status_message`, `is_active`, `onboarding_completed`, `expo_push_token`, `push_platform`, `created_at`, `updated_at`.
3. **`user_language_preferences`**: `user_id -> users.id`, `spoken_language_code`, `preferred_caption_language_code`, `preferred_voice_output_language_code`, `voice_gender_preference`, `auto_play_translated_audio`, `show_original_captions`, `updated_at`.
4. **`contacts`**: `owner_id -> users.id`, `contact_user_id -> users.id`, `nickname`, `is_favorite`, `is_blocked`, `created_at`.
5. **`call_sessions`**: `caller_id`, `callee_id`, `call_type` (`voice` | `video`), `status`, `caller_language_code`, `callee_language_code`, `translation_mode`, `integration_status`, `media_provider`, `translation_status`, `livekit_room_name`, `ring_expires_at`, `accepted_at`, `ended_reason`, `started_at`, `ended_at`, `duration_seconds`, `created_at`.
6. **`call_participant_states`**: `call_session_id`, `user_id`, `speech_processing_consent`, `voice_translation_consent`, `consent_updated_at`, `spoken_language_code`, `caption_target_language_code`, `captions_enabled`, `translated_audio_enabled`, `listening_mode`, `translated_audio_volume`, `updated_at`.
7. **`call_transcript_entries`**: `call_session_id`, `speaker_id`, `utterance_id`, `sequence_number`, `source_language_code`, `target_language_code`, `original_text`, `translated_text`, `is_final`, `translation_status`, `provider_name`, `translation_latency_ms`, `tts_first_byte_latency_ms`, `tts_status`, `is_simulated`, `created_at` (with `uq_call_speaker_utterance`).
8. **`revoked_tokens`** & **`user_reports`**: `revoked_tokens` enforces logout/refresh revocation; `user_reports` stores abuse/safety reports (`reporter_id`, `reported_user_id`, `call_session_id`, `reason`, `details`, `status`, `created_at`).

---

## Migration Chain (`backend/alembic/versions/`)

1. `0001_initial_schema` — Core tables + initial 6 languages
2. `0002_livekit_calling_and_push_tokens` — LiveKit room columns + push tokens
3. `0003_realtime_captions_and_consent` — `call_participant_states` + transcript deduplication
4. `0004_translated_audio_and_latency` — Voice consent, audio mix prefs, latency metrics
5. `0005_user_reports_and_privacy` — `user_reports` safety table

```bash
cd backend
alembic upgrade head
```
