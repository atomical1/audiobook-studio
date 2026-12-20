#!/usr/bin/env python3
"""Reassemble existing speech using contextual dialogue and narration pauses."""
import argparse
import fcntl
import json
import re
from pathlib import Path
import heirs_full_book as book

SUBJECT = (
    r"(?:he|she|they|it|jason|jacen|jaina|tenel\s+ka|raynar|luke(?:\s+skywalker)?|"
    r"han(?:\s+solo)?|em[-\s]*tee[-\s]*dee|em\s+teedee|tionne|qorl|peckhum|"
    r"(?:their|his|her|the twins')\s+(?:father|mother|uncle|brother|sister|friend)|"
    r"(?:the|his|her)\s+(?:young|little|small|miniature|old|older|tall|former)?\s*"
    r"(?:droid|translator|pilot|jedi|twins|girl|boy|woman|man|soldier|trooper|companion|father|friend))"
)
VERB = (
    r"(?:said|asked|answered|replied|responded|added|continued|interrupted|"
    r"whispered|murmured|muttered|mumbled|shouted|yelled|cried|exclaimed|"
    r"called|screamed|shrieked|hissed|growled|snapped|retorted|"
    r"assured|explained|agreed|suggested|warned|begged|insisted|"
    r"told|admitted|observed|remarked|protested|complained|"
    r"announced|declared|repeated|commanded|ordered|promised|"
    r"chuckled|gasped|sputtered|stammered|inquired|translated|"
    r"confirmed|concluded|offered|commented|corrected|reported|"
    r"grumbled|reminded|pleaded|put\s+in|spoke\s+up|piped\s+up)"
)
ADVERB = r"(?:\s+(?:then|finally|quietly|softly|calmly|quickly|simply|slowly|immediately|nervously|eagerly|firmly|dryly|gravely|hesitantly))?"
TAG = re.compile(r"^\s*(?:" + SUBJECT + ADVERB + r"\s+" + VERB +
                 r"|" + VERB + ADVERB + r"\s+" + SUBJECT + r")\b", re.I)


def is_dialogue_tag(previous, current):
    return (previous["role"] != "narrator" and current["role"] == "narrator"
            and previous["par"] == current["par"]
            and TAG.match(current["text"].lstrip('“”"\'')) is not None)


def find_base(chapter, items):
    refs = book.references({x["role"] for x in items})
    signature = dict(model=book.MODEL, mode="original", attention="sdpa",
                     renderer=book.digest(Path(book.__file__).read_bytes()), clips=items,
                     voice_hashes={r: book.voice_hash(refs[r]) for r in sorted(refs)})
    key = book.digest(json.dumps(signature, sort_keys=True, ensure_ascii=False).encode())[:16]
    base = book.OUT / f"chapter_{chapter:02d}" / ("sdpa-" + key)
    if not base.is_dir():
        raise RuntimeError("No render for the current references and settings")
    if json.loads((base/"signature.json").read_text(encoding="utf8")) != signature:
        raise RuntimeError("Render signature differs from current references")
    return base


def ending(item):
    # Dialogue source may have closing quotation marks after punctuation.
    return item["text"].rstrip().rstrip('”"’').rstrip()


def transition(items, i):
    previous, current = items[i-1], items[i]
    a, b = previous["role"], current["role"]
    same_par = previous["par"] == current["par"]
    end = ending(previous)
    if a != "narrator" and a != b and end.endswith(("—", "–", "--")):
        return 50, "interruption"
    if is_dialogue_tag(previous, current):
        return 75, "dialogue to attribution"
    # A speech attribution is tied to the immediately preceding speaker.
    # If a different character responds after that attribution, allow a beat.
    if i >= 2 and a == "narrator" and b != "narrator" and is_dialogue_tag(items[i-2], previous):
        earlier = items[i-2]
        if earlier["role"] != b:
            if ending(earlier).endswith("?"):
                return 250, "question response after attribution"
            return 200, "different speaker after attribution"
        if same_par:
            return 75, "attribution to resumed dialogue"
    if a != "narrator" and b != "narrator" and a != b:
        if end.endswith("?"):
            return 250, "question response"
        return 200, "speaker change"
    if b == "narrator" and not same_par:
        return 250, "new narration paragraph"
    if a == b and same_par and not end.endswith((".", "?", "!", "…")):
        return 55, "within a sentence"
    return 150, "sentence or ordinary transition"


def assemble(base, items, chapter):
    from collections import Counter
    if not items or not all(book.cached(base,x) for x in items):
        raise RuntimeError("Chapter still has missing or unverified clips")
    pcm = bytearray()
    timings = []
    transitions = ["previous_id\tnext_id\tgap_ms\ttype"]
    counts = Counter()
    for i, x in enumerate(items):
        if i:
            gap, kind = transition(items,i)
            counts[kind] += 1
            pcm.extend(bytes(2 * round(book.RATE * gap / 1000)))
            transitions.append(f"{items[i-1]['id']}\t{x['id']}\t{gap}\t{kind}")
        timings.append(f"{len(pcm)/(2*book.RATE):.3f}\t{x['id']}\t{x['role']}\t{x['text']}")
        pcm.extend(book.read_pcm(base/(x["id"]+".wav")))
    name = f"Heirs_Chapter_{chapter:02d}_nuanced"
    book.write_pcm(base/(name+".wav"), pcm)
    (base/(name+"_timing.tsv")).write_text("\n".join(timings)+"\n",encoding="utf8")
    (base/(name+"_gaps.tsv")).write_text("\n".join(transitions)+"\n",encoding="utf8")
    print("Saved",base/(name+".wav"),flush=True)
    for kind,count in sorted(counts.items()):
        print(f"  {kind}: {count}")


def legacy_chapter_one(items):
    # The approved Chapter 1 narrator A was assembled by narrator_only.py.
    root = book.ROOT / "output" / "narrator_only"
    candidates = sorted(root.glob("*/Heirs_Chapter_01_Narrator_A.wav"),
                        key=lambda p: p.stat().st_mtime_ns, reverse=True)
    for master in candidates:
        base = master.parent
        try:
            if not all(book.cached(base, x) for x in items):
                continue
            # Ensure the individual clips are the same audio as the completed
            # chapter, including the user's selected narrator A.
            pcm = book.read_pcm(master)
            timing = master.with_name(master.stem+"_timing.tsv")
            stamps = {}
            for line in timing.read_text(encoding="utf8").splitlines():
                stamp, ident, role, text = line.split("\t",3)
                stamps[ident] = (round(float(stamp)*book.RATE),role,text)
            for x in items:
                start, role, text = stamps[x["id"]]
                if (role,text)!=(x["role"],x["text"]):
                    raise ValueError("Clip text differs from the completed chapter")
                data=book.read_pcm(base/(x["id"]+".wav"))
                if pcm.find(data, max(0,2*(start-13)),2*(start+13)+len(data)) < 0:
                    raise ValueError("Clip audio differs from the completed chapter")
            print("Using verified original Chapter 1 narrator A:",master,flush=True)
            return base
        except (OSError, ValueError, KeyError, EOFError):
            continue
    raise RuntimeError("No completed Chapter 1 narrator A render with matching verified clips was found")


def select_base(n, items):
    if n != 1:
        return find_base(n,items)
    try:
        base = find_base(n,items)
        if all(book.cached(base,x) for x in items):
            return base
    except (OSError, ValueError, RuntimeError, SystemExit):
        pass
    return legacy_chapter_one(items)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--chapter", nargs="+", default=["1-10"])
    args=p.parse_args()
    try:
        numbers=book.parse_chapters(args.chapter)
    except ValueError as exc:
        p.error(str(exc))
    plans=book.load_plans()
    book.OUT.mkdir(parents=True,exist_ok=True)
    with (book.OUT/"render.lock").open("a") as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit("Wait for the active render to finish.")
        for n in numbers:
            try:
                items=plans[n]
                assemble(select_base(n,items),items,n)
            except (OSError,ValueError,RuntimeError,SystemExit) as exc:
                print(f"Skipped chapter {n:02d}: {exc}",flush=True)
    print("Finished reassembly without speech generation.")


if __name__=="__main__":
    main()
