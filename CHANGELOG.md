# Audiobook Studio changelog

## [2.0.0]

### Changes

- Open Audiobook Studio from Start on Windows 11 x64. The installer bundles Python and the audio tools.
- Import a manuscript, select chapters, monitor jobs, and open the production editor from the new workspace.
- Set the workspace theme and default Qwen batch size in **Settings**. Restore removed projects from **Settings → Trash**.
- Resume interrupted jobs, review missing takes, and export long books with automatic RF64 support for large WAV files.
- Install the optional CUDA runtime and local Qwen and Whisper models from **Settings → System & GPU**.

### Install

Download `Audiobook-Studio-2.0.0-windows-x64.exe` from the release assets. Run it under your Windows account, then open **Audiobook Studio** from Start. The default library is `%USERPROFILE%\audiobook-project`.

Editing and mastering work on the CPU. For voice generation, use a compatible NVIDIA GPU and open **Settings → System & GPU** to install the runtime and models. The first download requires several gigabytes.

### Upgrade

Finish or pause jobs, close Studio, and back up the whole library, including the hidden `.audiobook-studio` folder, scripts, voices, and output. Run the installer under the same Windows account. Keep your model directory in place.

For a Studio 1.2 migration, copy the full library to a separate Windows folder. Set the Windows user environment variable `STUDIO_ROOT` to the copy before starting the app. Check the selected takes and play a sample export before resuming production.
