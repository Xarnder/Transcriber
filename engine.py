import os, json, tempfile, subprocess, time, datetime, gc
from pathlib import Path

os.environ.update(HF_HUB_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1")
import numpy as np
import torch

HOME = Path(os.environ["LOCALAPPDATA"]) / "Transcriber"
FULL = "cohere-transcribe-2.0"
clock = time.perf_counter


def atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(data.encode("utf8"))
            f.close()
            tmp.replace(path)
        finally:
            f.close()
            tmp.unlink(missing_ok=True)


def run(args):
    # Only allow local files. Do not let disguised playlists initiate network requests.
    if args[0] in ("ffmpeg", "ffprobe"):
        idx = args.index("-i") if "-i" in args else len(args) - 1
        if "-f" not in args[:idx]:
            args[idx:idx] = [
                "-protocol_whitelist",
                "file",
                "-format_whitelist",
                "mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,avi,asf,mpeg,mpegvideo,mpegts,mp3,wav",
            ]
    p = subprocess.run(
        args, capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW
    )
    if p.returncode:
        raise RuntimeError(p.stderr.decode(errors="replace")[-800:])
    return p.stdout


def probe(path):
    meta = json.loads(
        run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration,start_time:stream=codec_type,start_time",
                "-of",
                "json",
                path,
            ]
        )
    )
    audio = next((s for s in meta["streams"] if s["codec_type"] == "audio"), None)
    if not audio:
        raise ValueError("No audio track")
    fmt = meta["format"]
    return float(fmt["duration"]), float(
        audio.get("start_time", fmt.get("start_time", 0))
    ) - float(fmt.get("start_time", 0))


def extract(path, folder):
    start = clock()
    duration, offset = probe(path)
    Path(folder).mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder) as t:
        pcm = Path(t) / "audio.raw"
        run(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-xerror",
                "-i",
                path,
                "-map",
                "0:a:0",
                "-ac",
                "1",
                "-ar",
                "16000",
                "-f",
                "f32le",
                pcm,
            ]
        )
        samples = np.fromfile(pcm, np.float32)
    if not samples.size:
        raise ValueError("Empty audio")
    return samples, duration, offset, clock() - start


def segments(words, joiner=" "):
    group = []
    result = []
    for w in words:
        if group and (
            w["end"] - group[0]["start"] > 6 or w["start"] - group[-1]["end"] > 0.8
        ):
            result.append(group)
            group = []
        group.append(w)
    if group:
        result.append(group)
    return [
        dict(
            id=i + 1,
            start=g[0]["start"],
            end=g[-1]["end"],
            text=joiner.join(w["text"] for w in g),
        )
        for i, g in enumerate(result)
    ]


def stamp(sec, ext):
    h, rest = divmod(round(sec * 1000), 3600000)
    m, rest = divmod(rest, 60000)
    s, ms = divmod(rest, 1000)
    return f"{h:02}:{m:02}:{s:02}" + ("," if ext == "srt" else ".") + f"{ms:03}"


def save(base, doc, formats):
    tr = doc["transcription"]
    for ext in formats:
        data = tr["text"]
        if ext in ("vtt", "srt"):
            data = ("WEBVTT\n\n" if ext == "vtt" else "") + "".join(
                f"{s['id']}\n{stamp(s['start'], ext)} --> {stamp(s['end'], ext)}\n{s['text']}\n\n"
                for s in tr["segments"]
            )
        atomic(Path(str(base) + "." + ext), data)
    atomic(Path(str(base) + ".json"), json.dumps(doc, ensure_ascii=False, indent=2))


class Engine:
    key = None

    def load(self, c):
        key = (
            c.get("cache") or str(HOME / "models"),
            FULL + ("-nano" if c.get("nano") else ""),
            c.get("gpu", 0),
            c.get("precision", "bf16"),
        )
        if key == self.key:
            return 0
        start = clock()
        if not torch.cuda.is_available():
            raise RuntimeError(
                "CUDA unavailable. Check NVIDIA driver and CUDA PyTorch installation."
            )
        torch.cuda.set_device(key[2])
        self.model = None
        self.key = None
        gc.collect()
        torch.cuda.empty_cache()
        from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor

        folder = Path(key[0]) / key[1]
        if not (folder / "revision").exists():
            raise RuntimeError(f"Install {key[1]} in {folder} using download.py")
        self.processor = AutoProcessor.from_pretrained(
            str(folder), local_files_only=True
        )
        dtype = {"bf16": torch.bfloat16, "fp16": torch.float16, "fp32": torch.float32}[
            key[3]
        ]
        self.model = AutoModelForSpeechSeq2Seq.from_pretrained(
            str(folder),
            dtype=dtype,
            use_kernels=False,
            device_map={"": f"cuda:{key[2]}"},
            local_files_only=True,
        ).eval()
        if (
            any(
                p.device != torch.device("cuda", key[2])
                for p in self.model.parameters()
            )
            or self.model.dtype != dtype
        ):
            raise RuntimeError("GPU or precision mismatch")
        torch.cuda.synchronize()
        self.key = key
        return clock() - start

    def batch(self, inputs, i, n, lang):
        p = self.processor
        x = {
            k: v[i : i + n].to(
                self.model.device,
                dtype=self.model.dtype if v.is_floating_point() else v.dtype,
            )
            for k, v in inputs.items()
            if k != "audio_chunk_index"
        }
        start = clock()
        out = self.model.generate(**x, return_alignment_logits=True)
        torch.cuda.synchronize()
        elapsed = clock() - start
        texts = p.decode(out.sequences, skip_special_tokens=True)
        result = p.align_word_timestamps(
            texts,
            out.alignment_logits,
            x["attention_mask"],
            language=lang,
            audio_chunk_index=[(0, j) for j in range(len(texts))],
        )[0]
        return result, elapsed, clock() - start - elapsed

    @torch.inference_mode()
    def process(self, path, relative, prepared, c, progress=lambda x: None):
        samples, duration, offset, extraction = prepared
        start = clock()
        load = self.load(c)
        torch.cuda.reset_peak_memory_stats()
        lang = c.get("language", "en")
        mode = c.get("mode", "verbatim")
        p = self.processor
        inputs = p.apply_transcription_request(
            samples, language=None if lang == "auto" else lang, transcript_mode=mode
        )
        total = len(inputs["audio_chunk_index"])
        size = c.get("batch") or 8
        words, parts, issues = [], [], []
        infer = align = i = 0
        while i < total:
            n = min(size, total - i)
            try:
                result, a, b = self.batch(
                    inputs, i, n, None if lang == "auto" else lang
                )
            except torch.cuda.OutOfMemoryError:
                if n == 1:
                    raise RuntimeError("Insufficient GPU memory even for one chunk")
                size = n // 2
                result = None
            if result is None:
                gc.collect()
                torch.cuda.empty_cache()
                continue
            infer += a
            align += b
            parts.append(result["text"])
            if result["alignment_error"] or result["unaligned_words"]:
                issues.append(
                    dict(
                        first_chunk=i,
                        error=result["alignment_error"],
                        unaligned=result["unaligned_words"],
                    )
                )
            for w in result["chunks"]:
                s, e = w["timestamp"]
                words.append(
                    dict(
                        text=w["text"],
                        start=round(s + offset, 4),
                        end=round(e + offset, 4),
                    )
                )
            offset += (
                inputs["attention_mask"][i : i + n].sum().item()
                * p.feature_extractor.hop_length
                / 16000
            )
            i += n
            progress(i / total)
        elapsed = clock() - start + extraction
        stats = dict(
            device=torch.cuda.get_device_name(),
            precision=self.key[3],
            load=load,
            extraction=extraction,
            inference=infer,
            alignment=align,
            chunks=total,
            batch=size,
            processing_time_seconds=elapsed,
            peak_vram_mib=torch.cuda.max_memory_allocated() / 2**20,
            audio_seconds_per_second=len(samples) / 16000 / elapsed,
            completed_at=datetime.datetime.now(datetime.UTC).isoformat(),
        )
        joiner = "" if lang in ("zh", "ja") else " "
        text = joiner.join(parts)
        if joiner:
            import re

            paragraphs = []
            paragraph = ""
            for sentence in re.split(r"(?<=[.!?؟])\s+", text):
                paragraph = (paragraph + " " + sentence).strip()
                if len(paragraph) >= 420:
                    paragraphs.append(paragraph)
                    paragraph = ""
            text = "\n\n".join(filter(None, [*paragraphs, paragraph]))
        return dict(
            schema_version="1.0",
            source=dict(
                filename=path.name,
                relative_path=str(relative),
                duration_seconds=duration,
            ),
            transcription=dict(
                model="CohereLabs/" + self.key[1],
                language=lang,
                mode=mode,
                text=text,
                segments=segments(words, joiner),
                words=words if c.get("words", True) else [],
                alignment_issues=issues,
            ),
            processing=stats,
        )


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("video", type=Path)
    parser.add_argument("--both", action="store_true")
    parser.add_argument("--batch", type=int, default=8)
    args = parser.parse_args()
    engine = Engine()
    for nano in range(1 + args.both):
        for label in ("cold", "warm"):
            path = args.video.resolve()
            dest = HOME / "benchmarks" / str(time.time_ns()) / path.stem
            t = clock()
            doc = engine.process(
                path,
                path.name,
                extract(path, HOME / "temp"),
                dict(nano=nano, batch=max(1, args.batch)),
            )
            save(dest, doc, ["txt"])
            print(
                label,
                dest,
                doc["processing"],
                "including save",
                clock() - t,
                flush=True,
            )
