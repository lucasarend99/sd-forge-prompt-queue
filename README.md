# sd-forge-prompt-queue

A small extension for Stable Diffusion WebUI Forge that runs a list of prompts through txt2img
one after another, and can name the saved images after a tag in the prompt.

## Features

### Prompt queue
Adds a 📥 button to the txt2img tools row (next to 📋 🗑️ 🖌️). Pick a queue JSON file and every
prompt is generated in order through the real **Generate** button, so Batch count, Hires. fix,
sampler, size, etc. are all respected (Batch count 4 = each prompt 4x).

- JSON format: `{"version":1,"prompts":[{"name":"...","prompt":"...","orientation":"standing"}]}`
  (a plain array of strings also works).
- Optional `orientation`: `"standing"` (taller than wide) or `"lying"` (wider than tall). If the current
  size does not match, the ⇅ swap button is clicked to fix it. Missing/unknown values or a missing
  button are skipped.
- Optional `name`: used as the file name prefix (see below).
- While running, the button shows progress (`3/20`); click it to stop (interrupts the current generation).
- If a run is aborted, picking the same file again offers to continue where it stopped (progress is kept
  in the browser for 24 hours).
- Keep the browser tab open. Closing/reloading it drops the queue.
- Only the prompt text is replaced; the negative prompt field is left as is
  (`<NegativePrompt:...>` markers are handled by
  the sd-forge-prompt-blacklist extension, if you use it).

### File name prefix: `<fileName:...>`
Put a `<fileName:Name>` tag anywhere in the positive prompt and the saved images are prefixed with it:

```
<fileName:Ahri>, 1girl, smile      ->  Ahri-00012-1234567890.png
```

- The tag is removed from the prompt before generation, so it never reaches the model and does not
  appear in the image metadata.
- Works with or without the queue. In the queue, an item with a `name` and no tag gets
  `<fileName:name>` added automatically.
- Without a tag, file names are unchanged.
- The tag name is case-insensitive. If several tags are present, the last one wins. An empty tag is
  removed and ignored. Only the positive prompt is read.
- Characters that are invalid in file names (`\ / : * ? " < > |`) are removed and the value is
  limited to 80 characters.
- With Batch count > 1, every image gets the same prefix; the usual number/seed part of the name keeps
  them apart.

### Forge Couple regions: `<couple:...>`
Requires the [sd-forge-couple](https://github.com/Haoming02/sd-forge-couple) extension. Put a
`<couple:...>` tag in the positive prompt and Forge Couple runs in **Advanced** mode with that region
table for this generation, without touching the Forge Couple panel:

```
<fileName:Vaelith>, <couple:0,1,0,1,0.5 | 0.35,0.65,0,1,1 | 0,0.42,0.3,1,1.3 | 0.58,1,0.3,1,1.3>, masterpiece, 1girl, 2boys
1boy, orc, standing
1girl, elf, kneeling
1boy, ezreal, kneeling
```

- Each region is `x1,x2,y1,y2,w`, the same columns as the Advanced table, and regions are
  separated by `|`. The first region is usually the global one (`0,1,0,1,0.5`).
- The prompt must have **one line per region** (4 regions = 4 lines). Put the tag inside one of the
  lines, typically the first one, so it does not create an extra line. If the counts differ, a
  warning is printed in the console and Forge Couple refuses to run (as it does from the UI).
- The tag sets: Enable ✅, Compatibility ✅ (Couple off during Hires. fix), Region Assignment
  `Advanced`, separator `\n`, and the mapping. Everything else (Common Prompt syntax, etc.) comes from
  the panel.
- **The Forge Couple panel follows the tag (txt2img).** While you type or paste the prompt (and on
  every queue item), and again when you click **Generate**, the panel is set to match: Enable ✅,
  Compatibility ✅, `Advanced`, and the region table. The table is only rewritten when it differs from
  the tag, so a table edited by hand goes back to the tag's values. Half-typed or malformed tags are
  ignored. The panel does not need to be open. This is only visual: the generation uses the tag
  even if the panel was not updated.
- Removing the tag does **not** turn Forge Couple off; the panel stays as it was.
- Forge Couple also writes the mapping to the image metadata, so **Send to txt2img** / PNG Info
  restores the table.
- Without the tag, Forge Couple works as set in its panel. If several tags are present, the last one
  wins. A malformed tag (not 5 numbers, values outside 0–1, `x2 < x1`) is ignored with a console
  message, and the panel settings apply.
- The tag is removed before generation, together with `<fileName:...>`, so it never reaches the model,
  the LoRA parser or the metadata. Leftover commas are cleaned per line, so prompt lines are kept.
- Works in the queue too: just include the tag in the item's `prompt`.
- Not meant for Forge Couple's img2img **Tile** mode.

### Size sync
Keeps Width/Height of txt2img and img2img (including the inpaint sub-tab) in sync in both directions.

## Install
Copy or symlink this folder into `stable-diffusion-webui-forge/extensions/`.

After updating the extension, use **Settings → Apply settings → Reload UI** (or "Apply and restart UI"),
then refresh the browser page (F5) so the JavaScript is reloaded. If the file name prefix does not
show up, restart the WebUI.

## Running in the background (Chrome)
You can switch to other tabs/windows while the queue runs, but Chrome's **Memory Saver** may freeze or
discard the inactive WebUI tab, which stops the queue. Exempt the WebUI address:

1. Open `chrome://settings/performance`.
2. Under **Always keep these sites active**, click **Add** and enter the WebUI address, e.g. `127.0.0.1`
   (or `localhost`, depending on how you open it).

While the queue runs the extension also plays an inaudible tone and falls back to timers for
`requestAnimationFrame`, so the tab keeps working in the background. If a run still stalls, call
`promptQueueDump()` in the browser console to get the full timestamped log.
