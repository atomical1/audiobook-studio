#!/usr/bin/env python3
"""Resolve punctuation-only clips and collect spoken rejected takes for listening."""
import argparse
import fcntl
import json
import re
import shutil
import wave
from pathlib import Path
import heirs_full_book as book

def find_base(chapter, items):
    refs = book.references({x["role"] for x in items})
    signature = dict(model=book.MODEL, mode="original", attention="sdpa",
                     renderer=book.digest(Path(book.__file__).read_bytes()),
                     clips=items,
                     voice_hashes={r: book.voice_hash(refs[r]) for r in sorted(refs)})
    key = book.digest(json.dumps(signature, sort_keys=True, ensure_ascii=False).encode())[:16]
    base = book.OUT / f"chapter_{chapter:02d}" / ("sdpa-" + key)
    if not base.is_dir():
        raise RuntimeError("No render for the current references and settings")
    if json.loads((base / "signature.json").read_text(encoding="utf8")) != signature:
        raise RuntimeError("Render signature differs from the current references")
    return base


def uniform_assemble(base, items, chapter, gap_ms):
    if not items or not all(book.cached(base, item) for item in items):
        raise RuntimeError("Chapter still has missing or unverified clips")
    silence = bytes(2 * round(book.RATE * gap_ms / 1000))
    pcm = bytearray()
    timings = []
    for i, x in enumerate(items):
        if i:
            pcm.extend(silence)
        stamp = len(pcm) / (2 * book.RATE)
        timings.append(f"{stamp:.3f}\t{x['id']}\t{x['role']}\t{x['text']}")
        pcm.extend(book.read_pcm(base/(x["id"] + ".wav")))
    name = f"Heirs_Chapter_{chapter:02d}_uniform_{gap_ms}ms"
    book.write_pcm(base/(name + ".wav"), pcm)
    (base/(name + "_timing.tsv")).write_text("\n".join(timings) + "\n", encoding="utf8")
    print("Saved", base/(name + ".wav"), flush=True)




def normalize(text):
    # Exact matching after a small list of equivalent spoken spellings.
    text = " ".join(book.words(text))
    text = re.sub(r"\b(?:threepio|threepo|three pee oh|three p o|3po|3 p o)\b", "threepio", text)
    text = re.sub(r"\b(?:em teedee|em tee dee|em tee d|em t d|emteedee|mtd|m t d|m tee dee|m teedee)\b", "emteedee", text)
    text = re.sub(r"\b(?:twenty|20)\b", "twenty", text)
    return text


def repair_spelling(base, item, records):
    expected = normalize(item["text"])
    if not expected:
        return False
    for record in reversed(records):
        if record.get("item") != item or record.get("reason") not in ("transcript mismatch", "word count mismatch"):
            continue
        if normalize(record.get("heard", "")) != expected:
            continue
        take = record.get("take", "")
        if not take.endswith(".wav") or Path(take).name != take:
            continue
        try:
            pcm = book.read_pcm(base / "takes" / take)
        except (OSError, ValueError, EOFError, wave.Error):
            continue
        seconds = len(pcm) / (2 * book.RATE)
        n = len(book.words(item["text"]))
        if not max(.14, n*.15) <= seconds <= max(3.2,n*.69+1.5):
            continue
        f = base / (item["id"]+".wav")
        book.write_pcm(f, pcm)
        meta = dict(record, hash=book.digest(pcm), reason="",
                    spelling_verified=True, original_rejection=record["reason"])
        book.save_json(f.with_suffix(".json"), meta)
        print(f"  Accepted spelling-equivalent transcript for {item['id']}: {record['heard']}")
        return True
    return False


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--approve", nargs=2, metavar=("CHAPTER", "TAKE.wav"),
                   help="Approve a spoken take after listening.")
    a = p.parse_args()
    chapters = [5, 6, 7, 8, 9, 10]
    plans = book.load_plans()
    review = book.OUT / "batch_review_5_10"
    book.OUT.mkdir(parents=True, exist_ok=True)
    with (book.OUT / "render.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit("Stop or finish the render first.")
        bases = {n: find_base(n, plans[n]) for n in chapters}
        if a.approve:
            n = int(a.approve[0])
            if n not in bases:
                p.error("Choose a chapter from 5–10.")
            book.approve_take(bases[n], plans[n], a.approve[1])
        review.mkdir(parents=True, exist_ok=True)
        report = []
        for n, base in bases.items():
            items = plans[n]
            log = base / "attempts.jsonl"
            records = [json.loads(line) for line in log.read_text(encoding="utf8").splitlines()] if log.is_file() else []
            unresolved = []
            for item in items:
                if book.cached(base, item):
                    continue
                if item["text"].strip() in ("...", "…"):
                    f = base / (item["id"] + ".wav")
                    pcm = bytes(2 * round(book.RATE * .15))
                    book.write_pcm(f, pcm)
                    book.save_json(f.with_suffix(".json"), dict(item=item, hash=book.digest(pcm),
                                   reason="Punctuation-only pause; no speech required", seconds=.15))
                    print(f"Chapter {n:02d} {item['id']}: ellipsis represented by silence.")
                    continue
                if repair_spelling(base, item, records):
                    continue
                unresolved.append(item["id"])
                title = f"Chapter {n:02d}, {item['id']}, {item['role']}: {item['text']}"
                report.append(title)
                print(title)
                d = review / f"chapter_{n:02d}" / item["id"]
                d.mkdir(parents=True, exist_ok=True)
                for r in records:
                    if r.get("item") != item or not r.get("reason"):
                        continue
                    take = r.get("take", "")
                    if Path(take).name != take or not take.endswith(".wav"):
                        continue
                    src = base/"takes"/take
                    if src.is_file():
                        shutil.copy2(src, d/take)
                        line = f"  {take} | Whisper: {r.get('heard','')} | {r['reason']}"
                        report.append(line)
                        print(line)
                report.append("")
            if not unresolved:
                uniform_assemble(base, items, n, 150)
        report_path = review / "REVIEW.txt"
        report_path.write_text("\n".join(report) + "\n", encoding="utf8")
        if report:
            print("Listen to the rejected takes in:", review)
            print("Approve a correct-sounding take with --approve CHAPTER TAKE.wav")
        else:
            print("All six chapters are ready with uniform 150 ms spacing.")


if __name__ == "__main__":
    main()
