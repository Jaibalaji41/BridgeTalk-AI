import { getSignalingWebSocketUrl } from './api';
import { SignalingEvent } from '../types/domain';

type EventListener = (event: SignalingEvent) => void;
type ConnectionListener = (connected: boolean) => void;

/**
 * Authenticated WebSocket signaling client for real-time 1-to-1 call invitations,
 * accept/reject/cancel transitions, and missed-call / hang-up events.
 */
export class CallSignalingClient {
  private ws: WebSocket | null = null;
  private token: string | null = null;
  private shouldReconnect = false;
  private reconnectAttempt = 0;
  private reconnectTimer: ReturnType<typeof setTimeout> | null = null;
  private heartbeatTimer: ReturnType<typeof setInterval> | null = null;
  private listeners = new Set<EventListener>();
  private connectionListeners = new Set<ConnectionListener>();

  connect(accessToken: string): void {
    if (this.token === accessToken && this.ws && this.ws.readyState <= WebSocket.OPEN) {
      return;
    }
    this.disconnect();
    this.token = accessToken;
    this.shouldReconnect = true;
    this.openSocket();
  }

  disconnect(): void {
    this.shouldReconnect = false;
    this.token = null;
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
    if (this.heartbeatTimer) {
      clearInterval(this.heartbeatTimer);
      this.heartbeatTimer = null;
    }
    if (this.ws) {
      try {
        this.ws.close();
      } catch {
        // Ignore close errors
      }
      this.ws = null;
    }
    this.notifyConnection(false);
  }

  subscribe(listener: EventListener): () => void {
    this.listeners.add(listener);
    return () => {
      this.listeners.delete(listener);
    };
  }

  subscribeConnection(listener: ConnectionListener): () => void {
    this.connectionListeners.add(listener);
    return () => {
      this.connectionListeners.delete(listener);
    };
  }

  private openSocket(): void {
    if (!this.token) return;
    const url = getSignalingWebSocketUrl(this.token);
    const socket = new WebSocket(url);
    this.ws = socket;

    socket.onopen = () => {
      this.reconnectAttempt = 0;
      this.notifyConnection(true);
      if (this.heartbeatTimer) clearInterval(this.heartbeatTimer);
      this.heartbeatTimer = setInterval(() => {
        if (this.ws?.readyState === WebSocket.OPEN) {
          this.ws.send('ping');
        }
      }, 20000);
    };

    socket.onmessage = (msg) => {
      try {
        const parsed = JSON.parse(String(msg.data)) as SignalingEvent;
        this.listeners.forEach((listener) => listener(parsed));
      } catch {
        // Ignore malformed messages
      }
    };

    socket.onclose = () => {
      this.notifyConnection(false);
      if (this.heartbeatTimer) {
        clearInterval(this.heartbeatTimer);
        this.heartbeatTimer = null;
      }
      if (this.shouldReconnect && this.token) {
        const delayMs = Math.min(15000, 1000 * Math.pow(2, this.reconnectAttempt));
        this.reconnectAttempt += 1;
        this.reconnectTimer = setTimeout(() => {
          this.openSocket();
        }, delayMs);
      }
    };

    socket.onerror = () => {
      // onclose handles reconnection
    };
  }

  private notifyConnection(connected: boolean): void {
    this.connectionListeners.forEach((cb) => cb(connected));
  }
}

export const callSignalingClient = new CallSignalingClient();
