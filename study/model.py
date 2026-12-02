import os
import platform
import sys
import time
from functools import lru_cache

import psutil
import torch
from torch.nn import functional as F
import transformers
from transformers import GPTNeoXForCausalLM
from .io_utils import model_dir


def setup(cfg, seed=0, device="cpu"):
    torch.manual_seed(seed)
    torch.set_num_threads(cfg["threads"])
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    if device.startswith("cuda"):
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.cuda.reset_peak_memory_stats(torch.device(device))


def now(device):
    if str(device).startswith("cuda"):
        torch.cuda.synchronize(device)
    return time.perf_counter()


def resources(device):
    if sys.platform == "win32":
        peak = psutil.Process().memory_info().peak_wset
    else:
        import resource
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024)
    gpu = str(device).startswith("cuda")
    return dict(device=str(device), backend="pytorch-sdpa/dense-mask", dtype="float32",
                peak_process_rss_bytes=peak, peak_cuda_allocated_bytes=torch.cuda.max_memory_allocated(device) if gpu else None,
                peak_cuda_reserved_bytes=torch.cuda.max_memory_reserved(device) if gpu else None,
                gpu=torch.cuda.get_device_name(device) if gpu else None, torch=torch.__version__, transformers=transformers.__version__,
                threads=torch.get_num_threads(), platform=platform.platform(), python=platform.python_version())


@lru_cache(maxsize=32)
def local_mask(length, width, device):
    positions = torch.arange(length, device=device)
    delta = positions[:, None] - positions[None, :]
    return ((delta >= 0) & (delta < width))[None, None]


class Hybrid:
    def __init__(self, meta, width, device):
        self.device = torch.device(device)
        self.net = GPTNeoXForCausalLM.from_pretrained(
            str(model_dir(meta)), local_files_only=True, attn_implementation="sdpa", torch_dtype=torch.float32
        ).to(self.device).eval()
        self.net.config.use_cache = False
        self.depth = len(self.net.gpt_neox.layers)
        self.width = width
        self.globals = set(range(self.depth))
        for layer in self.net.gpt_neox.layers:
            layer.attention.register_forward_pre_hook(self._attention_mask, with_kwargs=True)

    def _attention_mask(self, module, args, kwargs):
        if module.layer_idx not in self.globals:
            hidden = args[0] if args else kwargs["hidden_states"]
            kwargs["attention_mask"] = local_mask(hidden.shape[1], self.width, self.device)
        return args, kwargs

    def hidden(self, ids):
        return self.net.gpt_neox(input_ids=ids, use_cache=False).last_hidden_state

    def tensor(self, rows):
        return torch.tensor(rows, device=self.device, dtype=torch.long)

    @torch.inference_mode()
    def retrieve(self, batch):
        ids = self.tensor([r["ids"] for r in batch])
        logits = self.net.embed_out(self.hidden(ids)[:, -2]).float()
        target = ids[:, -1]
        nll = F.cross_entropy(logits, target, reduction="none")
        candidates = self.tensor([r["candidates"] for r in batch])
        small = logits.gather(1, candidates)
        pred = small.argmax(1).tolist()
        raw = logits.argmax(1).tolist()
        return [dict(id=r["id"], length=r["length"], band=r["band"], task=r["task"], target=r["target"], pred=p,
                     correct=int(p == r["target"]), free_correct=int(a == r["ids"][-1]), nll=l, choice_logits=z)
                for r,p,a,l,z in zip(batch, pred, raw, nll.tolist(), small.tolist())]

    @torch.inference_mode()
    def natural(self, batch, tail):
        ids = self.tensor([r["ids"] for r in batch])
        logits = self.net.embed_out(self.hidden(ids)[:, -tail-1:-1]).float()
        losses = F.cross_entropy(logits.flatten(0, 1), ids[:, -tail:].reshape(-1), reduction="none").view(-1, tail)
        return [dict(id=r["id"], corpus=r["corpus"], length=r["length"], start=r["start"], end=r["end"],
                     n_tokens=tail, nll=loss) for r,loss in zip(batch, losses.mean(1).tolist())]

    def step(self, batch, optimizer):
        ids = self.tensor(batch)
        optimizer.zero_grad(set_to_none=True)
        h = self.hidden(ids)
        logits = self.net.embed_out(h[:, :-1]).float()
        loss = F.cross_entropy(logits.flatten(0, 1), ids[:, 1:].reshape(-1))
        loss.backward()
        norm = torch.nn.utils.clip_grad_norm_(self.net.parameters(), 1.0, foreach=False, error_if_nonfinite=True)
        optimizer.step()
        return float(loss.detach()), float(norm)


def batches(rows, batch_size):
    for length in sorted({r["length"] for r in rows}):
        group = [r for r in rows if r["length"] == length]
        for i in range(0, len(group), batch_size):
            yield group[i:i + batch_size]
