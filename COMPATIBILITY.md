# Integration and migration report

## What stays compatible

The Windows port adapts the five original modules for portable locking and local model discovery. The inventory records the original Studio 1.2 files. The SHA-256 inventory below covers every Python file inspected in the supplied engine bundle. The older experimental and book-specific scripts remain in your original bundle, including the scripts that embed manuscript passages. Distribution includes no source book, real character recordings, model weights or user audiobook renders.

- `heirs_full_book.py` supplies model IDs, Engine subprocess isolation and watchdog, source hashing, reference identity, PCM handling, Whisper recognition, grading, single-clip generation and VoiceDesign. The original renderer digest is retained as a compatibility ID. Change it when speech generation semantics change.
- `heirs_batch.py` provides native list generation, matching prompt order, length sorting, batched evaluation and the size benchmark. Studio stages every output uniquely and commits successful rows before splitting failures. The worker has 60-second single and 120-second batch budgets, plus the original process grace and model startup allowance. A hard failure while loading a model stops the job and preserves finalized work.
- `heirs_nuanced_all.py` remains the authoritative transition classifier. The adapter groups question and speaker-change variants under their corresponding editable controls. It invokes the separate Narrator A verifier against individual waveforms and the millisecond timing file if the regular Chapter 1 render is incomplete.
- `heirs_finish_5_10.py` contributes the exact spelling normalizer. Punctuation alone uses a short silent PCM clip. Only full normalized transcript equality with valid duration qualifies as spelling repair. The existing fuzzy Whisper grade is retained for regular production. It cannot guarantee pronunciation or identity.
- `heirs_master_audiobook.py` contributes the seamless overlap loop, FFmpeg invocation and final chapter validation. The adapter adds custom markers and selected ranges, per-book titles, previews, optional dual-track action cues, artwork, versioning, assembly timing files and additional encoding formats.

The other sources informed mapping, approval history, versioned references, staged replacements, diagnostics and the launch defaults. Legacy tests that hard-code particular speakers or chapters stay outside the Studio execution path.

## Preservation rules

The initial linked-project scan uses `Heirs_of_the_Force_Full_Voice_Script.json`, approved role pairs and canonical aliases. It checks the stored signature against the renderer hash, model, original mode, attention, hashed directory name, per-role reference and exact original item. The recorded PCM digest must match. Compatible sibling renders can contribute matching items. Studio binds the separate Narrator A fallback to the initial reference hashes after waveform and marker verification. That older format cannot independently prove which reference file originally produced a recording. If these current references differ from the original cast, review Chapter 1 before production.

The importer reads rejected take logs, alternate spoken text stored in `tts_text`, timing TSVs, batch reports, saved masters and compatible chapter announcement caches. The optional legacy title cache requires an exact matching narrator signature and accepted PCM. The app can include those saved announcements. It does not synthesize missing headings automatically. A changed original plan requires a fresh JSON import as a separate book. Scans leave originals in place. A project with a different actual renderer hash should be inspected for compatibility before generating missing lines.

Version 1.1 adds a speaker_colors table if missing. It does not change speech signatures, project revisions or existing media paths. Keep the entire project root together, including voices, output, scripts and the hidden Studio folder. Book snapshots, job states and take choices are transactional. Paths are relative to a selected workspace. Studio uses new directories for each job or resumed attempt and indexes approved audio by book, chapter, stable clip ID, text, role, reference hash, model, renderer and attention. The loaded renderer and its fixed default decoding settings define the speech version. Pauses and mastering options stay outside that key. Failed replacements preserve the last valid take for the same text and voice. Editing the words or changing the voice makes the previous take historical until the matching settings are restored. Assembly validates PCM again. A stale file is never restored from a status count alone.

Use the original terminal workflow or Studio as the authority for a particular production pass. Existing CLI output can be rescanned. New Studio changes do not rewrite original command-line caches, reference pairs or masters. To roll back the application, stop it and retain the hidden Studio directory with your backup. Your original CLI remains usable.

## Music & SFX compatibility

Version 1.2 stores cue lists in the project revision, keyed by chapter. Existing books default to an empty list. No engine files or speech identities changed. The installer accepts Studio 1.0, 1.1 and the supplied voice-plan relocation patch. The original and moved CLI workflows remain independent of the Studio mix. For final audio with placed sounds use Studio Mastering. Older command-line exports do not read the Studio timeline.

Tests used temporary projects and synthesized tones to check placement timing, pitch-specific overlap, clipping at chapter boundaries, fades, loop offsets, preview slicing, muted cues, speech-only bypass, project restore, health checks and changing voice gaps without changing takes. The browser controller was exercised against the live local server with a simulated DOM. Real speakers, a desktop browser and CUDA generation still need a local listening check.

## Evidence from development

- Parsed the provided full Heirs plan. Tested all 3,492 clips across 22 chapters against a temporary legacy-format tree containing synthetic WAVs and 11 fixture voice pairs. Verified every default transition against the supplied pacing classifier and every endpoint in the nine scene cues. This validates indexing and alignment logic. Actual speech quality and PC performance are unmeasured here.
- Read the provided corrected EPUB through the new importer. The particular file yielded 24 text-bearing spine entries, illustrating why the existing tagged plan is preferable for this already produced book.
- Ran 24 Python tests using local files, synthetic tones and injected inference doubles. Coverage includes cache identity, changed references, corrupted PCM, missing or failed takes, alias equivalence, punctuation, fallback and ordering, batch interruption and continuation, Narrator A, edits, EPUB order, timing, clone and design workflows, API range reads, settings and queue safety, artwork, saved headings and FFmpeg exports.
- FFmpeg and FFprobe actually processed the fixtures. The suite decoded the M4B, verified marker count, order and timing, and exercised a two-track preview, a looped master, a single-play bed, dry export, MP3, WAV and cover metadata.
- The Node controller check ran the actual JavaScript against the running loopback FastAPI service with a small simulated document. It covered project import, queue, rejected take approval, clip activation and seeking, all screens and completed export. The canvas landscape was rendered separately for visual inspection.
- The supplied Playwright browser test remains for a PC with Chromium available. This environment lacked a working browser executable. No end-to-end browser layout, Windows launcher, WSL port forwarding, real CUDA model load, generated character audio, full-length final master or real-time listening check was performed here. Follow the runbook to validate those steps.

## Operational limits

Use one running Studio instance per production library. The queue holds the active CLI render locks and one Studio GPU lock per root. Separate unrelated roots on the same machine cannot coordinate through that lock. Jobs use cooperative stop points. Imported legacy audio depends on the source files remaining accessible. Studio streams raw PCM during mastering and supports RF64 for oversized WAV exports. Chapter listening copies still use standard WAV. Check free disk space before long renders and use shorter chapter groups for exceptionally long books. Track levels and automatic speech verification should always receive a listening pass.


## Inspected source inventory

| Module | Runtime | SHA-256 |
|---|---|---|
| `character_voice_auditions.py` | Reference | `3d0956a3cbee11f48b29abe3b6b5db5bd6fe3af1c27b4ca57d00de427996d020` |
| `em_teedee_c3po.py` | Reference | `8f6308a4a8e2e7b795474972e412d3a8c76faeb93235700ed30ea89529f9bec8` |
| `em_teedee_qwen_british.py` | Reference | `996d749fe0bcca642fcb6954f36f485ce70e7e81b8ca015f4e38354cdc943cb6` |
| `generate_chapter1.py` | Reference | `0f0060107374895e37b7d0855af8d33f9cff79cc489e23df2e743529c967ce3c` |
| `generate_chapter1_v2.py` | Reference | `0be1b0228964674ee935ed2ee8143616e2fd0a128cb31ede68050444327409ee` |
| `han_em_british.py` | Reference | `a5a84c1d0fb4d5e574b613c405aadb8a093f3076fb2325a64df3854983c6ef10` |
| `han_voice_test.py` | Reference | `8b39fdfaea8f2749c1383ff67edd8a700264e8672be5a9ac48b1059f454f02e7` |
| `heirs_batch.py` | Bundled | `db47918f4f1226ff52aa134290341600e3c87c62bab08b73ebb157dba27e4a8f` |
| `heirs_batch_review.py` | Reference | `58ee0c49c8d2f1b35c7614ce057cee4b21f3f69f4e3ec1b69ca5ab59b45de4e5` |
| `heirs_chapter1_v3.py` | Reference | `0f7f62757c1c03a568af84596f19185b11362694877459fcf78c0ca3fcc78424` |
| `heirs_chapter1_v3_1.py` | Reference | `7dcb7d8eda1d2e665bdca60c889192cea3b207718c4d9a259fd6046f4c2970c5` |
| `heirs_chapter1_v3_2.py` | Reference | `63a2f18753d3c2adda214daad738c2843f89ec35430a795282a77b253f1db8a8` |
| `heirs_chapter1_v3_3.py` | Reference | `8c493792aaef286ac5194b9de370a58189fa3ffba855b2fd14ef5036ac027323` |
| `heirs_chapters_2_3.py` | Reference | `a874a10151c1316b4ebdb7168f8de558650bb44815d70ecf161d5060e38ff1df` |
| `heirs_dialogue_spacing.py` | Reference | `c862cc4368a1068d1a3ed734fc9fd0887a76d1693f0d527c62ddb1a9b283094e` |
| `heirs_finish_5_10.py` | Bundled | `199f81a64fd8eca979523b88b287ba6feef2a3f8a8f38a0adc7850db28dbfc75` |
| `heirs_full_book.py` | Bundled | `29cbb236048b63419f97530eca77aefeef686d1af72da839770973e7beff213b` |
| `heirs_master_audiobook.py` | Bundled | `190fba4430a9af7db02fbf5b2ec638908c746168563a4511f599b018963dbe3a` |
| `heirs_nuanced_all.py` | Bundled | `c25c9760cb0c915bb90248aaa6b69913de319ebd59d0d6291e34edf681f92801` |
| `heirs_nuanced_spacing.py` | Reference | `b8be47b1366a554dc8e1b5f7da7b671518a801217c8e3625530d3c08f086de17` |
| `heirs_uniform_spacing.py` | Reference | `90f1838eb5b27156be80e40ee5b830a9ba677b8308dc938ae48f8687ac33f8ac` |
| `heirs_voice_reaudition.py` | Reference | `e0a2f21642e5820b7a43f624ac329d4d45a185559ea9789c3ce926b30c3c5ee3` |
| `heirs_voice_tests_round3.py` | Reference | `e4665a5d3250a728faae64f6edb2301d91712d24e6ed009afcfa5d8fd59592f2` |
| `narrator_five.py` | Reference | `fdfc091e394bcbd25a9f8913a06e1790258a6293aa702702c08f6a020b156872` |
| `narrator_only.py` | Reference | `e214a734c5e2d35eaa921555d65c5a323c557b5ea9db94dbe9573089537ab823` |
| `new_narrator.py` | Reference | `26432d1e3687000da548915b027eddc9e9deddd50be5f5b5d826d6ca2737dcad` |
| `organize_heirs_voices.py` | Reference | `4bf757ef1a986373f6b395010140a8a2bcfee548b4197b7cd37c1136671c2049` |
| `qwen_batch_benchmark.py` | Reference | `51c3d8cd3333387f3945ba0478a584c794119904a44af811c3d4d8f2ef277080` |
| `qwen_chapter1_check.py` | Reference | `e21fd74f9eaddd2f9402208a9a56b498a1ad89468fd5e23c4bb1e3de0891e113` |
| `qwen_chapter1_stability.py` | Reference | `829701efa2d2e5844e48521513065e4c54418454b715f4c9fd2429586a261ead` |
