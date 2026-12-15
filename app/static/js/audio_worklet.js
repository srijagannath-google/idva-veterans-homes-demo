/* Web Audio 16kHz PCM mic capture, 24kHz PCM playback, and live WAV-to-WebSocket streaming. */

window.IDVAAudio = (() => {
  let captureCtx = null;
  let micStream = null;
  let processorNode = null;
  let playbackCtx = null;
  let nextPlayTime = 0;
  let isPlayingOutput = false;
  let isPttHeld = false;

  function downsampleFloat32ToInt16(float32Array, inputSampleRate, targetRate = 16000) {
    if (inputSampleRate === targetRate) {
      const out = new Int16Array(float32Array.length);
      for (let i = 0; i < float32Array.length; i++) {
        const s = Math.max(-1, Math.min(1, float32Array[i]));
        out[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
      }
      return out;
    }
    const ratio = inputSampleRate / targetRate;
    const newLen = Math.round(float32Array.length / ratio);
    const out = new Int16Array(newLen);
    let offsetResult = 0;
    let offsetBuffer = 0;
    while (offsetResult < out.length) {
      const nextOffsetBuffer = Math.round((offsetResult + 1) * ratio);
      let accum = 0;
      let count = 0;
      for (let i = offsetBuffer; i < nextOffsetBuffer && i < float32Array.length; i++) {
        accum += float32Array[i];
        count++;
      }
      const avg = count > 0 ? accum / count : 0;
      const clamped = Math.max(-1, Math.min(1, avg));
      out[offsetResult] = clamped < 0 ? clamped * 0x8000 : clamped * 0x7fff;
      offsetResult++;
      offsetBuffer = nextOffsetBuffer;
    }
    return out;
  }

  function bytesToBase64(uint8Arr) {
    let binary = "";
    const chunk = 0x8000;
    for (let i = 0; i < uint8Arr.length; i += chunk) {
      binary += String.fromCharCode.apply(null, uint8Arr.subarray(i, i + chunk));
    }
    return btoa(binary);
  }

  function int16ToBase64(int16Arr) {
    return bytesToBase64(new Uint8Array(int16Arr.buffer));
  }

  function ensurePlaybackCtx() {
    if (!playbackCtx) {
      playbackCtx = new (window.AudioContext || window.webkitAudioContext)({ sampleRate: 24000 });
      nextPlayTime = playbackCtx.currentTime;
    }
    if (playbackCtx.state === "suspended") {
      playbackCtx.resume();
    }
    return playbackCtx;
  }

  function playPcm24kBase64(b64) {
    const ctx = ensurePlaybackCtx();
    const binary = atob(b64);
    const bytes = new Uint8Array(binary.length);
    for (let i = 0; i < binary.length; i++) {
      bytes[i] = binary.charCodeAt(i);
    }
    const int16 = new Int16Array(bytes.buffer);
    const float32 = new Float32Array(int16.length);
    for (let i = 0; i < int16.length; i++) {
      float32[i] = int16[i] / 0x8000;
    }
    const audioBuf = ctx.createBuffer(1, float32.length, 24000);
    audioBuf.getChannelData(0).set(float32);

    const src = ctx.createBufferSource();
    src.buffer = audioBuf;
    src.connect(ctx.destination);
    const startAt = Math.max(ctx.currentTime, nextPlayTime);
    isPlayingOutput = true;
    src.onended = () => {
      if (playbackCtx && playbackCtx.currentTime >= nextPlayTime - 0.05) {
        isPlayingOutput = false;
      }
    };
    src.start(startAt);
    nextPlayTime = startAt + audioBuf.duration;
  }

  async function playWavUrl(wavUrl) {
    const resp = await fetch(wavUrl);
    if (!resp.ok) {
      throw new Error(`Audio clip unavailable (${resp.status}): ${wavUrl}`);
    }
    const arrayBuf = await resp.arrayBuffer();
    const rawBytes = new Uint8Array(arrayBuf.slice(0));
    const ctx = ensurePlaybackCtx();
    const decoded = await ctx.decodeAudioData(arrayBuf.slice(0));
    await new Promise((resolve) => {
      const src = ctx.createBufferSource();
      src.buffer = decoded;
      src.connect(ctx.destination);
      isPlayingOutput = true;
      src.onended = () => {
        isPlayingOutput = false;
        resolve();
      };
      src.start(0);
    });
    return rawBytes;
  }

  async function playAndStreamWavToWs(wavUrl, ws) {
    const resp = await fetch(wavUrl);
    if (!resp.ok) {
      throw new Error(`Audio clip unavailable (${resp.status}): ${wavUrl}`);
    }
    const arrayBuf = await resp.arrayBuffer();
    const pcmBytes = new Uint8Array(arrayBuf.slice(44)); // 44-byte RIFF header stripped -> 16kHz mono Int16 PCM

    // Play audibly for the room while streaming exact 16kHz PCM frames into live Gemini WSS
    const ctx = ensurePlaybackCtx();
    const decoded = await ctx.decodeAudioData(arrayBuf.slice(0));
    const playPromise = new Promise((resolve) => {
      const src = ctx.createBufferSource();
      src.buffer = decoded;
      src.connect(ctx.destination);
      isPlayingOutput = true;
      src.onended = () => {
        isPlayingOutput = false;
        resolve();
      };
      src.start(0);
    });

    const chunkSize = 8192;
    for (let offset = 0; offset < pcmBytes.length; offset += chunkSize) {
      if (ws.readyState !== WebSocket.OPEN) break;
      const slice = pcmBytes.subarray(offset, offset + chunkSize);
      ws.send(JSON.stringify({ type: "audio_chunk", pcm_b64: bytesToBase64(slice) }));
      await new Promise((r) => setTimeout(r, 120));
    }

    await playPromise;
    if (ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ type: "audio_end" }));
    }
  }

  async function startPttCapture(onPcmChunkB64) {
    micStream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
    });
    captureCtx = new (window.AudioContext || window.webkitAudioContext)();
    const source = captureCtx.createMediaStreamSource(micStream);
    processorNode = captureCtx.createScriptProcessor(4096, 1, 1);
    processorNode.onaudioprocess = (ev) => {
      if (!isPttHeld || isPlayingOutput) return;
      const input = ev.inputBuffer.getChannelData(0);
      const pcm16 = downsampleFloat32ToInt16(input, captureCtx.sampleRate, 16000);
      onPcmChunkB64(int16ToBase64(pcm16));
    };
    source.connect(processorNode);
    processorNode.connect(captureCtx.destination);
  }

  function setPttActive(active) {
    isPttHeld = Boolean(active);
  }

  function stopCapture() {
    isPttHeld = false;
    if (processorNode) {
      processorNode.disconnect();
      processorNode = null;
    }
    if (micStream) {
      micStream.getTracks().forEach((t) => t.stop());
      micStream = null;
    }
    if (captureCtx) {
      captureCtx.close();
      captureCtx = null;
    }
  }

  async function recordOneShotPcm16(durationMs = 6000) {
    const chunks = [];
    await startPttCapture((b64) => chunks.push(b64));
    setPttActive(true);
    await new Promise((resolve) => setTimeout(resolve, durationMs));
    stopCapture();
    const byteArrays = chunks.map((b64) => {
      const bin = atob(b64);
      const arr = new Uint8Array(bin.length);
      for (let i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i);
      return arr;
    });
    const totalLen = byteArrays.reduce((acc, a) => acc + a.length, 0);
    const merged = new Uint8Array(totalLen);
    let offset = 0;
    for (const arr of byteArrays) {
      merged.set(arr, offset);
      offset += arr.length;
    }
    return new Blob([merged.buffer], { type: "audio/pcm" });
  }

  return {
    playPcm24kBase64,
    playWavUrl,
    playAndStreamWavToWs,
    startPttCapture,
    setPttActive,
    stopCapture,
    recordOneShotPcm16,
  };
})();
