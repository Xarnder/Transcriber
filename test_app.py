import os, json, threading, time
from pathlib import Path
from types import SimpleNamespace
import pytest
import torch
import numpy as np
import app
from engine import Engine, extract, run, save, HOME


@pytest.fixture()
def library(tmp_path, monkeypatch):
    monkeypatch.setattr(app, "HOME", tmp_path / "state")
    monkeypatch.setattr(app, "stop", threading.Event())
    app.init(app.HOME)
    root = tmp_path / "Videos"
    sub = root / "Nested é"
    sub.mkdir(parents=True)
    for ext in ["MP4", "mov", "txt"]:
        (sub / ("sample 1." + ext)).touch()
    monkeypatch.setattr(app, "probe", lambda p: (4, 0))
    app.scan(root)
    yield root
    app.stop.set()
    app.db.close()


def test_discovery_and_recovery(library):
    jobs = app.rows("select * from jobs")
    assert len(jobs) == 2
    app.enqueue([1, 2])
    assert Path(app.get(1)["base"]).parent == library / "Transcripts" / "Nested é"
    assert app.get(1)["base"] != app.get(2)["base"]
    app.api("cancel", dict(ids=[1]))
    app.update(2, status="transcribing")
    app.db.close()
    app.init(app.HOME)
    assert app.get(1)["status"] == "cancelled"
    assert app.get(2)["status"] == "pending"
    app.source(app.get(2)).write_bytes(b"changed")
    with pytest.raises(ValueError):
        app.source(app.get(2))


def test_queue(library, monkeypatch):
    calls = []

    def mock(path, rel, prepared, c, progress):
        calls.append(rel)
        if len(calls) == 1:
            raise RuntimeError("retry")
        progress(0.5)
        return {
            "processing": {"processing_time_seconds": 1},
            "transcription": {"text": "Original"},
        }

    monkeypatch.setattr(app, "prepare", lambda j: None)
    monkeypatch.setattr(app.engine, "process", mock)
    app.enqueue([1, 2])
    worker = threading.Thread(target=app.worker)
    worker.start()
    try:
        for _ in range(100):
            if all(app.get(i)["status"] == "completed" for i in (1, 2)):
                break
            time.sleep(0.03)
        app.enqueue([1, 2])
        assert len(calls) == 3 and app.get(1)["status"] == "completed"
        app.api("edit", dict(id=1, text="My edit"))
        review = app.api("review", dict(id=1))
        assert (
            review["edited"] == "My edit"
            and review["doc"]["transcription"]["text"] == "Original"
        )
    finally:
        app.stop.set()
        worker.join()


@pytest.mark.parametrize("extension", ["mov", "mp4", "mkv", "mp3", "wav"])
def test_extract(tmp_path, extension):
    path = tmp_path / ("voice é." + extension)
    run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=duration=1", path])
    audio, *_ = extract(path, tmp_path)
    assert abs(len(audio) - 16000) < 500 and len(list(tmp_path.iterdir())) == 1


def test_offsets_oom(tmp_path, monkeypatch):
    engine = Engine()
    engine.key = ("cache", "full", 0, "bf16")
    engine.load = lambda c: 0
    for key in [
        "reset_peak_memory_stats",
        "max_memory_allocated",
        "get_device_name",
        "empty_cache",
    ]:
        monkeypatch.setattr(torch.cuda, key, lambda: 0)
    engine.processor = SimpleNamespace(
        feature_extractor=SimpleNamespace(hop_length=160),
        apply_transcription_request=lambda *a, **kw: dict(
            audio_chunk_index=[0, 1], attention_mask=torch.ones(2, 250)
        ),
    )

    def mock(x, i, n, l):
        if n > 1:
            raise torch.cuda.OutOfMemoryError()
        return (
            dict(
                text="hello",
                alignment_error=None,
                unaligned_words=[],
                chunks=[dict(text="hello", timestamp=(0.2, 0.5))],
            ),
            0.1,
            0.1,
        )

    engine.batch = mock
    doc = engine.process(Path("a.mp4"), "a.mp4", (np.zeros(80000), 6, 0.5, 0), {})
    save(tmp_path / "a", doc, ["txt", "vtt", "srt"])
    result = json.loads((tmp_path / "a.json").read_text())
    assert result["schema_version"] == "1.0"
    assert result.keys() == {"schema_version", "source", "transcription", "processing"}
    assert [w["start"] for w in result["transcription"]["words"]] == [0.7, 3.2]
    assert "00:00:03,200" in (tmp_path / "a.srt").read_text()


@pytest.mark.skipif(not os.getenv("RUN_GPU"), reason="Opt in with RUN_GPU=1")
def test_gpu(tmp_path):
    path = HOME / "validation" / "Nested é" / "Speech test.mp4"
    doc = Engine().process(path, path.name, extract(path, tmp_path), dict(batch=2))
    tr = doc["transcription"]
    assert (
        "4090" in doc["processing"]["device"]
        and doc["processing"]["precision"] == "bf16"
    )
    assert not tr["alignment_issues"]
    assert all(
        a["start"] <= a["end"] <= b["start"]
        for a, b in zip(tr["words"], tr["words"][1:])
    )
    assert [
        w["start"] for w in tr["words"] if w["text"].lower() == "their"
    ] == pytest.approx([0.98 + 29.3 * i for i in range(5)], abs=0.1)
    save(tmp_path / "gpu", doc, ["txt"])


def test_single_and_mixed_media(library):
    for ext in ["Mp3", "WAV", "mkv"]:
        (library / ("clip." + ext)).touch()
    app.scan(library / "clip.Mp3")
    assert len(app.rows("select * from jobs where present=1")) == 3
    assert len(app.api("browse", dict(path=str(library)))["files"]) == 3
    app.scan(library)
    jobs = app.rows("select * from jobs where present=1")
    assert len(jobs) == 5
    app.enqueue([j["id"] for j in jobs])
    assert len({j["base"] for j in app.rows("select * from jobs")}) == 5
    with pytest.raises(ValueError):
        app.scan(library / "Nested é" / "sample 1.txt")


def test_native_picker(library, monkeypatch):
    def simulate(path):
        monkeypatch.setattr(
            app.subprocess,
            "run",
            lambda *a, **kw: SimpleNamespace(returncode=0, stdout=path.encode("utf-8")),
        )
        return app.api("choose-folder", {})

    assert simulate("") is None
    assert simulate((library / "Nested é").as_posix()) == str(library / "Nested é")
    with pytest.raises(app.HTTPException):
        simulate(str(library / "unavailable"))


def test_open_txt(library, monkeypatch):
    calls = []
    monkeypatch.setattr(os, "startfile", lambda path, mode: calls.append((path, mode)))
    app.enqueue([1])
    path = Path(app.get(1)["base"] + ".txt")
    path.parent.mkdir(parents=True)
    path.write_text("Original")
    with pytest.raises(app.HTTPException):
        app.api("open-txt", dict(id=1))
    app.update(1, status="completed")
    app.api("open-txt", dict(id=1, path="ignored.exe"))
    assert calls == [(str(path), "open")]
    path.unlink()
    with pytest.raises(app.HTTPException):
        app.api("open-txt", dict(id=1))
    app.update(1, config=json.dumps({"formats": []}))
    with pytest.raises(app.HTTPException):
        app.api("open-txt", dict(id=1))
    assert len(calls) == 1


def test_saved_order_is_separate_from_queue(library):
    (library / "audio.wav").touch()
    app.scan(library)
    app.enqueue([1, 2, 3])
    before = app.rows("select id,status,updated from jobs order by id")
    app.api("reorder", dict(ids=[2, 1]))
    for invalid in ([2, 1, 3], [2, 2], [1], []):
        with pytest.raises(app.HTTPException):
            app.api("reorder", dict(ids=invalid))
    assert app.rows("select id,status,updated from jobs order by id") == before
    app.db.close()
    app.init(app.HOME)
    assert {v["id"]: v["position"] for v in app.folder_videos(str(library))} == {
        1: 1,
        2: 0,
    }
    assert app.pending()[0]["id"] == 1
