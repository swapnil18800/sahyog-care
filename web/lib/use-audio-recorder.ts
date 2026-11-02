'use client';
import { useEffect, useRef, useState } from 'react';

const MAX_SECONDS = 600;
const MAX_RAW_BYTES = 10 * 1024 * 1024;
const MAX_WAV_BYTES = 20 * 1024 * 1024;

/** Browser-only conversion avoids sending unsupported WebM audio to the provider. */
export async function recordingToWav(blob: Blob): Promise<Blob> {
  const context = new AudioContext();
  try {
    const decoded = await context.decodeAudioData(await blob.arrayBuffer());
    if (!decoded.duration || decoded.duration > MAX_SECONDS + 1)
      throw new Error('Record up to ten minutes at a time.');
    const rate = 16000;
    const frames = Math.ceil(decoded.duration * rate);
    if (44 + frames * 2 > MAX_WAV_BYTES)
      throw new Error('This recording is too large. Please use a shorter recording.');
    const offline = new OfflineAudioContext(1, frames, rate);
    const source = offline.createBufferSource();
    source.buffer = decoded;
    source.connect(offline.destination);
    source.start();
    const rendered = await offline.startRendering();
    const samples = rendered.getChannelData(0);
    const buffer = new ArrayBuffer(44 + samples.length * 2);
    const view = new DataView(buffer);
    const text = (at: number, value: string) => {
      for (let i = 0; i < value.length; i++) view.setUint8(at + i, value.charCodeAt(i));
    };
    text(0, 'RIFF');
    view.setUint32(4, buffer.byteLength - 8, true);
    text(8, 'WAVE');
    text(12, 'fmt ');
    view.setUint32(16, 16, true);
    view.setUint16(20, 1, true);
    view.setUint16(22, 1, true);
    view.setUint32(24, rate, true);
    view.setUint32(28, rate * 2, true);
    view.setUint16(32, 2, true);
    view.setUint16(34, 16, true);
    text(36, 'data');
    view.setUint32(40, samples.length * 2, true);
    for (let i = 0; i < samples.length; i++)
      view.setInt16(
        44 + i * 2,
        Math.round(
          Math.max(-1, Math.min(1, samples[i])) * (samples[i] < 0 ? 32768 : 32767),
        ),
        true,
      );
    return new Blob([buffer], { type: 'audio/wav' });
  } finally {
    await context.close();
  }
}

/** Release every microphone track, including a permission request resolved after unmount. */
export function useAudioRecorder(onReady: (blob: Blob) => void) {
  const [status, setStatus] = useState<
    'idle' | 'requesting' | 'recording' | 'stopping'
  >('idle');
  const [seconds, setSeconds] = useState(0);
  const [error, setError] = useState('');
  const [supported, setSupported] = useState(false);
  const recorder = useRef<MediaRecorder | null>(null);
  const stream = useRef<MediaStream | null>(null);
  const generation = useRef(0);
  const onReadyRef = useRef(onReady);
  onReadyRef.current = onReady;
  const release = () => {
    stream.current?.getTracks().forEach((track) => track.stop());
    stream.current = null;
  };
  const discard = () => {
    generation.current += 1;
    const active = recorder.current;
    recorder.current = null;
    if (active && active.state !== 'inactive') active.stop();
    release();
    setStatus('idle');
  };
  useEffect(() => {
    setSupported(
      !!navigator.mediaDevices?.getUserMedia &&
        typeof MediaRecorder !== 'undefined' &&
        typeof AudioContext !== 'undefined' &&
        typeof OfflineAudioContext !== 'undefined',
    );
    return () => {
      generation.current += 1;
      const active = recorder.current;
      recorder.current = null;
      if (active && active.state !== 'inactive') active.stop();
      release();
    };
  }, []);
  const stop = () => {
    if (recorder.current?.state === 'recording') {
      setStatus('stopping');
      recorder.current.stop();
      release();
    }
  };
  useEffect(() => {
    if (status !== 'recording') return;
    const started = Date.now();
    const timer = window.setInterval(() => {
      const elapsed = Math.floor((Date.now() - started) / 1000);
      setSeconds(elapsed);
      if (elapsed >= MAX_SECONDS) stop();
    }, 250);
    return () => window.clearInterval(timer);
  }, [status]);
  async function start() {
    if (status !== 'idle') return;
    setError('');
    setStatus('requesting');
    setSeconds(0);
    const token = ++generation.current;
    try {
      const media = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true },
        video: false,
      });
      if (token !== generation.current) {
        media.getTracks().forEach((track) => track.stop());
        return;
      }
      stream.current = media;
      const mimeType = [
        'audio/webm;codecs=opus',
        'audio/mp4',
        'audio/ogg;codecs=opus',
      ].find((type) => MediaRecorder.isTypeSupported(type));
      const active = new MediaRecorder(media, {
        ...(mimeType ? { mimeType } : {}),
        audioBitsPerSecond: 64000,
      });
      const chunks: Blob[] = [];
      let total = 0;
      let tooLarge = false;
      active.ondataavailable = (event) => {
        if (event.data.size) {
          total += event.data.size;
          if (total <= MAX_RAW_BYTES) chunks.push(event.data);
          else {
            tooLarge = true;
            if (active.state !== 'inactive') active.stop();
          }
        }
      };
      active.onerror = () => {
        if (token !== generation.current) return;
        generation.current += 1;
        release();
        recorder.current = null;
        setError('The microphone recording stopped unexpectedly. Please try again.');
        setStatus('idle');
      };
      active.onstop = () => {
        if (token !== generation.current) return;
        release();
        recorder.current = null;
        setStatus('idle');
        if (tooLarge) {
          setError(
            'This recording reached the size limit. Please record a shorter conversation.',
          );
          return;
        }
        if (!chunks.length) {
          setError('No audio was captured. Check the microphone and try again.');
          return;
        }
        onReadyRef.current(
          new Blob(chunks, { type: active.mimeType || mimeType || 'audio/webm' }),
        );
      };
      recorder.current = active;
      active.start(1000);
      setStatus('recording');
    } catch {
      if (token !== generation.current) return;
      release();
      recorder.current = null;
      setStatus('idle');
      setError(
        'Microphone access was not available. Allow microphone permission or enter the transcript manually.',
      );
    }
  }
  return { status, seconds, error, supported, start, stop, discard };
}
