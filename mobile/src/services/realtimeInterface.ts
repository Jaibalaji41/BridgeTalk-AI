/**
 * Modular real-time call & speech-translation service interfaces.
 *
 * IMPORTANT: Live WebRTC transport, streaming ASR, neural MT, and TTS voice
 * synthesis are NOT faked. UI components consume this interface to display
 * layout states and explicitly surface `PENDING_INTEGRATION` status.
 */

import { CallType, SupportedLanguageCode } from '../types/domain';

export type IntegrationReadiness = 'READY' | 'PENDING_INTEGRATION';

export interface MediaSessionDescriptor {
  callId: string;
  callType: CallType;
  integrationStatus: IntegrationReadiness;
  notice: string;
}

export interface TranslationPipelineConfig {
  sourceLanguage: SupportedLanguageCode;
  targetLanguage: SupportedLanguageCode;
  captionsEnabled: boolean;
  translatedVoiceEnabled: boolean;
}

export interface RealtimeCallService {
  readonly mediaStatus: IntegrationReadiness;
  readonly translationStatus: IntegrationReadiness;
  prepareSession(
    callId: string,
    callType: CallType,
    config: TranslationPipelineConfig
  ): MediaSessionDescriptor;
}

export const previewRealtimeCallService: RealtimeCallService = {
  mediaStatus: 'PENDING_INTEGRATION',
  translationStatus: 'PENDING_INTEGRATION',
  prepareSession(callId, callType, config) {
    return {
      callId,
      callType,
      integrationStatus: 'PENDING_INTEGRATION',
      notice: `Preview Layout (${config.sourceLanguage.toUpperCase()} → ${config.targetLanguage.toUpperCase()}). Live WebRTC & speech translation pending integration.`,
    };
  },
};
