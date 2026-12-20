# Audiobook Studio for Windows

Produce audiobooks locally on Windows 11 x64. Import EPUB, a tagged JSON script or pasted text, assign voices, review recordings, add music and export M4B, MP3 or WAV. The per-user installer includes Python, FFmpeg, FFprobe and SoX. Voice generation uses an optional NVIDIA CUDA runtime with Qwen and Whisper.

Download the installer from [GitHub Releases](https://github.com/sentine1588/audiobook-studio/releases). Open **Audiobook Studio** from Start. Use **Settings → General** to check the library location and **Settings → System & GPU** to install voice generation. To migrate Studio 1.2, back up the library and open a separate copy. See the [Windows setup and recovery guide](RUNBOOK.md), [compatibility notes](COMPATIBILITY.md) and [changelog](CHANGELOG.md).

## Workspace settings

Open **Settings** in the sidebar or **Workspace settings** in the editor. **General** saves your theme and default SDPA batch size for this library. Open **System & GPU** for Qwen setup and hardware status. Book metadata and revision history stay under **Book settings** on each project.

To remove a project, select the trash icon on its Library card and confirm. Pause or finish active jobs first. **Settings → Trash** lets you restore the project with its recordings, choices and job history. Moving a project to Trash keeps the files on disk.

## Production workflow

- **Library** links the existing full voice plan with its cache. Choose **Import existing project** for Heirs. A regular JSON upload creates an independent book. EPUB import reads UTF-8 XHTML in spine order, maps text-bearing spine entries to chapters, preserves paragraph order and stages provisional narrator roles. A pasted manuscript creates one chapter, with one paragraph per line. Use **Add a chapter** in Script to append chapters. Check headings, front matter, footnotes and dialogue before confirming inferred speakers in Script. Encrypted EPUBs and scanned pages need a readable source.
- **Overview** displays real chapter counts, flags, outstanding speaker reviews and disk estimates. Estimated new PCM uses 2.5 spoken words per second, excluding retries. Select chapters across filters or clear the selection. The folder icon opens **Project folders** with an Explorer shortcut when available and a copy button for each path.
- **Script** keeps the original source separate from spoken text. Assign a role, change a line, split on independently selected source and spoken word boundaries, or merge adjacent lines of the same role and paragraph. Only new chunks get new IDs. Use **Pronunciations** for a case-sensitive whole-word replacement across the book. The book's pronunciation history appears there. Test a new spelling with a clone first. Source text remains accessible after pronunciation edits. A restore point precedes every plan edit. Use **Book settings → Export voice plan** to save a v1 speaker-tagged plan.
- **Voice Studio** provides a shared reference library and a cast for each book. Import a clean recording plus the matching transcript. Trim start and end in seconds. An end of zero uses the remainder, with a 29-second validation ceiling. Original uploads are retained. Waveforms show peak samples and RMS dBFS. VoiceDesign generates three to five seeded takes with the same dialogue and prompt. Pick cards for sequential playback, inspect each take, run a clone test and deliberately assign the preferred version. Clone conditioning uses the approved reference and transcript. Delivery and accent instructions apply to VoiceDesign. Export a reference ZIP, extract it, and use its WAV and text to import it on another installation. Listen for accents, pronunciation and likeness yourself.
- **Generation** defaults to original transcript-conditioned Qwen cloning on CUDA at bfloat16 with SDPA and a native batch size of 8. Use 1, 2, 4, 8 or auto benchmark. The native engine prepares a prompt per role, sorts by word count and preserves clip order for assembly. Temperature 0.75, top-p 0.95, repetition penalty 1.05 and non-streaming mode false follow the supplied worker. GPU Whisper uses FFmpeg mono 16 kHz and the supplied duration and similarity checks. A sequential pipeline warning alone does not indicate an error. FlashAttention 2 is an explicit single-clip alternative in **Book settings**. A backend change changes the speech key. Benchmark reports are measured locally.
- **Job queue** runs one job at a time per root. Generation timing comes from worker responses. Accepted throughput includes elapsed setup time. ETAs remain estimates. Rejected counts are failed attempts, with unresolved lines counted separately. Pause and cancellation are cooperative. Scans, model loading and FFmpeg calls may need to finish their current unit. A failed replacement leaves the previous performance available. Returning to a previous take changes the active selection. All takes keep their files and metadata.
- **Audio review** can open imported chapter timing TSVs, complete assemblies and partial playback. Build playback to hear the available clips in order. Missing clips are skipped, so preview timestamps can differ from a completed chapter. The legend below the timeline highlights the current speaker in Audio review and Pacing. Hover over a block to identify a speaker and clip. Color assignments follow the role across recordings and books in this workspace, including later voice changes. Click the colored timeline, enter a time in seconds or minutes and seconds, search by role, wording, status or ID, and flag a position. Compare takes, read Whisper output and listen before accepting a mismatch. The exact-alias action checks every normalized word and duration. The version menu lets you compare assemblies.
- **Pacing** uses the original transition classifier and priority. Book values and individual overrides are added silence in milliseconds. Clear a manual value to restore automatic timing. Recorded pauses remain in the original waveform. Reassembly creates a new version with timing and gap files.
- **Mastering** reads the latest verified take of every selected line and rechecks PCM. A missing take, failed replacement, flagged issue or provisional role blocks final export. Choose **Keep current performance** in Audio review to resolve a failed replacement without regenerating the line. To preview an unfinished chapter, use partial playback in Audio review. The mix preview defaults to 90 seconds in the active chapter. M4B uses AAC stereo 160 kbps at 48 kHz with ordered chapter markers. MP3 is 192 kbps and WAV is stereo PCM. Navigation is verified for the M4B/M4A path. Use **Book settings** for title, author, series and JPEG/PNG cover art. WAV has no embedded cover. Use the dry option to retain unprocessed 24 kHz mono speech as well.
- **Music** supports one normal track or a normal/action pair. Use a v1 cue map like `examples/Heirs_Music_Cues.json` for other books. Cue endpoints refer to the first and last included clip. Music transitions occur inside the action interval. The normal track remains elsewhere. The engine blends loop seams and ducks the bed under speech. Disable looping to play once and pad with silence. Track offsets are seconds into the prepared music. Preview timings are relative to the chosen chapter. To hear a cross-chapter transition, export the selected chapters together. Defaults are speech −18 LUFS, music −30 LUFS, threshold 0.09, 2:1 ratio, attack 65 ms, release 700 ms and a 2-second chapter gap. Imported verified title recordings enable the optional 0.5-second heading workflow. These are mix settings to audition, and final delivery loudness can differ after ducking and limiting.

## Music & SFX

1. Start with a chapter that has speech. In **Audio review**, stop near a line and choose **Place sound**. You can also open **Music & SFX** in the sidebar. The editor assembles a temporary listening copy from the current selected takes. If a line is missing, the editor skips it and shows a warning. Resolve missing lines before rendering a preview or exporting.
2. Select **Music** or **Effects** in the sound library and choose **Import audio**. For reuse across books, you can also put files into the project's `music/` or `sound_effects/` folders and press the circular rescan button. Start with WAV, MP3, M4A or FLAC. Uploads are limited to 512 MB per request. Keep referenced files in place.
3. Click the speech waveform, jump to a time such as `3:56.250`, or pause while listening. Press **+** beside a file to place it there. A file's play icon auditions the source on its own. Gold blocks represent music and purple blocks represent effects. The speech waveform uses the speaker colors.
4. Select a cue in the list or drag its block. Use **Start here** or **End here** at the playhead, or enter the exact time or duration. **Start in file** skips the beginning of the source recording. **Loop** fills the duration with repeated audio. **Lower under speech** enables sidechain compression. Levels are relative to the original file. Start quietly and check the mix with headphones. Mute, duplicate or remove individual cues without editing the source.
5. Press **Save cues** before leaving. Saving creates a project revision, with the same selected voice takes. **Render 25 s preview** saves the cues, then starts up to three seconds before the cursor. The result appears in this workspace and in Mastering. If it is a short chapter, playback ends at the chapter boundary.
6. In **Mastering**, leave **Include placed sounds** selected to mix saved cues into the export. The separate normal and action track selectors add continuous background beds. Leave them at **None** if your timeline already includes all music. For a speech-only export, turn off placed sounds and set both background selectors to **None**. **Keep a separate dry WAV** preserves an additional speech-only file.

For example, to play a forest ambience from 01:10 to 01:42, place it at 01:10, seek to 01:42 and choose **End here**. Enable looping if the source lasts less than 32 seconds. Place a separate short effect at 01:23.500, lower its volume and preview around the overlap.

### Timing and playback

- A cue follows its starting speech clip plus an offset in seconds. Prior pacing changes move that clip and its sound together. Cue duration is fixed in seconds. Recheck the end when editing dialogue within a long scene. A source ends naturally unless looping is enabled. Sounds stop at the end of their chapter. Use the normal/action beds for continuous music across chapters.
- **Play** is a timing audition. It uses browser decoding and an approximate gain reduction for ducked cues. Loading a long source can delay its first audition. Tracks over 20 minutes and formats the browser cannot decode require a rendered preview. The rendered preview and the master use FFmpeg, stereo placement at 48 kHz, fades, loop seam blending, speech-driven ducking and peak limiting. Browser playback uses the new lanes only. Continuous beds use the settings saved in Mastering for this project.
- The sound editor uses chapter time without the optional chapter heading. Export adds any headings and interchapter gaps before resolving cue positions. Short preview normalization and continuous music position can differ from a whole-book export. Listen to the exported chapter for final review.
- A changed or missing source must be restored, muted or replaced. If a cue's speech clip is no longer available, move or remove the cue. The editor prevents merging away an anchored second line.
- Music, effects and generated audio remain local. Back up the entire project including the hidden Studio folder, since the voice plan JSON alone does not store placements. The local media library expects your own source files. No third-party tracks are included.

## Working with multiple books

Place an EPUB or a v1 `script.json` in `books/<book name>/`. Return to Library and choose the desired source under **Available to import**. If both files are present, pick the tagged JSON for existing speaker assignments. Importing the EPUB as well creates a second project. Keep the linked Heirs project in its original location. Studio looks for its voice plan in `scripts/` first and in the root as a fallback.

Voice versions and speaker colors are shared across the workspace. In Script → Pronunciations, a rule from another project can be copied into this book for review. Apply it explicitly to change speech. **Book settings → Project health & storage** shows missing files, voice issues and take sizes. Clear listening copies to reclaim the temporary speech cache. No accepted takes, rejected recordings or masters are removed by that control.

## Local data

```text
audiobook-project/
  books/                          per-book source folders
  music/                          shared music and ambience
  sound_effects/                  shared sound effects
  voices/                         voice references and auditions
    <role>/reference.wav + reference.txt     original approved pair
    <name>/ref-…/ or design-…/               new versions, each with its own pair
  output/                         original CLI folders stay intact
    <book>/                       new Studio audio
      chapters-…/                 assembled WAVs
      master-…/                   finished exports
      takes-…/                    individual clips
  scripts/                        original plans and local utilities
  .audiobook-studio/              index, preferences, logs, imports and older media
```

The Windows installer keeps the application and models outside this library. Back up the whole library while Studio is closed. Keep linked audio and voice references in place. Use **Book settings → Rescan original cache** after completing an external render.

## Development

See [Windows build and release instructions](desktop/README.md) and the [implementation plan](WINDOWS_PLAN.md). The desktop shell uses Tauri 2 and WebView2. The React workspace and production editor share a loopback FastAPI service and SQLite index.

For the source editor under Linux or WSL, set `STUDIO_PYTHON` to a Python 3.12 interpreter with NumPy and have FFmpeg and FFprobe on PATH. Run `bash setup.sh` and then `bash start.sh --demo` for a disposable library with synthetic tones. Open `http://127.0.0.1:8765` and choose **Import existing project**. Omit `--demo` to use `STUDIO_ROOT` (default `~/audiobook-project`). Stop the server with Ctrl+C.
