class Pcm16CaptureProcessor extends AudioWorkletProcessor {
  constructor() {
    super();
    this._buffer = [];
    this._targetRate = 16000;
  }

  process(inputs) {
    const input = inputs[0];
    if (!input || !input[0]) return true;
    const channel = input[0];
    const ratio = sampleRate / this._targetRate;
    for (let i = 0; i < channel.length; i += ratio) {
      const idx = Math.floor(i);
      const s = Math.max(-1, Math.min(1, channel[idx]));
      this._buffer.push(s < 0 ? s * 0x8000 : s * 0x7fff);
    }
    // Emit ~100ms chunks (1600 samples @ 16kHz = 3200 bytes)
    while (this._buffer.length >= 1600) {
      const slice = this._buffer.splice(0, 1600);
      const pcm16 = new Int16Array(slice);
      this.port.postMessage(pcm16.buffer, [pcm16.buffer]);
    }
    return true;
  }
}

registerProcessor("pcm16-capture-processor", Pcm16CaptureProcessor);
