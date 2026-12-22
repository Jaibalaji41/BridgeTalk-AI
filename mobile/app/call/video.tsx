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
  RefreshCw,
  Video,
  VideoOff,
  Volume2,
} from 'lucide-react-native';
import { LiveKitRoom, VideoTrack } from '@livekit/react-native';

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

export default function VideoCallScreen() {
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
    refreshLiveKitToken,
    clearCallState,
  } = useCall();

  const [roomError, setRoomError] = useState<string | null>(null);
  const { speakerEnabled, toggleSpeaker } = useAudioRouting(true);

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
        gradientColors={Colors.gradientCallVideo}
        style={styles.endedContainer}
      >
        <Avatar name={displayName} size={96} />
        <Text style={styles.endedTitle}>{displayName}</Text>
        <Text style={styles.endedReason}>{callError || 'Video call ended.'}</Text>
        <Button label="Return to App" onPress={handleClose} />
      </ScreenContainer>
    );
  }

  if (phase === 'outgoing_ringing') {
    return (
      <ScreenContainer
        edges={['top', 'bottom']}
        gradientColors={Colors.gradientCallVideo}
        style={styles.container}
      >
        <View style={styles.topOverlay}>
          <View style={styles.peerPill}>
            <Text style={styles.peerTitle}>{displayName}</Text>
            <Text style={styles.timer}>Ringing • {ringRemainingSeconds}s</Text>
          </View>
          <View style={styles.bridgeRow}>
            <LanguageBadge code={myLang} compact />
            <ArrowLeftRight size={14} color={Colors.brandSecondary} />
            <LanguageBadge code={remoteLang} compact />
          </View>
        </View>

        <View style={styles.videoStage}>
          <Avatar name={displayName} size={104} />
          <Text style={styles.stageLabel}>Calling {displayName}...</Text>
          <Text style={styles.stageSub}>
            Video stream connects as soon as the recipient accepts.
          </Text>
          {callError ? <Text style={styles.errorText}>{callError}</Text> : null}
        </View>

        <Pressable
          accessibilityRole="button"
          accessibilityLabel="Cancel Video Call"
          onPress={async () => {
            await cancelOutgoingCall();
            router.back();
          }}
          style={styles.cancelCircleBtn}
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
        gradientColors={Colors.gradientCallVideo}
        style={styles.endedContainer}
      >
        <AlertCircle size={44} color={Colors.danger} />
        <Text style={styles.endedTitle}>LiveKit Unavailable</Text>
        <Text style={styles.endedReason}>
          {callError ||
            'Backend did not return LiveKit room credentials. Verify LIVEKIT_URL, LIVEKIT_API_KEY, and LIVEKIT_API_SECRET.'}
        </Text>
        <Button label="Retry Token" onPress={() => refreshLiveKitToken()} />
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
      video={true}
      options={{
        adaptiveStream: { pixelDensity: 'screen' },
        dynacast: true,
      }}
      onError={(err) => setRoomError(err.message)}
    >
      <ActiveVideoRoomContent
        callId={activeCall?.id}
        currentUserId={user?.id || ''}
        displayName={displayName}
        localUserName={user?.full_name || 'You'}
        myLang={myLang}
        remoteLang={remoteLang}
        speakerEnabled={speakerEnabled}
        onToggleSpeaker={toggleSpeaker}
        roomError={roomError}
        onRefreshToken={refreshLiveKitToken}
        onEndCall={async (duration) => {
          await endCurrentCall(duration);
          router.back();
        }}
      />
    </LiveKitRoom>
  );
}

function ActiveVideoRoomContent({
  callId,
  currentUserId,
  displayName,
  localUserName,
  myLang,
  remoteLang,
  speakerEnabled,
  onToggleSpeaker,
  roomError,
  onRefreshToken,
  onEndCall,
}: {
  callId?: string;
  currentUserId: string;
  displayName: string;
  localUserName: string;
  myLang: SupportedLanguageCode;
  remoteLang: SupportedLanguageCode;
  speakerEnabled: boolean;
  onToggleSpeaker: () => void;
  roomError: string | null;
  onRefreshToken: () => Promise<unknown>;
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
    isCameraEnabled,
    facingMode,
    remoteParticipant,
    localCameraTrackRef,
    remoteCameraTrackRef,
    toggleMicrophone,
    toggleCamera,
    switchCamera,
  } = useLiveKitCallControls(true);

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
      gradientColors={Colors.gradientCallVideo}
      style={styles.container}
    >
      <View style={styles.topOverlay}>
        <View style={styles.peerPill}>
          <Text style={styles.peerTitle}>{displayName}</Text>
          <View style={styles.statusRow}>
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
            <Text style={styles.timer}>
              {statusLabel} • {formattedDuration}
            </Text>
          </View>
        </View>
        <View style={styles.bridgeRow}>
          <LanguageBadge code={myLang} compact />
          <ArrowLeftRight size={13} color={Colors.brandSecondary} />
          <LanguageBadge code={remoteLang} compact />
        </View>
      </View>

      <View style={styles.videoStage}>
        {remoteCameraTrackRef ? (
          <VideoTrack
            trackRef={remoteCameraTrackRef}
            style={styles.remoteVideo}
            objectFit="cover"
            zOrder={0}
          />
        ) : (
          <View style={styles.remotePlaceholder}>
            <Avatar
              name={displayName}
              size={96}
              online={Boolean(remoteParticipant)}
            />
            <Text style={styles.stageLabel}>
              {remoteParticipant
                ? `${displayName}'s camera is off`
                : `Waiting for ${displayName} to join...`}
            </Text>
          </View>
        )}

        {/* Self-view Picture-in-Picture */}
        <View style={styles.selfPip}>
          {isCameraEnabled && localCameraTrackRef ? (
            <VideoTrack
              trackRef={localCameraTrackRef}
              style={styles.selfVideo}
              objectFit="cover"
              mirror={facingMode === 'user'}
              zOrder={1}
            />
          ) : (
            <View style={styles.selfOff}>
              <VideoOff size={24} color={Colors.textMuted} />
              <Text style={styles.pipLabel}>
                {isCameraEnabled ? localUserName : 'Cam Off'}
              </Text>
            </View>
          )}
        </View>

        {isReconnecting ? (
          <Pressable
            onPress={() => onRefreshToken()}
            style={styles.reconnectBanner}
          >
            <Text style={styles.reconnectText}>
              Reconnecting to LiveKit... Tap to refresh token
            </Text>
          </Pressable>
        ) : null}
        {roomError ? (
          <View style={styles.errorBanner}>
            <Text style={styles.errorText}>{roomError}</Text>
          </View>
        ) : null}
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

      <View style={styles.bottomDock}>
        <Pressable
          accessibilityRole="button"
          accessibilityLabel={isMicMuted ? 'Unmute microphone' : 'Mute microphone'}
          onPress={() => toggleMicrophone()}
          style={[styles.dockBtn, isMicMuted && styles.dockBtnActive]}
        >
          {isMicMuted ? (
            <MicOff size={21} color={Colors.danger} strokeWidth={2.2} />
          ) : (
            <Mic size={21} color={Colors.textPrimary} strokeWidth={2.2} />
          )}
        </Pressable>

        <Pressable
          accessibilityRole="button"
          accessibilityLabel={isCameraEnabled ? 'Disable camera' : 'Enable camera'}
          onPress={() => toggleCamera()}
          style={[styles.dockBtn, !isCameraEnabled && styles.dockBtnActive]}
        >
          {isCameraEnabled ? (
            <Video size={21} color={Colors.textPrimary} strokeWidth={2.2} />
          ) : (
            <VideoOff size={21} color={Colors.danger} strokeWidth={2.2} />
          )}
        </Pressable>

        <Pressable
          accessibilityRole="button"
          accessibilityLabel="Switch front or rear camera"
          onPress={() => switchCamera()}
          style={styles.dockBtn}
        >
          <RefreshCw size={20} color={Colors.textPrimary} strokeWidth={2.2} />
        </Pressable>

        <Pressable
          accessibilityRole="button"
          accessibilityLabel={speakerEnabled ? 'Switch to earpiece' : 'Switch to speaker'}
          onPress={onToggleSpeaker}
          style={[styles.dockBtn, speakerEnabled && styles.dockBtnActive]}
        >
          {speakerEnabled ? (
            <Volume2 size={21} color={Colors.brandSecondary} strokeWidth={2.2} />
          ) : (
            <PhoneCall size={20} color={Colors.textPrimary} strokeWidth={2.2} />
          )}
        </Pressable>

        <Pressable
          accessibilityRole="button"
          accessibilityLabel={liveCaptions.captionsEnabled ? 'Hide captions' : 'Show captions'}
          onPress={() => liveCaptions.toggleCaptionsEnabled()}
          style={[
            styles.dockBtn,
            liveCaptions.captionsEnabled && styles.dockBtnActive,
          ]}
        >
          <Captions
            size={21}
            color={
              liveCaptions.captionsEnabled
                ? Colors.brandSecondary
                : Colors.textSecondary
            }
            strokeWidth={2.2}
          />
        </Pressable>

        <Pressable
          accessibilityRole="button"
          accessibilityLabel="End Video Call"
          onPress={() => onEndCall(elapsedSeconds)}
          style={styles.endBtn}
        >
          <PhoneOff size={22} color={Colors.textOnBrand} strokeWidth={2.2} />
        </Pressable>
      </View>
    </ScreenContainer>
  );
}

const styles = StyleSheet.create({
  container: {
    paddingHorizontal: Spacing.md,
    paddingVertical: Spacing.sm,
    justifyContent: 'space-between',
    gap: Spacing.sm,
  },
  endedContainer: {
    paddingHorizontal: Spacing.xl,
    alignItems: 'center',
    justifyContent: 'center',
    gap: Spacing.md,
  },
  endedTitle: {
    ...Typography.display,
    color: Colors.textPrimary,
    textAlign: 'center',
  },
  endedReason: {
    ...Typography.body,
    color: Colors.textSecondary,
    textAlign: 'center',
  },
  topOverlay: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: Spacing.xs,
  },
  peerPill: {
    gap: 2,
  },
  peerTitle: {
    ...Typography.heading,
    color: Colors.textPrimary,
  },
  statusRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  statusDot: {
    width: 7,
    height: 7,
    borderRadius: 4,
  },
  timer: {
    ...Typography.caption,
    color: Colors.brandSecondary,
    fontWeight: '600',
  },
  bridgeRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  videoStage: {
    flex: 1,
    borderRadius: Radii.xl,
    backgroundColor: Colors.surface,
    borderWidth: 1,
    borderColor: Colors.border,
    overflow: 'hidden',
    position: 'relative',
    justifyContent: 'center',
    alignItems: 'center',
  },
  remoteVideo: {
    ...StyleSheet.absoluteFillObject,
  },
  remotePlaceholder: {
    alignItems: 'center',
    gap: Spacing.sm,
    padding: Spacing.lg,
  },
  stageLabel: {
    ...Typography.heading,
    color: Colors.textPrimary,
    marginTop: Spacing.xs,
    textAlign: 'center',
  },
  stageSub: {
    ...Typography.caption,
    color: Colors.textSecondary,
    textAlign: 'center',
    maxWidth: 260,
  },
  selfPip: {
    position: 'absolute',
    top: Spacing.md,
    right: Spacing.md,
    width: 96,
    height: 136,
    borderRadius: Radii.md,
    backgroundColor: Colors.surfaceElevated,
    borderWidth: 1,
    borderColor: Colors.borderStrong,
    overflow: 'hidden',
  },
  selfVideo: {
    flex: 1,
  },
  selfOff: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
  },
  pipLabel: {
    ...Typography.caption,
    color: Colors.textSecondary,
  },
  reconnectBanner: {
    position: 'absolute',
    bottom: Spacing.md,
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
  errorBanner: {
    position: 'absolute',
    bottom: Spacing.md,
    backgroundColor: Colors.dangerSoft,
    borderRadius: Radii.md,
    paddingHorizontal: Spacing.md,
    paddingVertical: 6,
  },
  errorText: {
    ...Typography.caption,
    color: '#FCA5A5',
    textAlign: 'center',
  },
  cancelCircleBtn: {
    alignSelf: 'center',
    width: 68,
    height: 68,
    borderRadius: 34,
    backgroundColor: Colors.danger,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: Spacing.sm,
  },
  bottomDock: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-around',
    backgroundColor: Colors.surfaceGlass,
    borderWidth: 1,
    borderColor: Colors.border,
    borderRadius: Radii.xl,
    paddingVertical: Spacing.sm + 2,
    paddingHorizontal: Spacing.sm,
  },
  dockBtn: {
    width: 46,
    height: 46,
    borderRadius: 23,
    backgroundColor: Colors.surfaceElevated,
    borderWidth: 1,
    borderColor: Colors.border,
    alignItems: 'center',
    justifyContent: 'center',
  },
  dockBtnActive: {
    backgroundColor: 'rgba(37, 99, 235, 0.35)',
    borderWidth: 1,
    borderColor: Colors.brandSecondary,
  },
  endBtn: {
    width: 54,
    height: 46,
    borderRadius: 23,
    backgroundColor: Colors.danger,
    alignItems: 'center',
    justifyContent: 'center',
  },
});
