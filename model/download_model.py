"""Download a GGUF model into this folder (standard library only, resumable).

    python model/download_model.py                 # Qwen2.5-1.5B-Instruct, Q4_K_M, about 1.1 GB
    python model/download_model.py --size 0.5b     # about 0.4 GB, faster, weaker answers
    python model/download_model.py --size 3b       # about 2.1 GB, slower, better answers
    python model/download_model.py --url https://.../any-model.gguf

Files go next to this script. ``run_stack.py`` picks the first ``*.gguf`` it finds here.
"""
import argparse
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODELS = {
    "0.5b": ("Qwen/Qwen2.5-0.5B-Instruct-GGUF", "qwen2.5-0.5b-instruct-q4_k_m.gguf"),
    "1.5b": ("Qwen/Qwen2.5-1.5B-Instruct-GGUF", "qwen2.5-1.5b-instruct-q4_k_m.gguf"),
    "3b": ("Qwen/Qwen2.5-3B-Instruct-GGUF", "qwen2.5-3b-instruct-q4_k_m.gguf"),
}


def download(url: str, dest: Path) -> None:
    part = dest.with_suffix(dest.suffix + ".part")
    have = part.stat().st_size if part.exists() else 0
    req = urllib.request.Request(url, headers={"Range": f"bytes={have}-"} if have else {})
    with urllib.request.urlopen(req, timeout=60) as r:
        if have and r.status != 206:      # server ignored the range request: start again
            have = 0
        total = int(r.headers.get("Content-Length", 0)) + have
        with open(part, "ab" if have else "wb") as f:
            done = have
            while chunk := r.read(1 << 20):
                f.write(chunk)
                done += len(chunk)
                if total:
                    print(f"\r{done / 1e6:8.1f} / {total / 1e6:.1f} MB", end="", flush=True)
    print()
    part.rename(dest)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--size", choices=sorted(MODELS), default="1.5b")
    ap.add_argument("--url", help="direct link to any .gguf file (overrides --size)")
    a = ap.parse_args()
    if a.url:
        url, name = a.url, a.url.split("?")[0].rsplit("/", 1)[-1]
    else:
        repo, name = MODELS[a.size]
        url = f"https://huggingface.co/{repo}/resolve/main/{name}"
    dest = HERE / name
    if dest.exists():
        print(f"already there: {dest}")
        return 0
    print(f"downloading {url}")
    try:
        download(url, dest)
    except Exception as e:  # network, 404, disk
        print(f"failed: {e}\nDownload the file in a browser and put it in {HERE}", file=sys.stderr)
        return 1
    print(f"saved {dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
