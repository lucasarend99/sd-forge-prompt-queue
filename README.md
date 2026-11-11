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
