"""Build the Daytona snapshot every test worker starts from (deps + Whisper model baked in).

  python scripts/build_worker_snapshot.py            # builds `adlens-worker-v3` if it does not exist
Bump SNAPSHOT when the worker's dependencies change (and set WORKER_SNAPSHOT for the API).
v2 adds onnxruntime and the UNISAL attention model (scripts/export_saliency_model.py makes the .onnx files;
UNISAL: Droste, Jiao & Noble, ECCV 2020, Apache-2.0, https://github.com/rdroste/unisal).
v3 swaps Whisper base for large-v3-turbo (docs/transcription.md) and raises the sandbox to 2 CPU / 4 GB / 8 GB.
"""
from pathlib import Path

import sys

from daytona import CreateSnapshotParams, Daytona, Image, Resources
from dotenv import load_dotenv

load_dotenv()
SNAPSHOT = "adlens-worker-v3"   # v3: Whisper large-v3-turbo baked in, 2 CPU / 4 GB / 8 GB disk
# turbo needs ~1 GB RAM and 1.6 GB on disk; 2 CPUs match OMP_NUM_THREADS below
RESOURCES = Resources(cpu=2, memory=4, disk=8)
MODELS = Path(__file__).resolve().parent.parent / ".saliency"

image = (
    Image.debian_slim("3.12")
    .pip_install(["opencv-python-headless", "numpy", "imageio-ffmpeg", "faster-whisper", "anthropic", "httpx",
                  "onnxruntime"])
    .add_local_file(MODELS / "unisal_image.onnx", "/home/daytona/models/unisal_image.onnx")
    .add_local_file(MODELS / "unisal_video.onnx", "/home/daytona/models/unisal_video.onnx")
    .add_local_file(MODELS / "unisal" / "LICENSE", "/home/daytona/models/UNISAL_LICENSE")
    .env({"ATTENTION_MODEL_DIR": "/home/daytona/models", "OMP_NUM_THREADS": "2"})
    .run_commands(
        # bake the ffmpeg binary and the Whisper model (docs/transcription.md) into the image so a test starts in seconds
        "python -c \"import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())\"",
        "python -c \"from faster_whisper import WhisperModel; WhisperModel('large-v3-turbo', device='cpu', compute_type='int8')\"",
    )
    .workdir("/home/daytona")
)

if __name__ == "__main__":
    d = Daytona()
    try:
        s = d.snapshot.get(SNAPSHOT)
        print("exists:", s.name, getattr(s, "state", ""))
        sys.exit(0)
    except Exception:  # noqa: BLE001 - not found -> build
        pass
    snap = d.snapshot.create(CreateSnapshotParams(name=SNAPSHOT, image=image, resources=RESOURCES), on_logs=lambda line: print(line, flush=True))
    print("built:", snap.name, getattr(snap, "state", ""))
