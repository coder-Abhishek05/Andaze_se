"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import {
  AlertCircle,
  Camera,
  Film,
  Globe,
  Mic,
  PlayCircle,
  RotateCcw,
  Sparkles,
  Square,
  UploadCloud,
  Video,
} from "lucide-react";
import { getJob, getUploadUrl, putFile, SAMPLE_ID, startProcessing } from "@/lib/api";
import type { JobStatus } from "@/lib/types";
import ProcessingStepper from "./ProcessingStepper";

const MAX_MB = 500;

type CaptureTab = "upload" | "video" | "audio";

const LANGUAGES = [
  { code: "hi-IN", label: "Hindi / Hinglish (recommended)" },
  { code: "en-IN", label: "Indian English" },
  { code: "ta-IN", label: "Tamil" },
  { code: "bn-IN", label: "Bengali" },
  { code: "mr-IN", label: "Marathi" },
  { code: "te-IN", label: "Telugu" },
  { code: "gu-IN", label: "Gujarati" },
  { code: "pa-IN", label: "Punjabi" },
  { code: "es-ES", label: "Spanish" },
  { code: "fr-FR", label: "French" },
  { code: "auto", label: "Auto-detect (less accurate)" },
];

const fmtClock = (sec: number) =>
  `${String(Math.floor(sec / 60)).padStart(2, "0")}:${String(sec % 60).padStart(2, "0")}`;

export default function UploadFlow() {
  const router = useRouter();
  const input = useRef<HTMLInputElement>(null);
  const liveVideoRef = useRef<HTMLVideoElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const previewUrlRef = useRef<string | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const animRef = useRef<number>(0);
  const audioCtxRef = useRef<AudioContext | null>(null);

  const [tab, setTab] = useState<CaptureTab>("upload");
  const [drag, setDrag] = useState(false);
  const [lang, setLang] = useState("hi-IN");
  const [status, setStatus] = useState<JobStatus | null>(null);
  const [message, setMessage] = useState<string>();
  const [pct, setPct] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // Recording state
  const [previewReady, setPreviewReady] = useState(false);
  const [recording, setRecording] = useState(false);
  const [recSec, setRecSec] = useState(0);
  const [recordedFile, setRecordedFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);

  const stopTracks = useCallback(() => {
    if (animRef.current) {
      cancelAnimationFrame(animRef.current);
      animRef.current = 0;
    }
    if (audioCtxRef.current) {
      audioCtxRef.current.close().catch(() => {});
      audioCtxRef.current = null;
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    if (liveVideoRef.current) {
      liveVideoRef.current.srcObject = null;
    }
    setPreviewReady(false);
  }, []);

  // Only clean up tracks and object URLs on unmount (never mid-recording!)
  useEffect(() => {
    return () => {
      if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
        try {
          mediaRecorderRef.current.stop();
        } catch {}
      }
      stopTracks();
      if (previewUrlRef.current) {
        URL.revokeObjectURL(previewUrlRef.current);
        previewUrlRef.current = null;
      }
    };
  }, [stopTracks]);

  useEffect(() => {
    if (!recording) return;
    const id = window.setInterval(() => setRecSec((s) => s + 1), 1000);
    return () => window.clearInterval(id);
  }, [recording]);

  const clearRecordedFile = useCallback(() => {
    setRecordedFile(null);
    setPreviewUrl(null);
    if (previewUrlRef.current) {
      URL.revokeObjectURL(previewUrlRef.current);
      previewUrlRef.current = null;
    }
  }, []);

  const resetRecording = useCallback(() => {
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
      try {
        mediaRecorderRef.current.stop();
      } catch {}
    }
    stopTracks();
    setRecording(false);
    setRecSec(0);
    setNotice(null);
    clearRecordedFile();
  }, [stopTracks, clearRecordedFile]);

  const switchTab = (next: CaptureTab) => {
    if (recording) return;
    resetRecording();
    setError(null);
    setTab(next);
  };

  const drawWaveform = (stream: MediaStream) => {
    try {
      const AudioCtx =
        window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      const ctx = new AudioCtx();
      audioCtxRef.current = ctx;
      const src = ctx.createMediaStreamSource(stream);
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 64;
      src.connect(analyser);
      const data = new Uint8Array(analyser.frequencyBinCount);

      const render = () => {
        const canvas = canvasRef.current;
        if (!canvas) return;
        const g = canvas.getContext("2d");
        if (!g) return;
        analyser.getByteFrequencyData(data);
        g.clearRect(0, 0, canvas.width, canvas.height);
        const barW = canvas.width / data.length;
        for (let i = 0; i < data.length; i++) {
          const h = Math.max(4, (data[i] / 255) * (canvas.height - 8));
          g.fillStyle = "#C85A32";
          g.beginPath();
          g.roundRect(i * barW + 2, (canvas.height - h) / 2, Math.max(2, barW - 4), h, 3);
          g.fill();
        }
        animRef.current = requestAnimationFrame(render);
      };
      render();
    } catch {
      /* ignore visualizer fallback */
    }
  };

  const acquireStream = async (kind: "video" | "audio"): Promise<MediaStream> => {
    if (typeof window !== "undefined" && !window.isSecureContext) {
      throw new Error("Camera & microphone require http://localhost:3000 (not an insecure LAN IP).");
    }
    if (!navigator.mediaDevices?.getUserMedia) {
      throw new Error("Your browser does not support camera/microphone recording here. Try Upload File instead.");
    }
    if (kind === "audio") {
      return navigator.mediaDevices.getUserMedia({ audio: true });
    }
    try {
      return await navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: "environment" } }, audio: true });
    } catch (firstErr) {
      // Fallback: if microphone is missing/busy, still allow camera-only video capture
      try {
        const camOnly = await navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: "environment" } }, audio: false });
        setNotice("No microphone detected — recording video only.");
        return camOnly;
      } catch {
        throw firstErr;
      }
    }
  };

  const attachPreview = async (stream: MediaStream) => {
    if (liveVideoRef.current) {
      liveVideoRef.current.srcObject = stream;
      liveVideoRef.current.muted = true;
      await liveVideoRef.current.play().catch(() => {});
    }
    setPreviewReady(true);
  };

  const openCameraPreview = async () => {
    setError(null);
    setNotice(null);
    clearRecordedFile();
    stopTracks();
    try {
      const stream = await acquireStream("video");
      streamRef.current = stream;
      await attachPreview(stream);
    } catch (e) {
      stopTracks();
      setError(`Camera/mic error: ${(e as Error).message}`);
    }
  };

  const createRecorder = (stream: MediaStream, kind: "video" | "audio"): MediaRecorder => {
    const candidates =
      kind === "video"
        ? ["video/webm;codecs=vp8,opus", "video/webm;codecs=vp9,opus", "video/webm", "video/mp4"]
        : ["audio/webm;codecs=opus", "audio/webm", "audio/ogg", "audio/mp4"];
    for (const mimeType of candidates) {
      if (typeof MediaRecorder.isTypeSupported === "function" && MediaRecorder.isTypeSupported(mimeType)) {
        try {
          return new MediaRecorder(stream, { mimeType });
        } catch {
          continue;
        }
      }
    }
    return new MediaRecorder(stream);
  };

  const startRecording = async (kind: "video" | "audio") => {
    setError(null);
    setNotice(null);
    clearRecordedFile();
    setRecSec(0);

    try {
      if (typeof MediaRecorder === "undefined") {
        throw new Error("MediaRecorder is not supported in this browser.");
      }

      let stream = streamRef.current;
      const hasLiveTrack = stream && stream.getTracks().some((t) => t.readyState === "live");
      if (!stream || !hasLiveTrack) {
        stopTracks();
        stream = await acquireStream(kind);
        streamRef.current = stream;
      }

      if (kind === "video") {
        await attachPreview(stream);
      } else {
        drawWaveform(stream);
      }

      const mr = createRecorder(stream, kind);
      chunksRef.current = [];

      mr.ondataavailable = (ev) => {
        if (ev.data && ev.data.size > 0) {
          chunksRef.current.push(ev.data);
        }
      };

      mr.onerror = () => {
        setError("Recording error occurred. Please try again.");
        stopTracks();
        setRecording(false);
      };

      mr.onstop = () => {
        const finalMime = mr.mimeType || (kind === "video" ? "video/webm" : "audio/webm");
        const ext = finalMime.includes("mp4") ? "mp4" : finalMime.includes("ogg") ? "ogg" : "webm";
        const blob = new Blob(chunksRef.current, { type: finalMime });
        stopTracks();
        setRecording(false);

        if (blob.size === 0) {
          setError("No media data was captured. Please record for at least 1–2 seconds and check permissions.");
          return;
        }
        const file = new File([blob], `live-${kind}-recording.${ext}`, { type: finalMime });
        const url = URL.createObjectURL(blob);
        previewUrlRef.current = url;
        setRecordedFile(file);
        setPreviewUrl(url);
      };

      mediaRecorderRef.current = mr;
      mr.start(500);
      setRecording(true);
    } catch (e) {
      stopTracks();
      setRecording(false);
      setError(`Camera/microphone error: ${(e as Error).message}`);
    }
  };

  const stopRecording = () => {
    const mr = mediaRecorderRef.current;
    if (mr && mr.state !== "inactive") {
      try {
        mr.requestData();
      } catch {}
      mr.stop();
    }
  };

  const run = useCallback(
    async (file: File) => {
      setError(null);
      const isMedia = file.type.startsWith("video/") || file.type.startsWith("audio/");
      if (!isMedia && !/\.(mp4|webm|mov|mkv|mp3|wav|m4a|ogg)$/i.test(file.name)) {
        return setError("Please choose a video or audio file (MP4, WebM, MOV, MP3, WAV, M4A).");
      }
      if (file.size > MAX_MB * 1024 * 1024) return setError(`Keep it under ${MAX_MB} MB.`);
      try {
        setStatus("UPLOADING");
        setPct(0);
        setMessage("Preparing secure upload…");
        const { job_id, upload_url, s3_key } = await getUploadUrl(file);
        setMessage(undefined);
        await putFile(upload_url, file, setPct);
        await startProcessing(job_id, s3_key, lang);
        for (;;) {
          await new Promise((r) => setTimeout(r, 1500));
          const job = await getJob(job_id);
          setStatus(job.status);
          setMessage(job.message);
          if (job.status === "COMPLETED") return router.push(`/recipe/${job_id}`);
          if (job.status === "FAILED") throw new Error(job.error || "Processing failed");
        }
      } catch (e) {
        setStatus(null);
        setError((e as Error).message || "Processing failed");
      }
    },
    [lang, router]
  );

  const busy = status !== null;

  return (
    <div className="studio-card p-5 sm:p-6">
      {!busy && (
        <div className="space-y-4">
          {/* Capture mode tabs */}
          <div className="grid grid-cols-3 gap-1.5 rounded-2xl bg-sand p-1" role="tablist" aria-label="Input source">
            {(
              [
                { id: "upload", label: "Upload File", icon: UploadCloud },
                { id: "video", label: "Record Video", icon: Video },
                { id: "audio", label: "Record Audio", icon: Mic },
              ] as const
            ).map(({ id, label, icon: Icon }) => (
              <button
                key={id}
                type="button"
                role="tab"
                aria-selected={tab === id}
                onClick={() => switchTab(id)}
                className={`flex items-center justify-center gap-1.5 rounded-xl px-2.5 py-2 text-xs font-bold transition sm:text-sm ${
                  tab === id ? "bg-white text-charcoal shadow-sm" : "text-charcoal-soft hover:text-charcoal"
                }`}
              >
                <Icon size={15} className={tab === id ? "text-terracotta" : ""} />
                <span>{label}</span>
              </button>
            ))}
          </div>

          {/* TAB 1: UPLOAD VIDEO OR AUDIO */}
          {tab === "upload" && (
            <div
              onDragOver={(e) => {
                e.preventDefault();
                setDrag(true);
              }}
              onDragLeave={() => setDrag(false)}
              onDrop={(e) => {
                e.preventDefault();
                setDrag(false);
                const f = e.dataTransfer.files?.[0];
                if (f) run(f);
              }}
              onClick={() => input.current?.click()}
              onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && input.current?.click()}
              role="button"
              tabIndex={0}
              aria-label="Upload a cooking video or audio file"
              className={`group flex cursor-pointer flex-col items-center gap-3 rounded-2xl border-2 border-dashed p-9 text-center transition ${
                drag
                  ? "border-terracotta bg-terracotta-light/50"
                  : "border-charcoal/20 bg-cream/70 hover:border-terracotta hover:bg-white"
              }`}
            >
              <span className="grid h-14 w-14 place-items-center rounded-2xl bg-terracotta-light text-terracotta transition group-hover:scale-105">
                <UploadCloud size={28} />
              </span>
              <div>
                <p className="font-serif text-xl font-bold">Drop any cooking video or audio</p>
                <p className="mt-1 text-xs text-charcoal-soft sm:text-sm">
                  MP4, WebM, MOV, MP3, WAV, M4A · up to {MAX_MB} MB · any spoken language
                </p>
              </div>
              <input
                ref={input}
                type="file"
                accept="video/*,audio/*"
                className="hidden"
                onChange={(e) => e.target.files?.[0] && run(e.target.files[0])}
              />
            </div>
          )}

          {/* TAB 2: RECORD LIVE VIDEO */}
          {tab === "video" && (
            <div className={`${!recordedFile && (previewReady || recording) ? "fixed inset-0 z-[100] flex h-[100dvh] w-screen flex-col justify-between gap-3 bg-black p-4" : "space-y-3 rounded-2xl border border-charcoal/10 bg-charcoal p-4"} text-cream sm:static sm:inset-auto sm:block sm:h-auto sm:w-auto sm:space-y-3 sm:rounded-2xl sm:border sm:border-charcoal/10 sm:bg-charcoal sm:p-4`}>
              <div className={`relative overflow-hidden rounded-xl bg-black ${!recordedFile && (previewReady || recording) ? "flex-1 sm:aspect-video" : "aspect-video"}`}>
                {!recordedFile ? (
                  <video ref={liveVideoRef} autoPlay playsInline muted className="h-full w-full object-cover" />
                ) : (
                  previewUrl && <video src={previewUrl} controls playsInline className="h-full w-full object-contain" />
                )}
                {!previewReady && !recording && !recordedFile && (
                  <div className="absolute inset-0 grid place-items-center p-4 text-center">
                    <p className="max-w-xs text-sm text-cream/80">
                      Preview your camera or start recording directly — speak in any language and Andaaz Se will parse the
                      recipe.
                    </p>
                  </div>
                )}
                {recording && (
                  <span className="absolute left-3 top-3 inline-flex items-center gap-1.5 rounded-full bg-red-600 px-3 py-1 font-mono text-xs font-bold text-white shadow">
                    <span className="h-2 w-2 animate-ping rounded-full bg-white" /> REC {fmtClock(recSec)}
                  </span>
                )}
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2">
                {!recording && !recordedFile && (
                  <>
                    {!previewReady && (
                      <button
                        type="button"
                        className="btn btn-ghost !border-white/20 !bg-white/10 !text-white"
                        onClick={openCameraPreview}
                      >
                        <Camera size={15} /> Preview
                      </button>
                    )}
                    <button type="button" className="btn btn-primary flex-1" onClick={() => startRecording("video")}>
                      <Video size={16} /> Start Camera &amp; Mic Recording
                    </button>
                  </>
                )}
                {recording && (
                  <button
                    type="button"
                    className="btn w-full bg-red-600 text-white hover:bg-red-700"
                    onClick={stopRecording}
                  >
                    <Square size={15} /> Stop Recording ({fmtClock(recSec)})
                  </button>
                )}
                {recordedFile && (
                  <>
                    <button type="button" className="btn btn-ghost !border-white/20 !bg-white/10 !text-white" onClick={resetRecording}>
                      <RotateCcw size={15} /> Re-record
                    </button>
                    <button type="button" className="btn btn-primary flex-1" onClick={() => run(recordedFile)}>
                      <Sparkles size={15} /> Generate Recipe from Video
                    </button>
                  </>
                )}
              </div>
            </div>
          )}

          {/* TAB 3: RECORD LIVE AUDIO */}
          {tab === "audio" && (
            <div className="space-y-4 rounded-2xl border border-charcoal/10 bg-charcoal p-5 text-cream">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <span
                    className={`grid h-9 w-9 place-items-center rounded-full ${
                      recording ? "animate-pulse bg-red-600 text-white" : "bg-white/10 text-terracotta-light"
                    }`}
                  >
                    <Mic size={17} />
                  </span>
                  <div>
                    <p className="text-sm font-bold">
                      {recording ? "Listening live…" : recordedFile ? "Voice clip ready" : "Live Voice Recipe Studio"}
                    </p>
                    <p className="text-xs text-cream/65">Speak your recipe naturally in Hindi, Hinglish, English, or any language</p>
                  </div>
                </div>
                <span className="font-mono text-sm font-bold text-terracotta-light">{fmtClock(recSec)}</span>
              </div>

              {!recordedFile ? (
                <canvas ref={canvasRef} width={460} height={84} className="h-20 w-full rounded-xl bg-black/40" />
              ) : (
                previewUrl && <audio src={previewUrl} controls className="w-full" />
              )}

              <div className="flex flex-wrap items-center gap-2">
                {!recording && !recordedFile && (
                  <button type="button" className="btn btn-primary w-full" onClick={() => startRecording("audio")}>
                    <Mic size={16} /> Start Voice Recording
                  </button>
                )}
                {recording && (
                  <button
                    type="button"
                    className="btn w-full bg-red-600 text-white hover:bg-red-700"
                    onClick={stopRecording}
                  >
                    <Square size={15} /> Stop &amp; Review ({fmtClock(recSec)})
                  </button>
                )}
                {recordedFile && (
                  <>
                    <button type="button" className="btn btn-ghost !border-white/20 !bg-white/10 !text-white" onClick={resetRecording}>
                      <RotateCcw size={15} /> Re-record
                    </button>
                    <button type="button" className="btn btn-primary flex-1" onClick={() => run(recordedFile)}>
                      <Sparkles size={15} /> Parse Recipe from Voice
                    </button>
                  </>
                )}
              </div>
            </div>
          )}

          {notice && (
            <p className="rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
              {notice}
            </p>
          )}

          {/* Language selector */}
          <div className="rounded-2xl border border-charcoal/10 bg-sand/50 p-3">
            <label className="flex flex-col gap-1.5 text-xs font-semibold text-charcoal-soft sm:flex-row sm:items-center sm:justify-between">
              <span className="inline-flex items-center gap-1.5 text-charcoal">
                <Globe size={14} className="text-terracotta" /> Spoken language
              </span>
              <select
                value={lang}
                onChange={(e) => setLang(e.target.value)}
                className="w-full rounded-xl border border-charcoal/15 bg-white px-3 py-1.5 text-xs font-medium text-charcoal sm:w-72"
              >
                {LANGUAGES.map((l) => (
                  <option key={l.code} value={l.code}>
                    {l.label}
                  </option>
                ))}
              </select>
            </label>
          </div>
        </div>
      )}

      {busy && <ProcessingStepper status={status!} message={message} uploadPct={pct} />}

      {error && (
        <p className="mt-4 flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-800" role="alert">
          <AlertCircle size={16} className="mt-0.5 shrink-0" /> {error}
        </p>
      )}
    </div>
  );
}
