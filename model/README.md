# model/

Put one `.gguf` file here. `run_stack.py` uses the first one it finds.

```bash
python model/download_model.py            # Qwen2.5-1.5B-Instruct Q4_K_M, about 1.1 GB
python model/download_model.py --size 0.5b
```

Any instruction-tuned GGUF works. Larger models answer better and run slower on CPU.
The files are not committed (see `.gitignore`).
