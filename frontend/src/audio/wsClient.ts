export interface VoiceWsEvent {
  type: string;
  [key: string]: unknown;
}

export class VoiceWsClient {
  private ws: WebSocket | null = null;

  connect(
    url: string,
    handlers: {
      onAudio: (pcm: ArrayBuffer) => void;
      onEvent: (ev: VoiceWsEvent) => void;
      onClose?: () => void;
      onError?: () => void;
    }
  ): void {
    this.ws = new WebSocket(url);
    this.ws.binaryType = "arraybuffer";
    this.ws.onmessage = (msg) => {
      if (msg.data instanceof ArrayBuffer) {
        handlers.onAudio(msg.data);
        return;
      }
      try {
        const parsed = JSON.parse(String(msg.data)) as VoiceWsEvent;
        handlers.onEvent(parsed);
      } catch {
        // ignore malformed frame
      }
    };
    this.ws.onclose = () => handlers.onClose?.();
    this.ws.onerror = () => handlers.onError?.();
  }

  sendAudio(pcm16: ArrayBuffer): void {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(pcm16);
    }
  }

  sendJson(payload: Record<string, unknown>): void {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(payload));
    }
  }

  close(): void {
    this.ws?.close();
    this.ws = null;
  }
}
