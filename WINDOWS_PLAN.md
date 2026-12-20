# Audiobook Studio for Windows

The first release targets one author, Windows 11 x64 and one local NVIDIA GPU. The desktop application should open from Start, keep books on disk, and support the full path from a manuscript to an M4B without WSL.

## Implementation order

1. Protect the library. Preserve compatible Studio 1.2 recording keys and relative paths, guard explicit take choices, and test recovery from a previous worker. Use a copy of the library for migration testing.
2. Port the backend. Replace Unix file locks and memory queries, support UTF-8 and native paths, and keep CPU-only editing and mastering available without GPU dependencies.
3. Build a Tauri 2 window. Start a private Python service on an assigned loopback port, show startup errors, and coordinate shutdown with the worker. Bundle the app separately from the large, independently installed model assets.
4. Build the React, TypeScript and Vite workspace. Connect library, import, chapter selection and jobs to the existing API. Retain the complete editor, including audio, pacing, voices and mastering, during incremental migration.
5. Integrate and test. Exercise the browser workflow, run regression tests, and provide a Windows build and smoke checks. Before client rollout, compare voice generation, transcription, throughput, recovery, take selection and final export on the client's RTX 5090 with a backup of the existing project.

## Release criteria

A clean Windows install must use private dependencies and launch without a terminal. Closing and reopening must preserve edits, recordings and job history. A missing chosen take must block mastering. Updates must leave user projects and local models intact. Validate offline generation on the target GPU and sign the installer before general distribution. Future work includes migrating remaining editor screens to React, evaluating persistent GPU model residency against measured performance, and supporting other platforms.
