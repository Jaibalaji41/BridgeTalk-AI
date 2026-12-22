import React, { useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { useLocalSearchParams, useRouter } from 'expo-router';
import {
  AlertCircle,
  ArrowLeftRight,
  Captions,
  Mic,
  MicOff,
  PhoneCall,
  PhoneOff,
  Video,
  Volume2,
} from 'lucide-react-native';
import { LiveKitRoom } from '@livekit/react-native';

import { Avatar } from '../../src/components/Avatar';
import { Button } from '../../src/components/Button';
import { LanguageBadge } from '../../src/components/LanguageBadge';
import { LiveCaptionOverlay } from '../../src/components/LiveCaptionOverlay';
import { ScreenContainer } from '../../src/components/ScreenContainer';
import { Colors, Radii, Spacing, Typography } from '../../src/constants/tokens';
import { useAuth } from '../../src/context/AuthContext';
import { useCall } from '../../src/context/CallContext';
import { useAudioRouting } from '../../src/hooks/useAudioRouting';
import { useLiveCaptions } from '../../src/hooks/useLiveCaptions';
import { useLiveKitCallControls } from '../../src/hooks/useLiveKitCallControls';
import { useTranslatedAudioTrack } from '../../src/hooks/useTranslatedAudioTrack';
import { SupportedLanguageCode } from '../../src/types/domain';

export default function VoiceCallScreen() {
  const { peerName, peerLang } = useLocalSearchParams<{
    peerName?: string;
    peerLang?: string;
  }>();
  const router = useRouter();
  const { user } = useAuth();
  const {
    phase,
    activeCall,
    livekitCredentials,
    ringRemainingSeconds,
    callError,
    cancelOutgoingCall,
    endCurrentCall,
    switchActiveCallType,
    refreshLiveKitToken,
    clearCallState,
  } = useCall();

  const [roomError, setRoomError] = useState<string | null>(null);
  const { speakerEnabled, toggleSpeaker } = useAudioRouting(false);

  const isCaller = activeCall ? activeCall.caller_id === user?.id : true;
  const myLang = ((isCaller
    ? activeCall?.caller_language_code
    : activeCall?.callee_language_code) ||
    user?.language_preference?.spoken_language_code ||
    'en') as SupportedLanguageCode;
  const remoteLang = ((isCaller
    ? activeCall?.callee_language_code
    : activeCall?.caller_language_code) ||
    peerLang ||
    'en') as SupportedLanguageCode;
  const displayName =
    (activeCall?.caller_id === user?.id
      ? activeCall?.callee.full_name
      : activeCall?.caller.full_name) ||
    peerName ||
    'BridgeTalk Contact';

  const handleClose = () => {
    clearCallState();
    router.back();
  };

  if (phase === 'ended' || (!activeCall && phase === 'idle')) {
    return (
      <ScreenContainer
        edges={['top', 'bottom']}
        gradientColors={Colors.gradientCallVoice}
        style={styles.endedContainer}
      >
        <Avatar name={displayName} size={96} />
        <Text style={styles.peerName}>{displayName}</Text>
        <Text style={styles.endedReason}>{callError || 'Call ended.'}</Text>
        <Button label="Return to App" onPress={handleClose} />
      </ScreenContainer>
    );
  }

  if (phase === 'outgoing_ringing') {
    return (
      <ScreenContainer
        edges={['top', 'bottom']}
        gradientColors={Colors.gradientCallVoice}
        style={styles.container}
      >
        <View style={styles.topBar}>
          <View style={styles.statusChip}>
            <View style={[styles.statusDot, { backgroundColor: Colors.warning }]} />
            <Text style={styles.statusLabel}>RINGING</Text>
          </View>
          <Text style={styles.timer}>{ringRemainingSeconds}s</Text>
        </View>

        <View style={styles.centerStage}>
          <View style={styles.avatarRing}>
            <Avatar name={displayName} size={116} />
          </View>
          <Text style={styles.peerName}>{displayName}</Text>
          <Text style={styles.subStatus}>Waiting for answer...</Text>
          <View style={styles.bridgeRow}>
            <LanguageBadge code={myLang} compact />
            <ArrowLeftRight size={16} color={Colors.brandSecondary} />
            <LanguageBadge code={remoteLang} compact />
          </View>
          {callError ? <Text style={styles.errorText}>{callError}</Text> : null}
        </View>

        <Pressable
          accessibilityRole="button"
          accessibilityLabel="Cancel Call"
          onPress={async () => {
            await cancelOutgoingCall();
            router.back();
          }}
          style={styles.endCallBtn}
        >
          <PhoneOff size={26} color={Colors.textOnBrand} strokeWidth={2.2} />
        </Pressable>
      </ScreenContainer>
    );
  }

  if (!livekitCredentials?.token || !livekitCredentials.server_url) {
    return (
      <ScreenContainer
        edges={['top', 'bottom']}
        gradientColors={Colors.gradientCallVoice}
        style={styles.endedContainer}
      >
        <AlertCircle size={44} color={Colors.danger} />
        <Text style={styles.peerName}>LiveKit Unavailable</Text>
        <Text style={styles.endedReason}>
          {callError ||
            'Backend did not provide LiveKit room credentials. Verify LIVEKIT_URL, LIVEKIT_API_KEY, and LIVEKIT_API_SECRET.'}
        </Text>
        <Button
          label="Retry Token"
          onPress={() => {
            refreshLiveKitToken();
          }}
        />
        <Button
          label="End Call"
          variant="danger"
          onPress={async () => {
            await endCurrentCall(0);
            router.back();
          }}
        />
      </ScreenContainer>
    );
  }

  return (
    <LiveKitRoom
      serverUrl={livekitCredentials.server_url}
      token={livekitCredentials.token}
      connect={true}
      audio={true}
      video={false}
      options={{
        adaptiveStream: true,
        dynacast: true,
      }}
      onError={(err) => setRoomError(err.message)}
      onDisconnected={() => {
        // LiveKit triggers onDisconnected when room closes or network drops
      }}
    >
      <ActiveVoiceRoomContent
        callId={activeCall?.id}
        currentUserId={user?.id || ''}
        displayName={displayName}
        myLang={myLang}
        remoteLang={remoteLang}
        speakerEnabled={speakerEnabled}
        onToggleSpeaker={toggleSpeaker}
        roomError={roomError}
        onRefreshToken={refreshLiveKitToken}
        onSwitchToVideo={() => switchActiveCallType('video')}
        onEndCall={async (duration) => {
          await endCurrentCall(duration);
          router.back();
        }}
      />
    </LiveKitRoom>
  );
}

function ActiveVoiceRoomContent({
  callId,
  currentUserId,
  displayName,
  myLang,
  remoteLang,
  speakerEnabled,
  onToggleSpeaker,
  roomError,
  onRefreshToken,
  onSwitchToVideo,
  onEndCall,
}: {
  callId?: string;
  currentUserId: string;
  displayName: string;
  myLang: SupportedLanguageCode;
  remoteLang: SupportedLanguageCode;
  speakerEnabled: boolean;
  onToggleSpeaker: () => void;
  roomError: string | null;
  onRefreshToken: () => Promise<unknown>;
  onSwitchToVideo: () => Promise<void>;
  onEndCall: (duration: number) => Promise<void>;
}) {
  const liveCaptions = useLiveCaptions(callId);
  const trackDebug = useTranslatedAudioTrack({
    currentUserId,
    listeningMode: liveCaptions.listeningMode,
    translatedVolume: liveCaptions.translatedAudioVolume,
    translatedAudioEnabled: liveCaptions.translatedAudioEnabled,
    isSpeakingTranslatedAudio: liveCaptions.activeSpeakingUtteranceId !== null,
  });
  const {
    statusLabel,
    isConnected,
    isReconnecting,
    elapsedSeconds,
    formattedDuration,
    isMicMuted,
    remoteParticipant,
    toggleMicrophone,
  } = useLiveKitCallControls(false);

  const pipelineDebug = {
    micCaptured: !isMicMuted && isConnected,
    livekitAudioReceived: liveCaptions.pipelineTelemetry.livekitAudioReceived,
    workerConnected:
      trackDebug.workerConnected ||
      liveCaptions.pipelineTelemetry.workerConnected,
    asrConnected: liveCaptions.pipelineTelemetry.asrConnected,
    transcriptReceived: liveCaptions.pipelineTelemetry.transcriptReceived,
    translationCompleted: liveCaptions.pipelineTelemetry.translationCompleted,
    ttsGenerated: liveCaptions.pipelineTelemetry.ttsGenerated,
    translatedAudioPublished:
      trackDebug.translatedAudioPublished ||
      liveCaptions.pipelineTelemetry.translatedAudioPublished,
    translatedAudioSubscribed: trackDebug.translatedAudioSubscribed,
    translatedAudioReceived: trackDebug.translatedAudioReceived,
    lastStageDetail: liveCaptions.pipelineTelemetry.lastStageDetail,
    lastErrorStage: liveCaptions.pipelineTelemetry.lastErrorStage,
    asrStatusLabel: liveCaptions.pipelineTelemetry.asrStatusLabel,
  };

  return (
    <ScreenContainer
      edges={['top', 'bottom']}
      gradientColors={Colors.gradientCallVoice}
      style={styles.container}
    >
      <View style={styles.topBar}>
        <View style={styles.statusChip}>
          <View
            style={[
              styles.statusDot,
              {
                backgroundColor: isConnected
                  ? Colors.success
                  : isReconnecting
                  ? Colors.warning
                  : Colors.info,
              },
            ]}
          />
          <Text style={styles.statusLabel}>{statusLabel.toUpperCase()}</Text>
        </View>
        <Text style={styles.timer}>{formattedDuration}</Text>
      </View>

      <View style={styles.centerStage}>
        <View
          style={[
            styles.avatarRing,
            remoteParticipant && styles.avatarRingConnected,
          ]}
        >
          <Avatar name={displayName} size={116} online={Boolean(remoteParticipant)} />
        </View>
        <Text style={styles.peerName}>{displayName}</Text>
        <View style={styles.bridgeRow}>
          <LanguageBadge code={myLang} compact />
          <ArrowLeftRight size={16} color={Colors.brandSecondary} />
          <LanguageBadge code={remoteLang} compact />
        </View>
        <Text style={styles.subStatus}>
          {remoteParticipant
            ? 'LiveKit encrypted voice stream active'
            : 'Joined LiveKit room — waiting for peer audio'}
        </Text>
        {isReconnecting ? (
          <Pressable onPress={() => onRefreshToken()} style={styles.reconnectPill}>
            <Text style={styles.reconnectText}>
              Reconnecting media... Tap to refresh room token
            </Text>
          </Pressable>
        ) : null}
        {roomError ? <Text style={styles.errorText}>{roomError}</Text> : null}
      </View>

      <LiveCaptionOverlay
        currentUserId={currentUserId}
        config={liveCaptions.config}
        speechConsentGranted={liveCaptions.speechConsentGranted}
        voiceConsentGranted={liveCaptions.voiceConsentGranted}
        peerConsentGranted={liveCaptions.peerConsentGranted}
        captionsEnabled={liveCaptions.captionsEnabled}
        translatedAudioEnabled={liveCaptions.translatedAudioEnabled}
        listeningMode={liveCaptions.listeningMode}
        translatedAudioVolume={liveCaptions.translatedAudioVolume}
        spokenLanguage={liveCaptions.spokenLanguage}
        captionTargetLanguage={liveCaptions.captionTargetLanguage}
        peerSpokenLanguage={liveCaptions.peerSpokenLanguage}
        pipelineDebug={pipelineDebug}
        partials={liveCaptions.partials}
        finalCaptions={liveCaptions.finalCaptions}
        translatingInProgress={liveCaptions.translatingInProgress}
        synthesizingInProgress={liveCaptions.synthesizingInProgress}
        activeSpeakingUtteranceId={liveCaptions.activeSpeakingUtteranceId}
        lastTranslationLatencyMs={liveCaptions.lastTranslationLatencyMs}
        lastTtsLatencyMs={liveCaptions.lastTtsLatencyMs}
        captionError={liveCaptions.captionError}
        ttsError={liveCaptions.ttsError}
        updatingSettings={liveCaptions.updatingSettings}
        onSetConsent={liveCaptions.setSpeechConsent}
        onSetVoiceConsent={liveCaptions.setVoiceAudioConsentAndEnable}
        onEnableCaptionsAndVoice={liveCaptions.enableCaptionsAndVoice}
        onToggleTranslatedAudio={liveCaptions.toggleTranslatedAudioEnabled}
        onToggleCaptions={liveCaptions.toggleCaptionsEnabled}
        onSelectListeningMode={liveCaptions.setListeningMode}
        onChangeVolume={liveCaptions.setTranslatedAudioVolume}
        onUpdateLanguages={liveCaptions.updateInCallLanguages}
        onDismissError={liveCaptions.dismissError}
      />

      <View style={styles.controlsDock}>
        <ControlTile
          label={isMicMuted ? 'Muted' : 'Mic On'}
          active={isMicMuted}
          onPress={() => {
            toggleMicrophone();
          }}
        >
          {isMicMuted ? (
            <MicOff size={22} color={Colors.danger} strokeWidth={2.2} />
          ) : (
            <Mic size={22} color={Colors.textPrimary} strokeWidth={2.2} />
          )}
        </ControlTile>
        <ControlTile
          label={speakerEnabled ? 'Speaker' : 'Earpiece'}
          active={speakerEnabled}
          onPress={onToggleSpeaker}
        >
          {speakerEnabled ? (
            <Volume2 size={22} color={Colors.brandSecondary} strokeWidth={2.2} />
          ) : (
            <PhoneCall size={21} color={Colors.textPrimary} strokeWidth={2.2} />
          )}
        </ControlTile>
        <ControlTile
          label={liveCaptions.captionsEnabled ? 'CC On' : 'CC Off'}
          active={liveCaptions.captionsEnabled}
          onPress={() => {
            liveCaptions.toggleCaptionsEnabled();
          }}
        >
          <Captions
            size={22}
            color={
              liveCaptions.captionsEnabled
                ? Colors.brandSecondary
                : Colors.textSecondary
            }
            strokeWidth={2.2}
          />
        </ControlTile>
        <ControlTile
          label="Video"
          active={false}
          onPress={() => {
            onSwitchToVideo();
          }}
        >
          <Video size={22} color={Colors.textPrimary} strokeWidth={2.2} />
        </ControlTile>
      </View>

      <Pressable
        accessibilityRole="button"
        accessibilityLabel="End Voice Call"
        onPress={() => onEndCall(elapsedSeconds)}
        style={styles.endCallBtn}
      >
        <PhoneOff size={26} color={Colors.textOnBrand} strokeWidth={2.2} />
      </Pressable>
    </ScreenContainer>
  );
}

function ControlTile({
  children,
  label,
  active,
  onPress,
}: {
  children: React.ReactNode;
  label: string;
  active: boolean;
  onPress: () => void;
}) {
  return (
    <Pressable onPress={onPress} style={styles.controlItem}>
      <View style={[styles.controlCircle, active && styles.controlCircleActive]}>
        {children}
      </View>
      <Text style={[styles.controlLabel, active && styles.controlLabelActive]}>
        {label}
      </Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  container: {
    paddingHorizontal: Spacing.lg,
    paddingVertical: Spacing.md,
    justifyContent: 'space-between',
  },
  endedContainer: {
    paddingHorizontal: Spacing.xl,
    alignItems: 'center',
    justifyContent: 'center',
    gap: Spacing.md,
  },
  endedReason: {
    ...Typography.body,
    color: Colors.textSecondary,
    textAlign: 'center',
  },
  topBar: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  statusChip: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    backgroundColor: Colors.surfaceGlass,
    borderWidth: 1,
    borderColor: Colors.border,
    borderRadius: Radii.full,
    paddingHorizontal: Spacing.sm,
    paddingVertical: 5,
  },
  statusDot: {
    width: 7,
    height: 7,
    borderRadius: 4,
  },
  statusLabel: {
    ...Typography.caption,
    color: Colors.textSecondary,
    fontWeight: '600',
  },
  timer: {
    ...Typography.label,
    color: Colors.textPrimary,
  },
  centerStage: {
    alignItems: 'center',
    gap: Spacing.sm,
  },
  avatarRing: {
    padding: 8,
    borderRadius: 999,
    borderWidth: 2,
    borderColor: 'rgba(14, 165, 233, 0.35)',
    backgroundColor: 'rgba(37, 99, 235, 0.10)',
  },
  avatarRingConnected: {
    borderColor: 'rgba(16, 185, 129, 0.6)',
  },
  peerName: {
    ...Typography.display,
    color: Colors.textPrimary,
    marginTop: Spacing.xs,
    textAlign: 'center',
  },
  subStatus: {
    ...Typography.body,
    color: Colors.textSecondary,
    textAlign: 'center',
  },
  bridgeRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: Spacing.xs,
  },
  reconnectPill: {
    backgroundColor: Colors.warningSoft,
    borderRadius: Radii.full,
    paddingHorizontal: Spacing.md,
    paddingVertical: 6,
  },
  reconnectText: {
    ...Typography.caption,
    color: Colors.warning,
    fontWeight: '600',
  },
  errorText: {
    ...Typography.caption,
    color: Colors.danger,
    textAlign: 'center',
  },
  translationNoteCard: {
    backgroundColor: Colors.surfaceGlass,
    borderWidth: 1,
    borderColor: Colors.border,
    borderRadius: Radii.md,
    padding: Spacing.md,
    gap: 4,
  },
  translationNoteTitle: {
    fontSize: 10,
    fontWeight: '700',
    letterSpacing: 0.6,
    color: Colors.info,
  },
  translationNoteDesc: {
    ...Typography.caption,
    color: Colors.textSecondary,
    lineHeight: 17,
  },
  controlsDock: {
    flexDirection: 'row',
    justifyContent: 'space-evenly',
    paddingVertical: Spacing.sm,
  },
  controlItem: {
    alignItems: 'center',
    gap: 6,
  },
  controlCircle: {
    width: 58,
    height: 58,
    borderRadius: 29,
    backgroundColor: Colors.surfaceElevated,
    borderWidth: 1,
    borderColor: Colors.border,
    alignItems: 'center',
    justifyContent: 'center',
  },
  controlCircleActive: {
    backgroundColor: 'rgba(37, 99, 235, 0.32)',
    borderColor: Colors.brandSecondary,
  },
  controlLabel: {
    ...Typography.caption,
    color: Colors.textSecondary,
  },
  controlLabelActive: {
    color: Colors.brandSecondary,
    fontWeight: '600',
  },
  endCallBtn: {
    alignSelf: 'center',
    width: 68,
    height: 68,
    borderRadius: 34,
    backgroundColor: Colors.danger,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: Spacing.sm,
  },
});
