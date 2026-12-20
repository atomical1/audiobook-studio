# Audiobook Studio for Windows

The Windows preview uses Tauri 2, WebView2, React, TypeScript, a private Python 3.12 service, SQLite and FFmpeg. See [Windows build instructions](desktop/README.md) and the [implementation plan](WINDOWS_PLAN.md). The Windows CI job builds a per-user NSIS installer. The installer and real GPU generation still need validation before client deployment.

Launch from Start and open **System** to install the optional NVIDIA runtime. Choose **Install runtime only** to use existing local models. Place complete model directories named `Qwen3-TTS-12Hz-1.7B-Base`, `Qwen3-TTS-12Hz-1.7B-VoiceDesign` and `whisper-base.en` under the displayed models folder or set `STUDIO_MODELS` before launch. The combined install downloads missing models. Generation runs offline.

Before migrating, stop both applications and back up the complete project. Copy the workspace including `.audiobook-studio`, voices, scripts and output into a separate Windows folder. Set `STUDIO_ROOT` to that copy or use the default `%USERPROFILE%\audiobook-project`. Check project health and selected takes before generating. The React workspace opens the existing editor for voice, script, audio and mastering tools. Editor theme and mix controls use browser storage and may reset on relaunch.

## Legacy Studio 1.2 WSL instructions

A private, single-user audiobook workstation for Ubuntu under WSL 2. Open the browser on Windows and keep the model, recordings and project data in Linux. Start with [the first-run guide](RUNBOOK.md). Read [the migration report](COMPATIBILITY.md) for the exact cache checks, integration boundaries and test coverage.

## Install

Extract the folder next to the existing engine scripts in `~/audiobook-project`. The package includes the five adapted runtime modules. Keep all original scripts in place. You need your existing Python 3.12 Qwen environment with NumPy and the local model caches, plus FFmpeg and FFprobe on PATH. The installed Qwen, PyTorch, CUDA, Transformers, SoundFile and optional FlashAttention packages remain under your control.

```bash
cd ~/audiobook-project/AudiobookStudio
bash setup.sh
bash start.sh
```

The setup checks for a suitable web stack. If absent it uses pip to install only web dependencies and their dependencies into this application's private `.web-packages` directory. This step may require internet access. It never installs a GPU package or changes the active virtual environment. The server uses the web stack and starts generation jobs through the same Python interpreter with the private web path removed. Generation workers request offline Hugging Face operation. Cache Qwen Base, VoiceDesign and Whisper through the established local workflow before using the relevant feature. A missing model produces a job error. No cloud inference, analytics, external fonts or accounts are used. The optional Windows opener invokes PowerShell with a fixed loopback URL.

Use a different root or port when needed. Explicitly supply a matching interpreter when the virtual environment lives elsewhere.

```bash
export STUDIO_ROOT="$HOME/audiobook-project"
export STUDIO_PYTHON="$STUDIO_ROOT/.venv/bin/python"
export STUDIO_PORT=8765
bash setup.sh
bash start.sh --no-open
```

Open **http://127.0.0.1:8765** on Windows. Keep the terminal open. Use Ctrl+C to quit after queued work has stopped. The service binds to IPv4 loopback and checks Host, Origin and the write header. Do not expose it through a public tunnel or network proxy. This is a trusted local workspace. The application serves media through indexed identifiers, and all project paths must stay inside the selected root. Keep the root on Linux storage for faster SQLite and WAV access. Work on only one project root per GPU at a time.

## Production workflow

- **Library** links the existing full voice plan with its cache. Choose **Import existing project** for Heirs. A regular JSON upload creates an independent book. EPUB import reads UTF-8 XHTML in spine order, maps text-bearing spine entries to chapters, preserves paragraph order and stages provisional narrator roles. A pasted manuscript creates one chapter, with one paragraph per line. The plus in Overview appends chapters. Check headings, front matter, footnotes and dialogue before confirming inferred speakers in Script. Encrypted EPUBs and scanned pages need a readable source.
- **Overview** displays real chapter counts, flags, outstanding speaker reviews and disk estimates. Estimated new PCM uses 2.5 spoken words per second, excluding retries. Select chapters across filters or clear the selection. The folder icon opens **Project folders** with an Explorer shortcut when available and a copy button for each path.
- **Script** keeps the original source separate from spoken text. Assign a role, change a line, split on independently selected source and spoken word boundaries, or merge adjacent lines of the same role and paragraph. Only new chunks get new IDs. Use **Pronunciations** for a case-sensitive whole-word replacement across the book. The book's pronunciation history appears there. Test a new spelling with a clone first. Your imported Jason spelling and recorded per-line overrides remain available. Source text remains accessible after pronunciation edits. A restore point precedes every plan edit. Use **Settings → Export voice plan** to save a v1 speaker-tagged plan.
- **Voice Studio** provides a shared reference library and a cast for each book. Import a clean recording plus the matching transcript. Trim start and end in seconds. An end of zero uses the remainder, with a 29-second validation ceiling. Original uploads are retained. Waveforms show peak samples and RMS dBFS. VoiceDesign generates three to five seeded takes with the same dialogue and prompt. Pick cards for sequential playback, inspect each take, run a clone test and deliberately assign the preferred version. Clone conditioning uses the approved reference and transcript. Delivery and accent instructions apply to VoiceDesign. Export a reference ZIP, extract it, and use its WAV and text to import it on another installation. Listen for accents, pronunciation and likeness yourself.
- **Generation** defaults to original transcript-conditioned Qwen cloning on CUDA at bfloat16 with SDPA and a native batch size of 8. Use 1, 2, 4, 8 or auto benchmark. The native engine prepares a prompt per role, sorts by word count and preserves clip order for assembly. Temperature 0.75, top-p 0.95, repetition penalty 1.05 and non-streaming mode false follow the supplied worker. GPU Whisper uses FFmpeg mono 16 kHz and the supplied duration and similarity checks. A sequential pipeline warning alone does not indicate an error. FlashAttention 2 is an explicit single-clip alternative in Settings. A backend change changes the speech key. Benchmark reports are measured locally.
- **Job queue** runs one job at a time per root. Generation timing comes from worker responses. Accepted throughput includes elapsed setup time. ETAs remain estimates. Rejected counts are failed attempts, with unresolved lines counted separately. Pause and cancellation are cooperative. Scans, model loading and FFmpeg calls may need to finish their current unit. A failed replacement leaves the previous performance available. Returning to a previous take changes the active selection. All takes keep their files and metadata.
- **Audio review** can open imported chapter timing TSVs, complete assemblies and partial playback. Build playback to hear the available clips in order. Missing clips are skipped, so preview timestamps can differ from a completed chapter. The legend below the timeline highlights the current speaker in Audio review and Pacing. Hover over a block to identify a speaker and clip. Color assignments follow the role across recordings and books in this workspace, including later voice changes. Click the colored timeline, enter a time in seconds or minutes and seconds, search by role, wording, status or ID, and flag a position. Compare takes, read Whisper output and listen before accepting a mismatch. The exact-alias action checks every normalized word and duration. The version menu lets you compare assemblies.
- **Pacing** uses the original transition classifier and priority. Book values and individual overrides are added silence in milliseconds. Clear a manual value to restore automatic timing. Recorded pauses remain in the original waveform. Reassembly creates a new version with timing and gap files.
- **Mastering** reads the latest verified take of every selected line and rechecks PCM. An unresolved missing take, flagged issue or provisional role blocks final export. To preview an unfinished chapter, use partial playback in Audio review. The mix preview defaults to 90 seconds in Chapter 10 when available. M4B uses AAC stereo 160 kbps at 48 kHz with ordered chapter markers. MP3 is 192 kbps and WAV is stereo PCM. Navigation is verified for the M4B/M4A path. Use Settings for title, author, series and JPEG/PNG cover art. WAV has no embedded cover. Use the dry option to retain unprocessed 24 kHz mono speech as well.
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
- **Play** is a timing audition. It uses browser decoding and an approximate gain reduction for ducked cues. Loading a long source can delay its first audition. Tracks over 20 minutes and formats the browser cannot decode require a rendered preview. The rendered preview and the master use FFmpeg, stereo placement at 48 kHz, fades, loop seam blending, speech-driven ducking and peak limiting. Browser playback uses the new lanes only. Continuous beds use the settings saved in Mastering in this browser.
- The sound editor uses chapter time without the optional chapter heading. Export adds any headings and interchapter gaps before resolving cue positions. Short preview normalization and continuous music position can differ from a whole-book export. Listen to the exported chapter for final review.
- A changed or missing source must be restored, muted or replaced. If a cue's speech clip is no longer available, move or remove the cue. The editor prevents merging away an anchored second line.
- Music, effects and generated audio remain local. Back up the entire project including the hidden Studio folder, since the voice plan JSON alone does not store placements. The local media library expects your own source files. No third-party tracks are included.

## Working with multiple books

Place an EPUB or a v1 `script.json` in `books/<book name>/`. Return to Library and choose the desired source under **Found in books/**. If both files are present, pick the tagged JSON for existing speaker assignments. Importing the EPUB as well creates a second project. Keep the linked Heirs project in its original location. Studio looks for its voice plan in `scripts/` first and in the root as a fallback.

Voice versions and speaker colors are shared across the workspace. In Script → Pronunciations, a rule from another project can be copied into this book for review. Apply it explicitly to change speech. Settings → Project health & storage shows missing files, voice issues and take sizes. Clear listening copies to reclaim the temporary speech cache. No accepted takes, rejected recordings or masters are removed by that control.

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
  scripts/                        Python utilities you get from ChatGPT
  AudiobookStudio/                installed app
  .venv/                          existing environment
  .audiobook-studio/              internal index, logs, imports and older Studio media
```

Keep existing scripts, shortcuts and voice plans where they are. Both the original and reorganized layouts work. Some older scripts locate their inputs relative to their own file. Save new helpers in `scripts/` and run them from the project root. Studio never executes files dropped into that folder.

```bash
cd ~/audiobook-project
.venv/bin/python scripts/your_program.py
```

For a new script, locate the project with `Path(__file__).resolve().parents[1]`. To reach the folders in Windows, use **Project folders** in Studio or run `cd ~/audiobook-project && explorer.exe .` in Ubuntu.

Studio tracks approvals and media paths in its index. Earlier versions of references and audio remain available at their original paths. The original CLI continues to use its own cache. Use Studio for subsequent Studio exports. Rescan after completing an external CLI job. Original media must stay in place for linked projects. Make backups while the server is stopped. The book plan export alone does not contain recordings or approval history.

## Implementation and testing

FastAPI serves a static HTML, JavaScript and CSS client, with SQLite transactions, local HTTP byte ranges, polling and isolated Python workers. This avoids a second build toolchain or a Node runtime on the production PC. Inter and Lucide are included locally with licenses. No frontend build is required. The Windows port retains the Studio 1.2 renderer compatibility identifier. See `COMPATIBILITY.md` for the source inventory.

For an isolated demo, run `bash start.sh --demo` then choose **Import existing project**. The demo creates a disposable two-chapter project with synthetic tones, simulated transcript mismatches and no actual speech. Keep playback volume low. The standalone JSON in examples can also be imported into the regular library and mapped to real voices.

Run the test suite from the application directory. The tests use temporary roots. TestClient needs HTTPX. Optional controller tests require Node 20 or newer. The browser test needs Playwright and its Chromium build. To isolate all test dependencies from Qwen, the following example creates a separate environment.

```bash
python3.12 -m venv .test-env
source .test-env/bin/activate
python -m pip install -r requirements.txt numpy httpx playwright
python -m unittest -v tests.test_studio
python -m tests.ui_check
python -m playwright install chromium
python -m tests.ui_check --browser
deactivate
```

`tested.lock` records exact versions in the development environment for comparison. It excludes the separate production GPU stack. The deployment script prefers compatible existing packages. If the browser test reports missing Linux browser libraries, use a development machine with those browser dependencies installed. The Windows browser used for normal operation needs no Playwright installation.

