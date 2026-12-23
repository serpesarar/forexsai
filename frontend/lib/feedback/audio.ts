/** Küçük sentezleyici: ses dosyası indirmez, notaları Web Audio ile üretir. */
import { ATTACK_MS, NOTE, type AudioCue } from "./tokens";

const LOWPASS_HZ = 3200;
const OVERTONE_RATIO = 2;
const OVERTONE_GAIN = 0.18;
const SILENCE = 0.0001;
const TAIL_S = 0.03;

let ctx: AudioContext | null = null;
let master: GainNode | null = null;

interface AudioSessionNavigator extends Navigator { audioSession?: { type: string } }

/** iOS: "ambient" oturum sessiz anahtarına uyar ve çalan müziği kesmez. */
function useAmbientSession() {
  const session = (navigator as AudioSessionNavigator).audioSession;
  if (session) session.type = "ambient";
}

/** Tarayıcılar sesi ancak kullanıcı dokunuşundan sonra açar; ilk dokunuşta çağrılır. */
export function unlockAudio(): void {
  if (typeof window === "undefined" || !window.AudioContext) return;
  if (!ctx) {
    useAmbientSession();
    ctx = new AudioContext({ latencyHint: "interactive" });
    const filter = new BiquadFilterNode(ctx, { type: "lowpass", frequency: LOWPASS_HZ, Q: 0.5 });
    master = new GainNode(ctx, { gain: 1 });
    master.connect(filter).connect(ctx.destination);
  }
  if (ctx.state !== "running") ctx.resume().catch(() => {});
}

function playNote(ac: AudioContext, target: AudioNode, hz: number, start: number, decay: number, level: number) {
  const env = new GainNode(ac, { gain: SILENCE });
  const peak = start + ATTACK_MS / 1000;
  const end = peak + decay;
  env.gain.setValueAtTime(SILENCE, start);
  env.gain.exponentialRampToValueAtTime(Math.max(level, SILENCE), peak);
  env.gain.exponentialRampToValueAtTime(SILENCE, end);
  env.connect(target);

  const overtone = new GainNode(ac, { gain: OVERTONE_GAIN });
  overtone.connect(env);
  const body = new OscillatorNode(ac, { type: "sine", frequency: hz });
  const shine = new OscillatorNode(ac, { type: "triangle", frequency: hz * OVERTONE_RATIO });
  body.connect(env);
  shine.connect(overtone);
  body.onended = () => env.disconnect();
  for (const osc of [body, shine]) {
    osc.start(start);
    osc.stop(end + TAIL_S);
  }
}

export function playCue(cue: AudioCue, gain: number): void {
  // Ses henüz açılmadıysa kuyruğa alma: gecikmiş ses hiç olmamasından kötüdür
  if (!ctx || !master || ctx.state !== "running") return;
  const t0 = ctx.currentTime;
  for (const [note, ms] of cue.notes) {
    playNote(ctx, master, NOTE[note], t0 + ms / 1000, cue.decay / 1000, cue.level * gain);
  }
}
