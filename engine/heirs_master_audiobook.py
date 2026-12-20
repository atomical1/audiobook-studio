#!/usr/bin/env python3
"""Master approved Heirs chapters with looping music and M4B chapter markers."""
import argparse
from studio_platform import lock_exclusive, CONSOLE_FLAGS
import json
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path
import heirs_full_book as book
import heirs_nuanced_all as pacing

TITLE = "Heirs of the Force"
RATE = book.RATE


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error",
                    "-y", *map(str,args)], check=True, creationflags=CONSOLE_FLAGS)


def collect(numbers):
    plans = book.load_plans()
    ready, errors = [], []
    for n in numbers:
        try:
            items = plans[n]
            base = pacing.select_base(n, items)
            missing = [x["id"] for x in items if not book.cached(base,x)]
            if missing:
                raise RuntimeError("unverified clips: "+", ".join(missing))
            ready.append((n,base,items))
        except (OSError, ValueError, RuntimeError, SystemExit) as exc:
            errors.append(f"Chapter {n:02d}: {exc}")
    if errors:
        raise SystemExit("Mastering stopped; complete these chapters first:\n"+"\n".join(errors))
    return ready


def join_chapters(ready, dry, metadata, gap, preview_seconds=None):
    # Reassemble from the accepted clips, including any replacements made
    # after the chapter WAV was first generated.
    marks = []
    total = 0
    cap = None if preview_seconds is None else round(preview_seconds*RATE)
    quiet = bytes(2*round(gap*RATE))
    with wave.open(str(dry),"wb") as out:
        out.setparams((1,2,RATE,0,"NONE","not compressed"))
        for index, (n,base,items) in enumerate(ready):
            start = total
            for i,x in enumerate(items):
                if i:
                    delay,_ = pacing.transition(items,i)
                    silence=bytes(2*round(RATE*delay/1000))
                    if cap is not None:
                        silence=silence[:2*max(0,cap-total)]
                    out.writeframesraw(silence)
                    total+=len(silence)//2
                pcm=book.read_pcm(base/(x["id"]+".wav"))
                if cap is not None:
                    pcm=pcm[:2*max(0,cap-total)]
                out.writeframesraw(pcm)
                total+=len(pcm)//2
                if cap is not None and total>=cap:
                    break
            if index+1<len(ready) and cap is None:
                out.writeframesraw(quiet)
                total+=len(quiet)//2
            marks.append((n,start,total))
            print(f"Chapter {n:02d} added; audiobook {total/RATE/60:.1f} min",flush=True)
            if cap is not None and total>=cap:
                break
    if total<=0:
        raise RuntimeError("Empty narration.")
    lines=[";FFMETADATA1","title=Heirs of the Force","album=Heirs of the Force","genre=Audiobook"]
    for n,start,end in marks:
        lines.extend(["[CHAPTER]",f"TIMEBASE=1/{RATE}",f"START={start}",f"END={end}",f"title=Chapter {n}"])
    metadata.write_text("\n".join(lines)+"\n",encoding="utf8")
    return total/RATE,marks


def music_loop(source, temp, music_lufs):
    normalized=temp/"music_normalized.wav"
    ffmpeg("-i",source,"-vn","-af",
           f"loudnorm=I={music_lufs}:TP=-6:LRA=11,aresample=48000",
           "-ac","2","-ar","48000","-c:a","pcm_s16le",normalized)
    with wave.open(str(normalized),"rb") as w:
        seconds=w.getnframes()/w.getframerate()
    if seconds<2:
        raise ValueError("Choose music at least two seconds long.")
    # Create a seamless repeating section. The last few seconds blend into
    # the track's beginning; the loop starts immediately after that blend.
    fade=min(4.,seconds/4)
    end=seconds-fade
    loop=temp/"music_loop.wav"
    filters=(
        f"[0:a]asplit=3[middle][tail][head];"
        f"[middle]atrim=start={fade:.6f}:end={end:.6f},asetpts=PTS-STARTPTS[m];"
        f"[tail]atrim=start={end:.6f},asetpts=PTS-STARTPTS[t];"
        f"[head]atrim=end={fade:.6f},asetpts=PTS-STARTPTS[h];"
        f"[t][h]acrossfade=d={fade:.6f}:c1=tri:c2=tri[x];"
        f"[m][x]concat=n=2:v=0:a=1[out]"
    )
    ffmpeg("-i",normalized,"-filter_complex",filters,"-map","[out]",
           "-c:a","pcm_s16le",loop)
    return loop


def mix(dry, loop, metadata, seconds, output):
    # Speech is normalized independently of music. The sidechain reacts
    # to narration and gently ducks music; a long release reduces pumping.
    fade_in=min(2.,seconds/4)
    fade_out=min(4.,seconds/4)
    filters=(
        "[0:a]aformat=sample_rates=48000:channel_layouts=stereo,"
        "loudnorm=I=-18:TP=-2:LRA=11,aresample=48000,asplit=2[voice][key];"
        f"[1:a]atrim=duration={seconds:.6f},asetpts=PTS-STARTPTS,"
        f"afade=t=in:st=0:d={fade_in:.6f},"
        f"afade=t=out:st={seconds-fade_out:.6f}:d={fade_out:.6f}[music];"
        "[music][key]sidechaincompress=threshold=0.09:ratio=2:"
        "attack=65:release=700[ducked];"
        "[voice][ducked]amix=inputs=2:duration=first:normalize=0,"
        "alimiter=limit=0.89:level=0:latency=1[out]"
    )
    # Force the MP4 container explicitly: .m4b isn't recognized everywhere.
    ffmpeg("-i",dry,"-stream_loop","-1","-i",loop,"-f","ffmetadata","-i",metadata,
           "-filter_complex",filters,"-map","[out]","-map_metadata","2",
           "-map_chapters","2","-t",f"{seconds:.6f}",
           "-c:a","aac","-b:a","160k","-ar","48000","-ac","2",
           "-movflags","+faststart","-f","mp4",output)


def verify(path, expected, duration):
    result=subprocess.check_output(["ffprobe","-v","error","-show_chapters",
                                   "-show_format","-show_streams","-of","json",str(path)], creationflags=CONSOLE_FLAGS)
    info=json.loads(result)
    chapters=info.get("chapters",[])
    if len(chapters)!=len(expected):
        raise RuntimeError(f"Expected {len(expected)} chapter markers, got {len(chapters)}")
    if [c.get("tags",{}).get("title") for c in chapters] != [f"Chapter {n}" for n,_,_ in expected]:
        raise RuntimeError("Chapter marker order mismatch")
    actual=float(info["format"]["duration"])
    if abs(actual-duration)>1.0:
        raise RuntimeError(f"Output duration mismatch: {actual:.3f} vs {duration:.3f}s")
    if not any(s.get("codec_type")=="audio" for s in info["streams"]):
        raise RuntimeError("Output contains no audio")
    for c, (_, start, end) in zip(chapters,expected):
        if abs(float(c["start_time"])-start/RATE)>.03 or abs(float(c["end_time"])-end/RATE)>.04:
            raise RuntimeError("Chapter timestamps differ from the assembled audio")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--music",type=Path,required=True,help="Your chosen music file")
    p.add_argument("--music-lufs",type=float,default=-30,help="Music loudness before ducking; smaller = quieter")
    p.add_argument("--chapter-gap",type=float,default=2.)
    p.add_argument("--preview",action="store_true")
    p.add_argument("--preview-chapter",type=int,default=10)
    p.add_argument("--preview-seconds",type=float,default=90)
    p.add_argument("--keep-dry",action="store_true")
    a=p.parse_args()
    if not a.music.is_file():
        p.error("Music file does not exist. Pass the path to your background track.")
    if not -45<=a.music_lufs<=-20 or not 0<=a.chapter_gap<=15 or not 1<=a.preview_chapter<=22 or not 5<=a.preview_seconds<=300:
        p.error("Invalid music loudness, gap or preview setting.")
    for exe in ("ffmpeg","ffprobe"):
        if not shutil.which(exe):raise SystemExit("Missing "+exe)
    numbers=[a.preview_chapter] if a.preview else list(range(1,23))
    book.OUT.mkdir(parents=True,exist_ok=True)
    dest=book.OUT/"mastered"
    dest.mkdir(exist_ok=True)
    with (book.OUT/"render.lock").open("a") as lock:
        try:lock_exclusive(lock)
        except BlockingIOError:raise SystemExit("Finish the active renderer before mastering.")
        ready=collect(numbers)
        suffix=(f"_preview_ch{a.preview_chapter:02d}.m4a" if a.preview else ".m4b")
        final=dest/("Heirs_of_the_Force"+suffix)
        with tempfile.TemporaryDirectory(dir=dest) as d:
            temp=Path(d)
            dry=temp/"speech.wav"
            metadata=temp/"chapters.ffmeta"
            print("Assembling verified chapters...",flush=True)
            seconds,marks=join_chapters(ready,dry,metadata,a.chapter_gap,a.preview_seconds if a.preview else None)
            print("Preparing seamless music loop...",flush=True)
            loop=music_loop(a.music.resolve(),temp,a.music_lufs)
            print("Mixing narration and music...",flush=True)
            output=temp/final.name
            mix(dry,loop,metadata,seconds,output)
            verify(output,marks,seconds)
            output.replace(final)
            if a.keep_dry:
                dry.replace(dest/("Heirs_of_the_Force_dry"+("_preview" if a.preview else "")+".wav"))
            if not a.preview:
                shutil.copyfile(metadata,dest/"chapter_markers.ffmeta")
        print(f"Saved {final} ({seconds/60:.1f} min, {len(marks)} chapter markers)",flush=True)


if __name__=="__main__":
    main()
