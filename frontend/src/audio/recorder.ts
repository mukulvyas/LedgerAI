/**
 * Microphone capture via getUserMedia (AEC/NS/AGC enabled) + AudioWorklet -> 16 kHz PCM16 chunks.
 */
export class Pcm16Recorder {
  private stream: MediaStream | null = null;
  private ctx: AudioContext | null = null;
  private workletNode: AudioWorkletNode | null = null;

  async start(onChunk: (pcm16: ArrayBuffer) => void): Promise<void> {
    this.stream = await navigator.mediaDevices.getUserMedia({
      audio: {
        channelCount: 1,
        echoCancellation: true,
        noiseSuppression: true,
        autoGainControl: true,
      },
    });
    const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
    this.ctx = new AudioCtx();
    await this.ctx.audioWorklet.addModule("/capture-worklet.js");
    const source = this.ctx.createMediaStreamSource(this.stream);
    this.workletNode = new AudioWorkletNode(this.ctx, "pcm16-capture-processor");
    this.workletNode.port.onmessage = (ev: MessageEvent<ArrayBuffer>) => {
      onChunk(ev.data);
    };
    source.connect(this.workletNode);
  }

  async stop(): Promise<void> {
    this.workletNode?.disconnect();
    this.workletNode = null;
    this.stream?.getTracks().forEach((t) => t.stop());
    this.stream = null;
    if (this.ctx) {
      await this.ctx.close();
      this.ctx = null;
    }
  }
}
