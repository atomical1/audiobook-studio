# Updating to Studio 1.2 from Studio 1.0 or 1.1

Pause any jobs and wait for them to stop, then stop Studio with Ctrl+C. Save the intact release ZIP in `~/audiobook-project/scripts/`. Run the following in Ubuntu.

```bash
cd ~/audiobook-project
python3 scripts/AudiobookStudio_1.2.zip && bash AudiobookStudio/start.sh
```

The installer backs up replaced app files and checks for local edits. Existing projects, audio and scripts remain in place. Refresh your browser with Ctrl+Shift+R. Open **Audio review → Place sound** or **Music & SFX**. The [sound editor guide](README.md#music--sfx) walks you through placing, auditioning and exporting a sound. Keep existing linked projects in place. An upgrade needs no reimport, new generation or dependency setup.

The updater accepts the previously supplied move_voice_plan.py change to store.py. The old migration helper can decline a later undo because Studio itself was updated. Do not force the earlier store.py back over 1.2. Keep the updated version together with your project backup.

# First run on your PC

1. In Ubuntu, run `cd ~/audiobook-project && explorer.exe .`. For a fresh install, extract only the AudiobookStudio folder from the ZIP into that folder. The app should be at `~/audiobook-project/AudiobookStudio/start.sh`. Leave your existing scripts, `.venv`, voices, full voice plan, music and output folders in place.
2. In Ubuntu run

   ```bash
   cd ~/audiobook-project/AudiobookStudio
   bash setup.sh
   bash start.sh
   ```

   Leave the terminal open. The launcher tries to open your Windows browser. You can also go to **http://127.0.0.1:8765**. For later launches, only the last command is needed from this directory. If the application is on a Windows drive, `Start Studio.cmd` is an additional shortcut after setup.

3. Choose **Import existing project** on the Library screen. This queues a scan. Wait for **complete** in Generation. Use **Overview** to check the verified counts and **Settings** to see the scan report. Your supplied v1 plan had 22 chapters, 3,492 clips and 11 roles. A revised plan can have different totals. If a large number of lines unexpectedly appear missing, check the plan, voice pairs, renderer and job log before generating anything.
4. Open **Voice Studio** and listen to Narrator, Han and Em Teedee. Confirm the other cast entries are ready. Open **Audio review** for Chapter 14 and search for `106-01`. Check the spoken override and play the saved take. For Chapter 1, look for the Narrator A scan message if that alternate source was used.
5. Choose **Overview → Clear**, check Chapter 10 and click **Assemble**. This reads accepted speech. It never calls Qwen. When the job completes, open **Audio review**, choose Chapter 10, enter `3:56` and click **Jump**. The clip ID follows the timing of the selected assembly. Check the earlier Tenel Ka issue by ear. The old timestamp can shift with pacing edits.
6. In **Mastering**, add the normal and action tracks. Choose them in their respective menus. The linked project defaults to the nine Heirs cues. For a smooth first listen, use a short preview around the alarm near the end of Chapter 2 and another in Chapter 11. Check that the voices stay clear and the ducking sounds natural. Set both music menus to **None** for speech alone.
7. Choose **Whole book** and **M4B**. If the verified announcement cache was found, keep announcements selected and set the chapter gap to 0.5 seconds. The pause after each spoken title is also 0.5 seconds. Save the finished file from **Mastering → Export history**.

## Optional real GPU check

Use **Voice Studio → Test clone** with a fresh short line. For a batch test, create a separate project from `examples/Night_Crossing.json`, map its three roles to library voices and choose both chapters. Run **Generation → Benchmark**. It exercises 1, 2, 4 and 8 on the available lines. For an actual full batch of eight, select a longer chapter and use **Benchmark** on the linked book. Benchmark samples are separate from accepted takes. Run **Generate selected** on the small sample project. Pause at a work boundary, resume, and listen to accepted and rejected takes. Retry a single clip and confirm its neighbors remain selected. Keep the main book untouched during this check.

## Restart and recovery

Use **Pause** or **Cancel** from Generation and wait for the state change before closing Ubuntu. Resume interrupted jobs in Job history. If the plan changed, launch a new missing-only run. Use **Settings → Revision history** to restore an earlier version of the editable book. Choose older takes in Audio review. Back up the entire project including the hidden `.audiobook-studio` folder while Studio and the CLI renderer are stopped.

