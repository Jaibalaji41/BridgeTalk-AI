export type SupportedLanguageCode = 'en' | 'ta' | 'hi' | 'te' | 'ml' | 'kn';

export interface LanguageItem {
  code: SupportedLanguageCode;
  name: string;
  native_name: string;
  script: string;
  region_hint?: string | null;
  is_asr_supported: boolean;
  is_tts_supported: boolean;
  is_active: boolean;
}

export interface LanguagePreference {
  id: string;
  user_id: string;
  spoken_language_code: SupportedLanguageCode;
  preferred_caption_language_code: SupportedLanguageCode;
  preferred_voice_output_language_code: SupportedLanguageCode;
  voice_gender_preference: 'neutral' | 'female' | 'male';
  auto_play_translated_audio: boolean;
  show_original_captions: boolean;
  updated_at: string;
}

export interface UserSummary {
  id: string;
  username: string;
  full_name: string;
  avatar_url?: string | null;
  bio?: string | null;
  status_message?: string | null;
  spoken_language_code?: SupportedLanguageCode | null;
}

export interface UserAccount {
  id: string;
  email: string;
  username: string;
  full_name: string;
  role: 'user' | 'admin' | string;
  avatar_url?: string | null;
  bio?: string | null;
  status_message?: string | null;
  is_active: boolean;
  onboarding_completed: boolean;
  created_at: string;
  updated_at: string;
  language_preference?: LanguagePreference | null;
}

export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
}

export interface AuthResponse {
  user: UserAccount;
  tokens: TokenPair;
}

export interface ContactItem {
  id: string;
  owner_id: string;
  contact_user_id: string;
  nickname?: string | null;
  is_favorite: boolean;
  is_blocked: boolean;
  created_at: string;
  contact_user: UserSummary;
}

export type CallType = 'voice' | 'video';
export type CallStatus =
  | 'initiated'
  | 'ringing'
  | 'active'
  | 'completed'
  | 'missed'
  | 'declined'
  | 'cancelled';

export interface CallSessionItem {
  id: string;
  caller_id: string;
  callee_id: string;
  call_type: CallType;
  status: CallStatus;
  caller_language_code: SupportedLanguageCode;
  callee_language_code: SupportedLanguageCode;
  translation_mode: 'captions_only' | 'voice_only' | 'captions_and_voice';
  integration_status: 'LIVEKIT_READY' | 'LIVEKIT_UNCONFIGURED' | 'PENDING_INTEGRATION' | string;
  media_provider?: string;
  translation_status?: string;
  livekit_room_name?: string | null;
  ring_expires_at?: string | null;
  accepted_at?: string | null;
  ended_reason?: string | null;
  started_at?: string | null;
  ended_at?: string | null;
  duration_seconds: number;
  created_at: string;
  caller: UserSummary;
  callee: UserSummary;
}

export interface LiveKitTokenBundle {
  server_url: string;
  token: string;
  room_name: string;
  expires_in: number;
  participant_identity: string;
  participant_name: string;
}

export interface CallActionResponse {
  call: CallSessionItem;
  livekit: LiveKitTokenBundle | null;
  ring_timeout_seconds: number;
}

export type SignalingEvent =
  | { event: 'signaling.connected'; data: { user_id: string } }
  | { event: 'call.incoming'; timestamp?: string; data: { call: CallSessionItem } }
  | { event: 'call.accepted'; timestamp?: string; data: { call: CallSessionItem } }
  | { event: 'call.rejected'; timestamp?: string; data: { call: CallSessionItem } }
  | { event: 'call.cancelled'; timestamp?: string; data: { call: CallSessionItem } }
  | { event: 'call.missed'; timestamp?: string; data: { call?: CallSessionItem; call_id?: string } }
  | { event: 'call.ended'; timestamp?: string; data: { call: CallSessionItem } }
  | { event: 'call.type_switched'; timestamp?: string; data: { call: CallSessionItem } }
  | { event: 'caption.partial'; timestamp?: string; data: LiveCaptionPayload }
  | { event: 'caption.translating'; timestamp?: string; data: LiveCaptionPayload }
  | { event: 'caption.final'; timestamp?: string; data: LiveCaptionPayload }
  | { event: 'caption.error'; timestamp?: string; data: { call_id: string; utterance_id?: string; message: string } }
  | { event: 'caption.debug'; timestamp?: string; data: { call_id: string; stage: string; detail: string; speaker_id?: string | null } }
  | { event: 'caption.settings_updated'; timestamp?: string; data: { call_id: string; updated_by: string; state: CallParticipantState } }
  | { event: 'tts.synthesizing'; timestamp?: string; data: TTSSegmentEvent }
  | { event: 'tts.playing'; timestamp?: string; data: TTSSegmentEvent }
  | { event: 'tts.completed'; timestamp?: string; data: TTSSegmentEvent }
  | { event: 'tts.cancelled'; timestamp?: string; data: TTSSegmentEvent }
  | { event: 'tts.error'; timestamp?: string; data: TTSSegmentEvent }
  | { event: 'pong'; data: Record<string, never> };

export interface CallTranscriptEntry {
  id: string;
  call_session_id: string;
  speaker_id: string;
  utterance_id?: string | null;
  sequence_number?: number | null;
  source_language_code: SupportedLanguageCode;
  target_language_code: SupportedLanguageCode;
  original_text: string;
  translated_text: string;
  is_final?: boolean;
  translation_status?: string;
  provider_name?: string | null;
  translation_latency_ms?: number | null;
  tts_first_byte_latency_ms?: number | null;
  tts_status?: string;
  is_simulated: boolean;
  created_at: string;
}

export type ListeningMode = 'original' | 'translated' | 'both';

export interface CallParticipantState {
  id: string;
  call_session_id: string;
  user_id: string;
  speech_processing_consent: boolean;
  voice_translation_consent: boolean;
  consent_updated_at?: string | null;
  spoken_language_code: SupportedLanguageCode;
  caption_target_language_code: SupportedLanguageCode;
  captions_enabled: boolean;
  translated_audio_enabled: boolean;
  listening_mode: ListeningMode;
  translated_audio_volume: number;
  updated_at: string;
}

export interface CallCaptionsConfig {
  call_id: string;
  self_state: CallParticipantState;
  peer_state: CallParticipantState;
  asr_provider: string;
  translation_provider: string;
  tts_provider?: string;
  asr_ready: boolean;
  translation_ready: boolean;
  tts_ready?: boolean;
  supported_languages: SupportedLanguageCode[];
  provider_notes: string;
}

export interface LiveCaptionPayload {
  id?: string;
  call_id: string;
  speaker_id: string;
  utterance_id: string;
  sequence_number?: number;
  source_language_code: SupportedLanguageCode;
  target_language_code: SupportedLanguageCode;
  original_text: string;
  translated_text?: string | null;
  is_final: boolean;
  translation_status: 'partial' | 'translating' | 'completed' | 'skipped_same_language' | 'failed' | string;
  provider_name?: string | null;
  translation_latency_ms?: number | null;
  tts_status?: string;
  error_message?: string | null;
  role?: 'speaker' | 'recipient';
  created_at?: string;
}

export interface TTSSegmentEvent {
  call_id: string;
  recipient_id: string;
  speaker_id?: string;
  utterance_id: string;
  target_language_code?: SupportedLanguageCode;
  first_audio_latency_ms?: number;
  total_duration_ms?: number;
  reason?: string;
  message?: string;
}

export interface PipelineDebugState {
  micCaptured: boolean;
  livekitAudioReceived: boolean;
  workerConnected: boolean;
  asrConnected: boolean;
  transcriptReceived: boolean;
  translationCompleted: boolean;
  ttsGenerated: boolean;
  translatedAudioPublished: boolean;
  translatedAudioSubscribed: boolean;
  translatedAudioReceived: boolean;
  lastStageDetail: string | null;
  lastErrorStage: string | null;
  asrStatusLabel: string;
}

export interface IntegrationSubsystem {
  name: string;
  status: 'READY' | 'PENDING_INTEGRATION';
  provider: string;
  notes: string;
}
