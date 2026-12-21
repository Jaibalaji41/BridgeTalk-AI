# BridgeTalk AI — REST API Documentation

Base URL: `http://localhost:8000/api/v1`

Interactive OpenAPI documentation is served by FastAPI:
- **Swagger UI**: `/docs`
- **ReDoc**: `/redoc`
- **OpenAPI JSON**: `/api/v1/openapi.json`

---

## Authentication & Authorization Model

BridgeTalk AI uses **JWT Bearer authentication** (`HS256`) with:
- **Access tokens** (`type: "access"`, short-lived, default `60m`)
- **Refresh tokens** (`type: "refresh"`, rotated on refresh, default `7d`)
- **Explicit revocation** via PostgreSQL `revoked_tokens` table on `/auth/logout` and `/auth/refresh`.

### Role & Ownership Enforcement
- **Role-Based Access Control (`require_role`)**:
  - `user`: Standard BridgeTalk AI user.
  - `admin`: Administrative access (e.g., `GET /api/v1/users`).
- **Ownership Validation (`ensure_owner_or_admin` / `ensure_participant_or_admin`)**:
  - Contact records (`GET/PATCH/DELETE /api/v1/contacts/{contact_id}`) are strictly restricted to `contact.owner_id` or `admin`.
  - User updates via `PATCH /api/v1/users/{user_id}` are restricted to `user_id == current_user.id` or `admin`.
  - Call sessions & transcripts (`GET/PATCH /api/v1/calls/{call_id}`) are restricted to `caller_id`, `callee_id`, or `admin`.

---

## Endpoints

### System & Capabilities
| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/api/v1/health` | Public | API & PostgreSQL connectivity health check |
| `GET` | `/api/v1/integrations/capabilities` | Public | Reports `READY` vs `PENDING_INTEGRATION` subsystems |

### Authentication
| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| `POST` | `/api/v1/auth/register` | Public | Register account + default language preference |
| `POST` | `/api/v1/auth/login` | Public | Authenticate with email + password |
| `POST` | `/api/v1/auth/refresh` | Public | Rotate refresh token for new token pair |
| `POST` | `/api/v1/auth/logout` | Bearer | Revoke current access token (and optional refresh token) |
| `GET` | `/api/v1/auth/me` | Bearer | Get authenticated user + language preferences |

### Languages
| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/api/v1/languages` | Public | List active languages (`en`, `ta`, `hi`, `te`, `ml`, `kn`) |

### Users & Language Preferences
| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/api/v1/users/me` | Bearer | Get authenticated user profile |
| `PATCH` | `/api/v1/users/me` | Bearer | Update profile setup & `onboarding_completed` |
| `GET` | `/api/v1/users/me/preferences` | Bearer | Get spoken, caption, and voice output preferences |
| `PUT` | `/api/v1/users/me/preferences` | Bearer | Update language & audio preferences |
| `GET` | `/api/v1/users/search?q=` | Bearer | Search active users by name, username, or language |
| `GET` | `/api/v1/users/{user_id}` | Bearer | View public user summary |
| `PATCH` | `/api/v1/users/{user_id}` | Owner / Admin | Update user profile with ownership validation |
| `GET` | `/api/v1/users` | Admin | List all users (`role == "admin"` required) |

### Contacts
| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/api/v1/contacts?q=` | Bearer | List current user's contacts |
| `POST` | `/api/v1/contacts` | Bearer | Add a user to contacts |
| `GET` | `/api/v1/contacts/{contact_id}` | Owner / Admin | Get contact details |
| `PATCH` | `/api/v1/contacts/{contact_id}` | Owner / Admin | Update nickname, favorite, or blocked flag |
| `DELETE` | `/api/v1/contacts/{contact_id}` | Owner / Admin | Remove contact |

### Calls, Signaling & LiveKit Tokens
| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/api/v1/calls` | Bearer | List call history (`?call_type=voice|video`, `?status=`) |
| `GET` | `/api/v1/calls/incoming/pending` | Bearer | List active ringing calls addressed to current user |
| `WS` | `/api/v1/calls/ws?token=` | JWT Query | Real-time signaling channel (`call.incoming`, `call.accepted`, `call.rejected`, `call.cancelled`, `call.missed`, `call.ended`) |
| `POST` | `/api/v1/calls` | Bearer | Create 1-to-1 call, invite callee, and issue caller LiveKit token |
| `POST` | `/api/v1/calls/{call_id}/invite` | Caller | Send/refresh 1-to-1 invitation to designated callee |
| `POST` | `/api/v1/calls/{call_id}/accept` | Callee | Accept incoming call and issue callee LiveKit token |
| `POST` | `/api/v1/calls/{call_id}/reject` | Callee | Reject incoming call (`declined`) |
| `POST` | `/api/v1/calls/{call_id}/cancel` | Caller | Cancel outgoing ringing call (`cancelled`) |
| `POST` | `/api/v1/calls/{call_id}/miss` | Participant / Admin | Mark unanswered call as `missed` |
| `POST` | `/api/v1/calls/{call_id}/end` | Participant / Admin | End active call (`completed`) and persist duration |
| `POST` | `/api/v1/calls/{call_id}/token` | Caller / Callee | Mint short-lived LiveKit token (strictly restricted to authorized participants) |
| `GET` | `/api/v1/calls/{call_id}` | Participant / Admin | Get call session metadata |
| `PATCH` | `/api/v1/calls/{call_id}` | Participant / Admin | Update call status or duration |
| `GET` | `/api/v1/calls/{call_id}/captions/config` | Caller / Callee | Get speech consent, mid-call languages, and ASR/MT readiness |
| `PATCH` | `/api/v1/calls/{call_id}/captions/config` | Caller / Callee | Update speech consent or spoken/caption languages mid-call |
| `GET` | `/api/v1/calls/{call_id}/transcript` | Participant / Admin | Get persisted call captions (`is_simulated` flagged) |
| `POST` | `/api/v1/users/me/push-token` | Bearer | Register Expo push token for incoming call notifications |
| `DELETE` | `/api/v1/users/me/push-token` | Bearer | Clear device push token on logout |
| `POST` | `/api/v1/users/block/{target_user_id}` | Bearer | Block a user from initiating calls to you |
| `POST` | `/api/v1/users/unblock/{target_user_id}` | Bearer | Unblock a previously blocked user |
| `POST` | `/api/v1/users/report` | Bearer | Submit a safety report and optionally block the user |
| `POST` | `/api/v1/calls/{call_id}/switch-type` | Caller / Callee | Switch an active call between `voice` and `video` |
