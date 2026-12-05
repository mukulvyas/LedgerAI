/**
 * 24 kHz PCM16 mono playback with a small jitter buffer and instant barge-in flush.
 */
export class Pcm24Player {
  private ctx: AudioContext | null = null;
  private nextTime = 0;
  private activeSources: Set<AudioBufferSourceNode> = new Set();
  private readonly sampleRate = 24000;
  private readonly jitterSeconds = 0.04;

  private ensureContext(): AudioContext {
    if (!this.ctx) {
      const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      this.ctx = new AudioCtx({ sampleRate: this.sampleRate });
    }
    if (this.ctx.state === "suspended") {
      void this.ctx.resume();
    }
    return this.ctx;
  }

  enqueue(pcmBytes: ArrayBuffer): void {
    if (pcmBytes.byteLength < 2) return;
    const ctx = this.ensureContext();
    const int16 = new Int16Array(pcmBytes);
    const float32 = new Float32Array(int16.length);
    for (let i = 0; i < int16.length; i++) {
      float32[i] = int16[i] / 32768;
    }

    const buffer = ctx.createBuffer(1, float32.length, this.sampleRate);
    buffer.copyToChannel(float32, 0);

    const src = ctx.createBufferSource();
    src.buffer = buffer;
    src.connect(ctx.destination);

    const now = ctx.currentTime;
    if (this.nextTime < now) {
      this.nextTime = now + this.jitterSeconds;
    }
    src.start(this.nextTime);
    this.nextTime += buffer.duration;
    this.activeSources.add(src);
    src.onended = () => {
      this.activeSources.delete(src);
    };
  }

  /** Immediately stop all queued audio on server `interrupted` event (barge-in). */
  flush(): void {
    for (const src of this.activeSources) {
      try {
        src.stop();
      } catch {
        // already stopped
      }
    }
    this.activeSources.clear();
    if (this.ctx) {
      this.nextTime = this.ctx.currentTime;
    }
  }

  async close(): Promise<void> {
    this.flush();
    if (this.ctx) {
      await this.ctx.close();
      this.ctx = null;
    }
  }
}
