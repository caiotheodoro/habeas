"""Modal wrapper for the I9-IMG 2 inference runner (`cloud/i9img2_infer.py`).

    modal run cloud/modal_i9img2.py --bundle /path/to/bundle --arm qwen25vl7b \
        --conditions image,wrong_page,blank,audit --out /path/to/raw

The bundle is the label-free directory `habeas_model.i9img2_recorder export`
writes (job.json and pages/). Raw capture comes back as files; admission is a
separate offline step. Resumable: captured cells are kept on a Modal volume
under the bundle's job hash, so a pre-empted run continues where it stopped.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path

import modal

HERE = Path(__file__).parent
PACKAGES = ("torch==2.16.0", "torchvision==0.29.2", "transformers==5.27.1", "accelerate==1.16.0",
            "pillow==13.0.0", "sentencepiece==0.2.3", "protobuf==7.37.1", "timm==1.0.32",
            "num2words==0.5.14", "einops==0.8.2")
image = (modal.Image.debian_slim(python_version="3.11")
         .pip_install(*PACKAGES)
         .env({"HF_HOME": "/cache/hf", "HF_HUB_ENABLE_HF_TRANSFER": "0", "TOKENIZERS_PARALLELISM": "false"})
         .add_local_file(str(HERE / "i9img2_infer.py"), "/root/i9img2_infer.py"))
app = modal.App("habeas-i9img2")
cache = modal.Volume.from_name("habeas-i9img2-cache", create_if_missing=True)
raw = modal.Volume.from_name("habeas-i9img2-raw", create_if_missing=True)


@app.function(image=image, gpu="L40S", volumes={"/cache": cache, "/raw": raw}, timeout=60 * 60 * 5)
def infer(job: bytes, pages: dict[str, bytes], arm: str, conditions: list[str], limit: int | None,
          wrong_limit: int | None, batch: int) -> dict[str, bytes]:
    import sys
    sys.path.insert(0, "/root")
    import i9img2_infer

    run_id = hashlib.sha256(job).hexdigest()[:16]
    work = f"/tmp/{run_id}"
    os.makedirs(f"{work}/pages", exist_ok=True)
    with open(f"{work}/job.json", "wb") as f:
        f.write(job)
    for name, data in pages.items():
        with open(f"{work}/pages/{name}", "wb") as f:
            f.write(data)
    out = f"/raw/{run_id}"
    i9img2_infer.run(f"{work}/job.json", f"{work}/pages", arm, conditions, out, limit, batch, wrong_limit)
    raw.commit()
    cache.commit()
    names = [f"{arm}.{c}.raw.jsonl" for c in conditions] + [f"{arm}.meta.json"]
    return {n: open(os.path.join(out, n), "rb").read() for n in names}


@app.function(image=image, gpu="L40S", volumes={"/cache": cache, "/raw": raw}, timeout=60 * 60 * 5)
def infer_stored(run_id: str, arm: str, conditions: list[str], wrong_limit: int | None, batch: int) -> None:
    """Same run as `infer`, reading a bundle already on the raw volume under _bundle/<run_id>.

    Started with `spawn`, so it does not depend on the launching machine staying
    connected; the capture stays on the volume and is fetched afterwards.
    """
    import sys
    sys.path.insert(0, "/root")
    import i9img2_infer

    src = f"/raw/_bundle/{run_id}"
    with open(f"{src}/job.json", "rb") as f:
        if hashlib.sha256(f.read()).hexdigest()[:16] != run_id:
            raise RuntimeError("stored bundle does not match its run id")
    i9img2_infer.run(f"{src}/job.json", f"{src}/pages", arm, conditions, f"/raw/{run_id}", None, batch, wrong_limit)
    raw.commit()
    cache.commit()


def _plan(store: str, arm: str, items: list[list[str]], batch: int, limit: int | None) -> None:
    """I9-IMG 3: run several stored jobs for one arm. `store` is a directory on
    the raw volume holding pages/<set>/ and jobs/<name>.json; each item is
    [job name, page set]. Capture goes to /raw/<job hash prefix>/."""
    import sys
    sys.path.insert(0, "/root")
    import i9img2_infer

    for name, pageset in items:
        job_path = f"/raw/{store}/jobs/{name}.json"
        with open(job_path, "rb") as f:
            run_id = hashlib.sha256(f.read()).hexdigest()[:16]
        i9img2_infer.run(job_path, f"/raw/{store}/pages/{pageset}", arm, ["image", "image_abstain"],
                         f"/raw/{run_id}", limit, batch)
        raw.commit()
    cache.commit()


@app.function(image=image, gpu="L40S", volumes={"/cache": cache, "/raw": raw}, timeout=60 * 60 * 6)
def plan_l40s(store: str, arm: str, items: list[list[str]], batch: int, limit: int | None) -> None:
    _plan(store, arm, items, batch, limit)


@app.function(image=image, gpu="A100-80GB", volumes={"/cache": cache, "/raw": raw}, timeout=60 * 60 * 6)
def plan_a100(store: str, arm: str, items: list[list[str]], batch: int, limit: int | None) -> None:
    _plan(store, arm, items, batch, limit)


@app.local_entrypoint()
def start3(store: str, arm: str, items: str, gpu: str = "L40S", batch: int = 12, limit: int = 0) -> None:
    """items: comma-separated job:pageset pairs, e.g. B.w0:B,A.w0:A"""
    plan = [x.split(":") for x in items.split(",")]
    fn = plan_a100 if gpu == "A100-80GB" else plan_l40s
    call = fn.spawn(store, arm, plan, batch, limit or None)
    print(f"{arm}: spawned {call.object_id}")


@app.local_entrypoint()
def start(run_id: str, arm: str, conditions: str, wrong_limit: int = 0, batch: int = 12) -> None:
    call = infer_stored.spawn(run_id, arm, conditions.split(","), wrong_limit or None, batch)
    print(f"{arm}: spawned {call.object_id}")


@app.local_entrypoint()
def main(bundle: str, arm: str, out: str, conditions: str = "image,wrong_page,blank",
         limit: int = 0, wrong_limit: int = 0, batch: int = 12) -> None:
    job = Path(bundle, "job.json").read_bytes()
    pages = {p.name: p.read_bytes() for p in sorted(Path(bundle, "pages").glob("*.png"))}
    files = infer.remote(job, pages, arm, conditions.split(","), limit or None, wrong_limit or None, batch)
    os.makedirs(out, exist_ok=True)
    for name, data in files.items():
        Path(out, name).write_bytes(data)
        print(f"{name}: {len(data)} bytes")
