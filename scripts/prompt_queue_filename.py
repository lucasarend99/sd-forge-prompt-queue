"""Prefix saved image names with the value of a <fileName:...> tag in the prompt.

`<fileName:Ahri>, 1girl` saves as `Ahri-<normal name>.png`. The tag is stripped
from the prompt before generation, so it never reaches the model or the
image metadata.
"""
import os
import re

import modules.scripts as scripts
from modules import script_callbacks

TAG_RE = re.compile(r"<\s*fileName\s*:([^>]*)>", re.IGNORECASE)
INVALID_RE = re.compile(r'[\\/:*?"<>|\x00-\x1f]')
MAX_LEN = 80
ATTR = "_pq_filename"
# Sequence number Forge puts at the start of the name ("00000-<seed>.png").
SEQ_RE = re.compile(r"^(\d+)(?=[-.])")


def sanitize(value: str) -> str:
    value = INVALID_RE.sub("", value).strip().strip(".")
    return value[:MAX_LEN].strip()


def tidy(text: str) -> str:
    """Remove leftovers (double commas/spaces) after cutting the tag out."""
    text = re.sub(r"\s*,(\s*,)+", ",", text)
    text = re.sub(r"^\s*,\s*", "", text)
    text = re.sub(r"\s*,\s*$", "", text)
    return re.sub(r"[ \t]{2,}", " ", text).strip()


def extract(text):
    """Return (text without tags, last tag value or None)."""
    if not isinstance(text, str) or not TAG_RE.search(text):
        return text, None
    values = TAG_RE.findall(text)
    return tidy(TAG_RE.sub("", text)), sanitize(values[-1])


class PromptQueueFilename(scripts.Script):
    def title(self):
        return "Prompt Queue filename tag"

    def show(self, is_img2img):
        return scripts.AlwaysVisible

    def process(self, p, *args):
        found = None
        p.prompt, value = extract(p.prompt)
        found = value if value is not None else found

        if getattr(p, "all_prompts", None):
            cleaned = []
            for text in p.all_prompts:
                text, value = extract(text)
                found = value if value is not None else found
                cleaned.append(text)
            p.all_prompts = cleaned

        if isinstance(getattr(p, "hr_prompt", None), str):
            p.hr_prompt = extract(p.hr_prompt)[0]
        if getattr(p, "all_hr_prompts", None):
            p.all_hr_prompts = [extract(t)[0] for t in p.all_hr_prompts]

        if found is not None:
            setattr(p, ATTR, found)


def on_before_image_saved(params):
    prefix = getattr(params.p, ATTR, None)
    if not prefix or not params.filename:
        return
    folder, name = os.path.split(params.filename)
    # Grids (txt2img-grids / img2img-grids) keep their original names.
    parts = os.path.normpath(folder).replace("\\", "/").lower().split("/")
    if any(part.endswith("-grids") or part == "grids" for part in parts) or name.lower().startswith("grid-"):
        return
    if name.startswith(prefix + "-"):
        return

    match = SEQ_RE.match(name)
    if not match:
        params.filename = os.path.join(folder, f"{prefix}-{name}")
        return

    # Forge counted the sequence ignoring prefixed files, so it is always 0.
    # Recount using only files that carry this prefix.
    width = len(match.group(1))
    rest = name[match.end():]
    number = next_number(folder, prefix)
    for _ in range(500):
        candidate = os.path.join(folder, f"{prefix}-{number:0{width}}{rest}")
        if not os.path.exists(candidate):
            break
        number += 1
    params.filename = candidate


def next_number(folder, prefix):
    """Highest sequence number among '<prefix>-NNNNN...' files, plus one."""
    start = prefix + "-"
    highest = -1
    try:
        entries = os.listdir(folder)
    except OSError:
        return 0
    for entry in entries:
        if not entry.startswith(start):
            continue
        match = SEQ_RE.match(entry[len(start):])
        if match:
            highest = max(highest, int(match.group(1)))
    return highest + 1


script_callbacks.on_before_image_saved(on_before_image_saved)
