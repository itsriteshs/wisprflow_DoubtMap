import { writeFileSync } from "node:fs";

// Synthetic amplitude-modulated tones exercise transport and signal checks only.
const rate = 48_000;
const samples = 2 * rate;
const wav = Buffer.alloc(44 + samples * 2);
wav.write("RIFF");
wav.writeUInt32LE(wav.length - 8, 4);
wav.write("WAVEfmt ", 8);
wav.writeUInt32LE(16, 16);
wav.writeUInt16LE(1, 20);
wav.writeUInt16LE(1, 22);
wav.writeUInt32LE(rate, 24);
wav.writeUInt32LE(rate * 2, 28);
wav.writeUInt16LE(2, 32);
wav.writeUInt16LE(16, 34);
wav.write("data", 36);
wav.writeUInt32LE(samples * 2, 40);
for (let index = 0; index < samples; index += 1) {
  const elapsed = index / rate;
  const envelope = Math.max(0, Math.sin(elapsed * 2 * Math.PI * 5));
  const sample = envelope * 9000 * (Math.sin(elapsed * 2 * Math.PI * 210)
    + Math.sin(elapsed * 2 * Math.PI * 590) * 0.4);
  wav.writeInt16LE(Math.round(sample), 44 + index * 2);
}
writeFileSync("/tests/microphone.wav", wav);
