// Converts mic samples to 16-bit PCM and posts 100 ms chunks.
class Recorder extends AudioWorkletProcessor {
  buffer = new Int16Array(1600);
  length = 0;
  process([input]) {
    for (const s of input[0] || []) {
      this.buffer[this.length++] = Math.max(-1, Math.min(1, s)) * 0x7fff;
      if (this.length === this.buffer.length) {
        this.port.postMessage(this.buffer.buffer.slice(0));
        this.length = 0;
      }
    }
    return true;
  }
}
registerProcessor("recorder", Recorder);
