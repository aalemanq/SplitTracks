import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";

type Job = {
  id: string;
  name: string;
  state: string;
  duration: number | null;
  error: string | null;
  stems: string[];
};
type Session = {
  token: string;
  device: string;
  model: string;
  active: Job | null;
};
const stages = [
  "preparing",
  "separating",
  "exporting",
  "validating",
  "packaging",
];
const labels: Record<string, string> = {
  uploading: "Importing local file",
  preparing: "Checking audio",
  separating: "Separating on your GPU",
  exporting: "Writing lossless stems",
  validating: "Verifying alignment",
  packaging: "Preparing downloads",
  cancelling: "Cancelling after current stage",
  complete: "Ready to play",
  cancelled: "Cancelled",
  failed: "Could not separate",
};
const stemLabel: Record<string, string> = {
  vocals: "Vocals",
  drums: "Drums",
  bass: "Bass",
  other: "Other",
};
const fmt = (n: number) =>
  Math.floor(n / 60) + ":" + String(Math.floor(n % 60)).padStart(2, "0");
const artifact = (id: string, stem: string, download = false) =>
  "/api/projects/" +
  id +
  "/artifacts/" +
  stem +
  (download ? "?download=true" : "");
async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const res = await fetch(url, options);
  if (!res.ok) {
    const err = await res
      .json()
      .catch(() => ({ detail: "Local server unavailable" }));
    throw new Error(err.detail || "Request failed");
  }
  return res.json();
}
function Mixer({ job }: { job: Job }) {
  const [loading, setLoading] = useState(false),
    [ready, setReady] = useState(false),
    [playing, setPlaying] = useState(false),
    [position, setPosition] = useState(0),
    [error, setError] = useState("");
  const [muted, setMuted] = useState<Record<string, boolean>>({}),
    [solo, setSolo] = useState<string | null>(null),
    [levels, setLevels] = useState<Record<string, number>>({});
  const ctx = useRef<AudioContext | null>(null),
    buffers = useRef<AudioBuffer[]>([]),
    sources = useRef<AudioBufferSourceNode[]>([]),
    gains = useRef<GainNode[]>([]);
  const start = useRef(0),
    offset = useRef(0),
    frame = useRef(0),
    alive = useRef(true);
  const duration = job.duration || 0;
  const stop = () => {
    sources.current.forEach((s) => {
      try {
        s.stop();
      } catch {}
      s.disconnect();
    });
    sources.current = [];
    gains.current.forEach((g) => g.disconnect());
    gains.current = [];
    cancelAnimationFrame(frame.current);
  };
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
      stop();
      void ctx.current?.close();
      ctx.current = null;
    };
  }, []);
  function tick() {
    if (!ctx.current) return;
    const t = Math.min(
      duration,
      offset.current + Math.max(0, ctx.current.currentTime - start.current),
    );
    setPosition(t);
    if (t >= duration) {
      stop();
      offset.current = 0;
      setPlaying(false);
    } else frame.current = requestAnimationFrame(tick);
  }
  async function load() {
    setLoading(true);
    setError("");
    try {
      const audio = new AudioContext();
      ctx.current = audio;
      await audio.resume();
      const decoded = await Promise.all(
        job.stems.map(async (name) => {
          const res = await fetch(artifact(job.id, name));
          if (!res.ok) throw Error("Stem download failed");
          return audio.decodeAudioData(await res.arrayBuffer());
        }),
      );
      if (!alive.current) {
        void audio.close();
        return;
      }
      buffers.current = decoded;
      setReady(true);
    } catch (e) {
      setError(String(e));
      void ctx.current?.close();
      ctx.current = null;
    } finally {
      if (alive.current) setLoading(false);
    }
  }
  const value = (name: string) =>
    muted[name] || (solo !== null && solo !== name) ? 0 : (levels[name] ?? 1);
  function play(at: number) {
    if (!ctx.current || !buffers.current.length) return;
    stop();
    offset.current = at;
    const when = ctx.current.currentTime + 0.07;
    start.current = when;
    buffers.current.forEach((buffer, i) => {
      const s = ctx.current!.createBufferSource();
      s.buffer = buffer;
      const g = ctx.current!.createGain();
      g.gain.value = value(job.stems[i]);
      s.connect(g).connect(ctx.current!.destination);
      s.start(when, Math.min(at, Math.max(0, buffer.duration - 0.001)));
      sources.current.push(s);
      gains.current.push(g);
    });
    setPlaying(true);
    frame.current = requestAnimationFrame(tick);
  }
  useEffect(() => {
    job.stems.forEach((n, i) => {
      if (gains.current[i] && ctx.current)
        gains.current[i].gain.setTargetAtTime(
          value(n),
          ctx.current.currentTime,
          0.015,
        );
    });
  }, [muted, solo, levels]);
  function pause() {
    if (ctx.current)
      offset.current = Math.min(
        duration,
        offset.current + Math.max(0, ctx.current.currentTime - start.current),
      );
    stop();
    setPosition(offset.current);
    setPlaying(false);
  }
  function seek(t: number) {
    offset.current = t;
    setPosition(t);
    if (playing) play(t);
  }
  return (
    <section className="mix">
      <div className="section-title">
        <h2>Track mixer</h2>
        <a className="btn accent" href={artifact(job.id, "zip")}>
          Download all <span>↓</span>
        </a>
      </div>
      {duration <= 180 ? (
        <div className="transport">
          {!ready ? (
            <button onClick={load} disabled={loading}>
              {loading ? "Loading audio…" : "Load synchronized mixer"}
            </button>
          ) : (
            <>
              <button
                className="play"
                onClick={() =>
                  playing
                    ? pause()
                    : play(offset.current >= duration ? 0 : offset.current)
                }
                aria-label={playing ? "Pause" : "Play"}
              >
                {playing ? "Ⅱ" : "▶"}
              </button>
              <span>{fmt(position)}</span>
              <input
                aria-label="Playback position"
                type="range"
                min="0"
                max={duration}
                value={position}
                step=".05"
                onChange={(e) => seek(+e.target.value)}
              />
              <span>{fmt(duration)}</span>
            </>
          )}
        </div>
      ) : (
        <p className="muted">
          Long file: use individual track previews to avoid excessive browser
          memory.
        </p>
      )}
      {error && <p role="alert">{error}</p>}
      {job.stems.map((n) => (
        <article className={"stem " + n} key={n}>
          <div className="stem-info">
            <i />
            <strong>{stemLabel[n]}</strong>
            <small>WAV · stereo</small>
          </div>
          {duration <= 180 ? (
            <div className="stem-controls">
              <button
                className={muted[n] ? "selected" : ""}
                aria-label={"Mute " + n}
                aria-pressed={!!muted[n]}
                onClick={() => setMuted((m) => ({ ...m, [n]: !m[n] }))}
              >
                M
              </button>
              <button
                className={solo === n ? "selected" : ""}
                aria-label={"Solo " + n}
                aria-pressed={solo === n}
                onClick={() => setSolo((s) => (s === n ? null : n))}
              >
                S
              </button>
              <input
                type="range"
                min="0"
                max="1"
                step=".01"
                value={levels[n] ?? 1}
                aria-label={n + " volume"}
                onChange={(e) =>
                  setLevels((v) => ({ ...v, [n]: +e.target.value }))
                }
              />
            </div>
          ) : (
            <audio controls preload="none" src={artifact(job.id, n)} />
          )}
          <a
            className="download"
            href={artifact(job.id, n, true)}
            aria-label={"Download " + n}
          >
            ↓
          </a>
        </article>
      ))}
    </section>
  );
}
function App() {
  const [session, setSession] = useState<Session | null>(null),
    [job, setJob] = useState<Job | null>(null),
    [error, setError] = useState(""),
    [file, setFile] = useState<File | null>(null),
    [uploading, setUploading] = useState(false),
    [drag, setDrag] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  useEffect(() => {
    request<Session>("/api/session")
      .then((s) => {
        setSession(s);
        setJob(s.active);
      })
      .catch((e) => setError(String(e)));
  }, []);
  const busy =
    uploading ||
    (!!job && [...stages, "uploading", "cancelling"].includes(job.state));
  useEffect(() => {
    if (!job || !busy || uploading) return;
    const timer = window.setInterval(
      () =>
        request<Job>("/api/projects/" + job.id)
          .then(setJob)
          .catch((e) => setError(String(e))),
      1000,
    );
    return () => clearInterval(timer);
  }, [job?.id, busy, uploading]);
  async function separate() {
    if (!file || !session || busy) return;
    setUploading(true);
    setError("");
    try {
      const next = await request<Job>("/api/projects", {
        method: "POST",
        headers: {
          "X-SplitTracks-Token": session.token,
          "X-Filename": encodeURIComponent(file.name),
          "Content-Type": "application/octet-stream",
        },
        body: file,
      });
      setJob(next);
      setFile(null);
    } catch (e) {
      setError(String(e));
    } finally {
      setUploading(false);
    }
  }
  async function cancel() {
    if (!job || !session) return;
    try {
      setJob(
        await request<Job>("/api/projects/" + job.id + "/cancel", {
          method: "POST",
          headers: { "X-SplitTracks-Token": session.token },
        }),
      );
    } catch (e) {
      setError(String(e));
    }
  }
  const state = uploading ? "uploading" : job?.state || "";
  return (
    <>
      <header>
        <div className="brand">
          <div className="mark">
            <span />
            <span />
            <span />
            <span />
          </div>
          split<span>tracks</span>
          <em>LOCAL STUDIO</em>
        </div>
        <div className="hardware">
          <span className="dot" /> {session?.device || "Connecting…"}{" "}
          <small>RTX 5070</small>
        </div>
      </header>
      <main>
        <div className="intro">
          <p className="eyebrow">01 / SOURCE SEPARATION</p>
          <h1>
            Take the mix apart<span>.</span>
          </h1>
          <p>
            Four independent tracks. One local workspace. Your audio stays on
            this computer.
          </p>
        </div>
        <section className="panel">
          <div className="section-title">
            <h2>New separation</h2>
            <span className="badge">HTDemucs · 4 stems</span>
          </div>
          <input
            type="file"
            ref={input}
            accept=".wav,.flac,.mp3,.m4a,.mp4"
            hidden
            onChange={(e) => {
              setFile(e.target.files?.[0] || null);
              e.target.value = "";
            }}
          />
          <button
            className={"drop " + (drag ? "drag" : "")}
            disabled={busy}
            onClick={() => input.current?.click()}
            onDragOver={(e) => {
              e.preventDefault();
              setDrag(true);
            }}
            onDragLeave={() => setDrag(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDrag(false);
              if (!busy) setFile(e.dataTransfer.files[0] || null);
            }}
          >
            <span className="upload-icon">↑</span>
            <strong>{file ? file.name : "Drop an audio or video file"}</strong>
            <small>
              {file
                ? (file.size / 1e6).toFixed(1) + " MB · click to change"
                : "WAV, FLAC, MP3, M4A, MP4 · up to 10 minutes"}
            </small>
          </button>
          <div className="actions">
            <span>Choose your local recording or exported audio.</span>
            <button
              className="btn accent"
              disabled={!file || !session || busy}
              onClick={separate}
            >
              Separate tracks <b>→</b>
            </button>
          </div>
        </section>
        {error && (
          <div className="notice" role="alert">
            {error}
          </div>
        )}
        {(job || uploading) && (
          <section className="status" aria-live="polite">
            <div>
              <p className="eyebrow">02 / PROCESSING</p>
              <h2>{labels[state] || state}</h2>
              <p>
                {uploading ? file?.name : job?.name}
                {job?.duration ? " · " + fmt(job.duration) : ""}
              </p>
            </div>
            {busy && (
              <div className="progress">
                <div />
                <small>
                  {state === "cancelling"
                    ? "Finishing safely…"
                    : "Working locally"}
                </small>
              </div>
            )}
            {busy && !uploading && (
              <button onClick={cancel} disabled={state === "cancelling"}>
                Cancel
              </button>
            )}
            {job?.error && <p role="alert">{job.error}</p>}
          </section>
        )}
        {job?.state === "complete" && !uploading && (
          <Mixer key={job.id} job={job} />
        )}
      </main>
      <footer>
        <span>SplitTracks / Local-first audio tools</span>
        <span>All processing stays on your PC.</span>
      </footer>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
