"""Exact-token retrieval tasks and book-level splits. No model outputs enter data generation."""
import hashlib
import random
from functools import lru_cache
from pathlib import Path

from tokenizers import Tokenizer
from .io_utils import CACHE, UPSTREAM, fingerprint, model_dir, models, read, sha

# Distinct surfaces survive tokenization. Each key belongs to just one item/record.
FORMATS = {
    "cal_a": [("\nEntry ", " ="), ("\nFile ", " :")],
    "cal_b": [("\nCard ", " ->"), ("\nIndex ", " =")],
    "dev": [("\nRecord ", " is"), ("\nLabel ", " :")],
    "blind": [("\nItem ", " :"), ("\nNote ", " =")],
}
OFFSETS = {"cal_a": (1, 9, 17, 25), "cal_b": (3, 11, 19, 27),
           "dev": (4, 12, 20, 28), "blind": (6, 14, 22, 30)}
NAMES = {"cal_a": "oak", "cal_b": "pine", "dev": "elm", "blind": "ash"}
COLORS = [" red", " blue", " green", " gold"]
FILLER = (
    "The meeting ended before lunch. ", "A page had been folded in the middle. ",
    "They left a short message on the desk. ", "There was another shelf by the door. ",
    "The notes belonged to an earlier session. ", "A visitor signed the register. ",
    "The clerk checked the list again. ", "Someone had moved the spare chair. ",
    "Everything was quiet in the room. ", "They opened the next folder. ",
)
DIGITS = "b c d f g h j k m n p r s t v z".split()


def seeded(tag):
    return random.Random(int(hashlib.sha256(tag.encode()).hexdigest()[:16], 16))


def tokenizer(cfg):
    ms = models(cfg)
    assert len(ms) == 2 and ms[0]["files"]["tokenizer.json"]["blobId"] == ms[1]["files"]["tokenizer.json"]["blobId"]
    return Tokenizer.from_file(str(model_dir(ms[1]) / "tokenizer.json"))


def key_string(number):
    assert number < 16 ** 5
    return " ".join(DIGITS[(number // (16 ** power)) % 16] for power in range(4, -1, -1))


def make_items(cfg, split):
    tok = tokenizer(cfg)
    encode = lambda s: tok.encode(s, add_special_tokens=False).ids
    singleton = [encode(color) for color in COLORS]
    assert all(len(t) == 1 for t in singleton)
    colors = [t[0] for t in singleton]
    filler = [encode(f) for f in FILLER]
    assert set(colors).isdisjoint(t for line in filler for t in line)
    n = cfg[{"blind": "test_per_cell", "dev": "dev_per_cell"}.get(split, "cal_per_cell")]
    result = []
    for length in cfg["lengths"]:
        for band, base in [("lower", length // 4), ("upper", 3 * length // 4)]:
            for task in ["single", "multi"]:
                for rep in range(n):
                    ident = f"{cfg['id']}/{split}/{length}/{band}/{task}/{rep}"
                    rng = seeded(ident)
                    # Hash each item's key index by a deterministic bijection within the split.
                    serial = (len(result) * 137 + 911) % 65521
                    keys = [f"{NAMES[split]} {cfg['id']} {key_string(4 * serial + i)}" for i in range(4)]
                    # Preserve the registered pilot. Prospective profiles remove the
                    # deterministic association between a key's last symbol and its role.
                    if cfg.get("shuffle_key_roles", False):
                        seeded("key-role/" + ident).shuffle(keys)
                    prefix, sep = FORMATS[split][rep % len(FORMATS[split])]
                    cues = [encode(prefix + key + sep) for key in keys]
                    assert len({tuple(c) for c in cues}) == 4
                    tokens = []
                    while len(tokens) < length:
                        tokens.extend(rng.choice(filler))
                    tokens = tokens[:length]
                    target = rng.randrange(4)
                    distance = base + OFFSETS[split][rng.randrange(4)]
                    q = length - 2
                    source = q - distance
                    occupied = set()

                    def insert(start, fragment):
                        cover = set(range(start, start + len(fragment)))
                        assert min(cover) >= 0 and max(cover) < length and occupied.isdisjoint(cover)
                        occupied.update(cover)
                        tokens[start:start + len(fragment)] = fragment

                    insert(source - len(cues[0]), cues[0] + [colors[target]])
                    insert(q + 1 - len(cues[0]), cues[0] + [colors[target]])
                    distractors = []
                    if task == "multi":
                        other = [i for i in range(4) if i != target]
                        rng.shuffle(other)
                        for idx, value in enumerate(other, 1):
                            fragment = cues[idx] + [colors[value]]
                            choices = [pos for pos in range(2, q - len(fragment) - len(cues[0]))
                                       if all(i not in occupied for i in range(pos-1, pos+len(fragment)+1))]
                            start = rng.choice(choices)
                            insert(start, fragment)
                            distractors.append(start + len(fragment) - 1)
                    assert tokens[source] == tokens[-1] == colors[target] and q - source == distance
                    result.append(dict(id=ident, length=length, band=band, task=task, key=keys[0],
                                       template=prefix.strip() + " <key>" + sep, distance=distance,
                                       q=q, source=source, distractors=distractors, target=target,
                                       candidates=colors, ids=tokens))
    return result


def item_manifest(records):
    return [{**{k: v for k, v in r.items() if k != "ids"}, "tokens_sha256": fingerprint(r["ids"])} for r in records]


def book_plan(cfg):
    upstream = read(UPSTREAM)["pg19"]
    plan = {}
    for split, n in cfg["books"].items():
        start = cfg.get("book_offsets", {}).get(split, 0)
        plan[split] = upstream[split][start:start + n]
        assert len(plan[split]) == n
    return plan


class Corpus:
    def __init__(self, cfg):
        self.cfg = cfg
        self.tokenizer = tokenizer(cfg)
        self.plan = book_plan(cfg)

    @lru_cache(maxsize=128)
    def tokens(self, path):
        text = (CACHE / "pg19" / path).read_text(encoding="utf-8")
        return self.tokenizer.encode(text, add_special_tokens=False).ids

    def excerpts(self, split):
        records = []
        for book in self.plan[split]:
            doc = book["object"]
            ids = self.tokens(doc)
            end = 3 * len(ids) // 4
            for length in self.cfg["lengths"]:
                assert end >= length
                records.append(dict(id=doc, length=length, start=end-length, end=end, ids=ids[end-length:end], corpus="pg19"))
        return records

    def training(self, seed):
        rng = seeded(f"train/{self.cfg['id']}/{seed}")
        records = []
        for step in range(1, self.cfg["train_steps"] + 1):
            length = self.cfg["lengths"][(step-1) % len(self.cfg["lengths"])]
            batch = []
            for _ in range(self.cfg["batch"]):
                path = rng.choice(self.plan["train"])["object"]
                ids = self.tokens(path)
                start = rng.randrange(len(ids) - length + 1)
                segment = ids[start:start+length]
                batch.append(dict(book=path, start=start, length=length, tokens_sha256=fingerprint(segment)))
            records.append(dict(step=step, batch=batch))
        return records

    def materialize(self, batch):
        return [self.tokens(r["book"])[r["start"]:r["start"] + r["length"]] for r in batch]
