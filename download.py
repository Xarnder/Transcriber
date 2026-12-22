import urllib.request as url, json, hashlib, sys
from pathlib import Path


def download(folder, nano=False):
    name = "cohere-transcribe-2.0" + ("-nano" if nano else "")
    dest = Path(folder) / name
    if (dest / "revision").exists():
        return dest
    repo = "CohereLabs/" + name
    meta = json.load(
        url.urlopen("https://huggingface.co/api/models/" + repo + "?blobs=true")
    )
    for entry in meta["siblings"]:
        file = entry["rfilename"]
        if file.startswith(("tests/", "assets/")) or not file.endswith(
            (".json", ".jinja", "model.safetensors")
        ):
            continue
        path = dest / file
        if not path.resolve().is_relative_to(dest.resolve()):
            raise ValueError("Unexpected model filename")
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists() and path.stat().st_size == entry["size"]:
            continue
        print(file, flush=True)
        tmp = path.with_suffix(".part")
        import subprocess

        subprocess.run(
            [
                "curl.exe",
                "-fsSL",
                "--retry",
                "4",
                "-o",
                tmp,
                "https://huggingface.co/"
                + repo
                + "/resolve/"
                + meta["sha"]
                + "/"
                + file,
            ],
            check=True,
        )
        if tmp.stat().st_size != entry["size"]:
            raise ValueError(file)
        if "lfs" in entry:
            with tmp.open("rb") as f:
                if (
                    hashlib.file_digest(f, "sha256").hexdigest()
                    != entry["lfs"]["sha256"]
                ):
                    raise ValueError("Invalid weights")
        tmp.replace(path)
    (dest / "revision").write_text(meta["sha"])
    return dest


if __name__ == "__main__":
    download(sys.argv[1], "--nano" in sys.argv)
