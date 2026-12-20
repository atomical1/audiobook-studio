# Audiobook Studio changelog

## [2.1.0]

### Changes

- Set the workspace theme and default Qwen batch size in **Settings → General**. The editor and workspace share these preferences.
- Move a project to Trash from the Library and restore it in **Settings → Trash**. Recordings, exports and project history stay on disk.
- Find hardware and voice setup in **Settings → System & GPU**. Use **Book settings** for individual book metadata and revision history.

### Install

Run `Audiobook-Studio-2.1.0-windows-x64.exe` under your Windows account and open **Audiobook Studio** from Start.

### Upgrade

Pause or finish jobs, close Studio and back up your library. Install over the existing copy using the same account. Keep your project and model folders in place.

## [2.0.0]

### Changes

- Open Audiobook Studio from Start on Windows 11 x64. The installer bundles Python and the audio tools.
- Import a manuscript, select chapters, monitor jobs, and open the production editor from the new workspace.
- Resume interrupted jobs, review missing takes, and export long books with automatic RF64 support for large WAV files.
- Install the optional CUDA runtime and local Qwen and Whisper models from **System**.

### Install

Download `Audiobook-Studio-2.0.0-windows-x64.exe` from the release assets. Run it under your Windows account, then open **Audiobook Studio** from Start. The default library is `%USERPROFILE%\audiobook-project`.

Editing and mastering work on the CPU. For voice generation, use a compatible NVIDIA GPU and open **System** to install the runtime and models. The first download requires several gigabytes.

### Upgrade

Finish or pause jobs, close Studio, and back up the whole library, including the hidden `.audiobook-studio` folder, scripts, voices, and output. Run the installer under the same Windows account. Keep your model directory in place.

For a Studio 1.2 migration, copy the full library to a separate Windows folder. Set the Windows user environment variable `STUDIO_ROOT` to the copy before starting the app. Check the selected takes and play a sample export before resuming production.
