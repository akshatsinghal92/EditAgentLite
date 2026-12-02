# Stage D demo: `removal_0249_3`

Open `demo.html` in any browser and step through it with the arrow keys or the buttons. It is a single self-contained file (images embedded), so it works offline and can be shown full-screen in a presentation. `Ctrl/Cmd+P` prints all steps on one page.

Rebuild: `python3 scripts/make_demo.py` (another repaired task: `--task lighting_0177_3`). Every value on the page is read from `outputs/final_artifacts/calls.jsonl`, `conditions_test_v2.csv` and `final_ratings_consensus.csv`.

**Image resolution.** The full-resolution images are in `final_outputs.tgz` on the shared drive, which could not be reached when this was built. The page therefore uses ~400 px panels cropped from the frozen `fig_case_gallery.png` (by `scripts/make_report_figures.py`). To switch to full resolution, extract the tarball at the repo root, run `python3 scripts/c1_preflight.py --download` for the source images, and rerun `make_demo.py`. It picks up the full-resolution files automatically.

## Narration (about one minute)

1. **The task.** "Remove the human figure present near the animals." We have a budget of at most two editing actions.
2. **First edit.** BAGEL removes the person in 50.7 s. One-shot would stop here. Raters: the change is done, but the scene isn't preserved and the image isn't usable.
3. **Qwen diagnosis.** Qwen3-VL-4B-Thinking labels it `artifact`: "blurring and smoothing in the background and dirt path". It asks BAGEL for a repair, with a rewritten instruction to keep the cows, background, path and trees unchanged.
4. **Targeted repair.** BAGEL runs again from the original image with the new instruction (49.3 s). The second-sample baseline uses the same seed with the original instruction, so the rewritten instruction is the only difference.
5. **Final pick.** Qwen's compare picks the repair: "B removes human with no artifacts; A has ground spots." Raters agree it is more usable (usability 0 → 1).
6. **The honest reading.** The loop did what it was designed to do, but the task is still a failure. No rater found the scene preserved, because BAGEL regenerates the whole frame. EditAgentLite spent 177.6 s here against 50.7 s for one-shot. Across the 30 test tasks, no repair turned a failure into a success (0/11). This is the best case the loop produced; don't present it as "repair helped".

If you would rather show a failure of the judge, `lighting_0177_3` is the case where Qwen flagged a successful lighting edit and the repair made it worse.
