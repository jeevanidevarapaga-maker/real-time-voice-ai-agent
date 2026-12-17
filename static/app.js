const button = document.getElementById("toggle");
const statusText = document.getElementById("status");
const log = document.getElementById("log");
const sessionId = crypto.randomUUID(); // same id until the page reloads

let ws, micStream, micContext, speaker;
let playing = [], nextTime = 0;
let bubbles = {}; // the unfinished transcript line for each role

async function start() {
  button.disabled = true;
  try {
    micStream = await navigator.mediaDevices.getUserMedia({
      audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true },
    });
    micContext = new AudioContext({ sampleRate: 16000 });
    speaker = new AudioContext({ sampleRate: 24000 });
    await micContext.audioWorklet.addModule("/static/recorder.js");
    const recorder = new AudioWorkletNode(micContext, "recorder");
    recorder.port.onmessage = (e) => {
      if (ws?.readyState === WebSocket.OPEN) ws.send(e.data);
    };

    const scheme = location.protocol === "https:" ? "wss" : "ws";
    ws = new WebSocket(`${scheme}://${location.host}/ws/${sessionId}`);
    ws.binaryType = "arraybuffer";
    ws.onopen = () => {
      micContext.createMediaStreamSource(micStream).connect(recorder);
      recorder.connect(micContext.destination); // silent; keeps the worklet running
      statusText.textContent = "Listening";
      button.textContent = "Stop";
      button.disabled = false;
    };
    ws.onmessage = onMessage;
    ws.onclose = stop;
  } catch (err) {
    stop();
    statusText.textContent = `Could not start: ${err.message}`;
  }
}

function onMessage({ data }) {
  if (data instanceof ArrayBuffer) return play(data);
  const msg = JSON.parse(data);
  if (msg.type === "transcript") showTranscript(msg);
  if (msg.type === "interrupted") { stopPlayback(); bubbles.agent = null; }
  if (msg.type === "turn_complete") bubbles = {};
  if (msg.type === "error") addLine("agent", `Error: ${msg.message}`);
}

// Queue each chunk right after the previous one so speech has no gaps.
function play(data) {
  const samples = Float32Array.from(new Int16Array(data), (v) => v / 0x8000);
  const buffer = speaker.createBuffer(1, samples.length, 24000);
  buffer.copyToChannel(samples, 0);
  const source = speaker.createBufferSource();
  source.buffer = buffer;
  source.connect(speaker.destination);
  nextTime = Math.max(nextTime, speaker.currentTime);
  source.start(nextTime);
  nextTime += buffer.duration;
  playing.push(source);
  source.onended = () => (playing = playing.filter((s) => s !== source));
}

// Barge-in: drop all queued audio as soon as the user interrupts.
function stopPlayback() {
  playing.forEach((s) => s.stop());
  playing = [];
  nextTime = 0;
}

function addLine(role, text) {
  const p = document.createElement("p");
  p.className = role;
  p.textContent = text;
  log.appendChild(p);
  p.scrollIntoView({ block: "nearest" });
  return p;
}

// Partial messages are pieces to append; the final one is the full sentence.
function showTranscript({ role, text, partial }) {
  const line = bubbles[role] || (bubbles[role] = addLine(role, ""));
  line.textContent = partial ? line.textContent + text : text;
  if (!partial) bubbles[role] = null;
}

function stop() {
  if (ws) { ws.onclose = null; ws.close(); ws = null; }
  micStream?.getTracks().forEach((t) => t.stop());
  stopPlayback();
  micContext?.close();
  speaker?.close();
  micStream = micContext = speaker = null;
  bubbles = {};
  statusText.textContent = "Not connected";
  button.textContent = "Start talking";
  button.disabled = false;
}

button.onclick = () => (ws ? stop() : start());
