# transcribe.py — faster-whisper transcription for a lecture recording.
# usage (GPU): python transcribe.py <video> <outdir> [--model large-v3-turbo] [--max-seconds N]
# usage (CPU): python transcribe.py <video> <outdir> --device cpu --compute int8 [--cpu-threads N]
# writes <outdir>/transcript.json  (segments with t0,t1,text)
#        <outdir>/transcript.txt   ([HH:MM:SS] text lines)
#        <outdir>/transcript.srt
import sys, os, json, time, argparse

# Windows: make CUDA DLLs from pip nvidia-* packages discoverable before importing ctranslate2
def _add_nvidia_dll_dirs():
    try:
        import importlib.util
        for pkg in ("nvidia.cublas", "nvidia.cudnn", "nvidia.cuda_runtime", "nvidia.cuda_nvrtc"):
            spec = importlib.util.find_spec(pkg)
            if spec and spec.submodule_search_locations:
                base = list(spec.submodule_search_locations)[0]
                for sub in ("bin", "lib", "lib/x64"):
                    d = os.path.join(base, sub)
                    if os.path.isdir(d):
                        os.add_dll_directory(d)
    except Exception as e:
        print("dll dir warn:", e, file=sys.stderr)

if os.name == "nt":
    _add_nvidia_dll_dirs()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("outdir")
    ap.add_argument("--model", default="large-v3-turbo")
    ap.add_argument("--compute", default="float16")
    ap.add_argument("--beam", type=int, default=5)
    ap.add_argument("--lang", default="zh")
    ap.add_argument("--max-seconds", type=float, default=0)
    ap.add_argument("--batched", action="store_true")
    ap.add_argument("--batch-size", type=int, default=8)
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--cpu-threads", type=int, default=0)   # 0 = auto (all cores); CPU 模式可显式指定核数
    ap.add_argument("--chunk", type=float, default=1800)   # seconds per inner chunk for progress
    ap.add_argument("--prompt", default="以下是大学课程的课堂录音，请用简体中文转写（保留英文术语）。")
    a = ap.parse_args()

    from faster_whisper import WhisperModel
    t0 = time.time()
    model = WhisperModel(a.model, device=a.device, compute_type=a.compute, cpu_threads=a.cpu_threads)
    if a.batched:
        from faster_whisper import BatchedInferencePipeline
        engine = BatchedInferencePipeline(model=model)
    else:
        engine = model
    print(f"model loaded in {time.time()-t0:.1f}s batched={a.batched}", flush=True)

    prompt = a.prompt

    if a.max_seconds > 0:
        import subprocess, tempfile
        tmp = os.path.join(a.outdir, "_clip.wav")
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-t", str(a.max_seconds), "-i", a.video,
                        "-vn", "-ac", "1", "-ar", "16000", tmp], check=True)
        src = tmp
    else:
        src = a.video

    t1 = time.time()
    kw = dict(language=a.lang, beam_size=a.beam, vad_filter=True,
              vad_parameters=dict(min_silence_duration_ms=500),
              initial_prompt=prompt, condition_on_previous_text=False,
              temperature=[0.0, 0.2, 0.4], no_speech_threshold=0.6)
    if a.batched:
        kw["batch_size"] = a.batch_size
    segments, info = engine.transcribe(src, **kw)
    print(f"detected lang={info.language} dur={info.duration:.1f}s", flush=True)
    segs = []
    last_log = time.time()
    for s in segments:
        segs.append({"t0": round(s.start, 2), "t1": round(s.end, 2), "text": s.text.strip()})
        if time.time() - last_log > 30:
            last_log = time.time()
            el = time.time() - t1
            print(f"  progress {s.end:.0f}/{info.duration:.0f}s  elapsed {el:.0f}s  speed {s.end/max(el,1):.1f}x", flush=True)
    el = time.time() - t1
    print(f"transcribed {info.duration:.0f}s in {el:.0f}s => {info.duration/max(el,1):.1f}x realtime; segments={len(segs)}", flush=True)

    os.makedirs(a.outdir, exist_ok=True)
    with open(os.path.join(a.outdir, "transcript.json"), "w", encoding="utf8") as f:
        json.dump({"video": os.path.basename(a.video), "duration": info.duration, "segments": segs}, f, ensure_ascii=False, indent=1)
    def hms(t):
        t = int(t); return f"{t//3600:02d}:{(t%3600)//60:02d}:{t%60:02d}"
    with open(os.path.join(a.outdir, "transcript.txt"), "w", encoding="utf8") as f:
        for s in segs:
            f.write(f"[{hms(s['t0'])}] {s['text']}\n")
    with open(os.path.join(a.outdir, "transcript.srt"), "w", encoding="utf8") as f:
        for i, s in enumerate(segs, 1):
            def ts(t):
                ms = int(round(t * 1000)); return f"{ms//3600000:02d}:{(ms%3600000)//60000:02d}:{(ms%60000)//1000:02d},{ms%1000:03d}"
            f.write(f"{i}\n{ts(s['t0'])} --> {ts(s['t1'])}\n{s['text']}\n\n")
    if a.max_seconds > 0:
        try: os.remove(src)
        except OSError: pass
    print("saved ->", a.outdir)

if __name__ == "__main__":
    main()
