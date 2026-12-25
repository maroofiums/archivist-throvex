"""Start the whole local stack: THROVEX + llama-server (local model) + the Archivist.

    python run_stack.py                      # uses model/*.gguf and llama-server from PATH
    python run_stack.py --binary C:\\llama\\llama-server.exe --slots 2 --threads 4
    python run_stack.py --no-archivist       # only THROVEX and the model

What it does: render config/throvex.archivist.toml from the template, run ``throvex serve``
(which starts and supervises llama-server), wait until ``/readyz`` is healthy, then run the
Archivist with LLM_BACKEND=throvex. Ctrl+C stops everything it started.
"""
import argparse
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path
from string import Template

import httpx

ROOT = Path(__file__).resolve().parent


def find_model(arg: str | None) -> Path:
    if arg:
        return Path(arg).resolve()
    found = sorted((ROOT / "model").glob("*.gguf"))
    if not found:
        sys.exit("No model found. Run: python model/download_model.py")
    return found[0]


def find_binary(arg: str | None) -> str:
    cand = arg or os.getenv("LLAMA_SERVER_BIN") or shutil.which("llama-server") or shutil.which("llama-server.exe")
    if not cand or not shutil.which(cand) and not Path(cand).exists():
        sys.exit("llama-server not found. Pass --binary PATH, set LLAMA_SERVER_BIN, or put it on PATH.")
    return str(Path(cand).resolve()) if Path(cand).exists() else cand


def wait_ready(url: str, timeout: float, proc: subprocess.Popen) -> None:
    end = time.time() + timeout
    while time.time() < end:
        if proc.poll() is not None:
            sys.exit(f"THROVEX exited early (code {proc.returncode}); see the output above.")
        try:
            if httpx.get(url + "/readyz", timeout=2).status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(1)
    sys.exit(f"THROVEX was not ready after {timeout:.0f} s.")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--binary", help="path to llama-server")
    ap.add_argument("--model", help="path to a .gguf (default: first file in model/)")
    ap.add_argument("--slots", type=int, default=2, help="concurrent generations (llama-server -np)")
    ap.add_argument("--ctx-per-slot", type=int, default=4096, help="context tokens each slot gets")
    ap.add_argument("--threads", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument("--throvex-port", type=int, default=8100)
    ap.add_argument("--archivist-port", type=int, default=8000)
    ap.add_argument("--no-archivist", action="store_true")
    a = ap.parse_args()

    model, binary = find_model(a.model), find_binary(a.binary)
    cfg = ROOT / "config" / "throvex.archivist.toml"
    text = Template((ROOT / "config" / "throvex.archivist.toml.tmpl").read_text()).substitute(
        BINARY=binary.replace("\\", "/"), MODEL=str(model).replace("\\", "/"), SLOTS=a.slots,
        CTX_TOTAL=a.slots * a.ctx_per_slot, CTX_PER_SLOT=a.ctx_per_slot, THREADS=a.threads, PORT=a.throvex_port)
    cfg.write_text(text)
    url = f"http://127.0.0.1:{a.throvex_port}"
    print(f"model  : {model.name}\nengine : {binary}\nconfig : {cfg}")

    procs: list[subprocess.Popen] = []

    def stop(*_):
        for p in reversed(procs):
            if p.poll() is None:
                p.terminate()
        for p in procs:
            try:
                p.wait(10)
            except subprocess.TimeoutExpired:
                p.kill()

    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: (stop(), sys.exit(0)))
    try:
        throvex = subprocess.Popen(["throvex", "serve", str(cfg)], cwd=ROOT)
        procs.append(throvex)
        print("waiting for the model to load (the first start can take a minute)...")
        wait_ready(url, 300, throvex)
        print(f"THROVEX ready at {url}")
        if a.no_archivist:
            throvex.wait()
            return 0
        env = {**os.environ, "LLM_BACKEND": "throvex", "THROVEX_URL": url}
        arch = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(a.archivist_port)],
                                cwd=ROOT, env=env)
        procs.append(arch)
        print(f"Archivist at http://127.0.0.1:{a.archivist_port}/   (Ctrl+C stops everything)")
        arch.wait()
    finally:
        stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
