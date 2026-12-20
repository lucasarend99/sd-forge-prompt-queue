"""Prefix saved image names with the value of a <fileName:...> tag in the prompt.

`<fileName:Ahri>, 1girl` saves as `Ahri-<normal name>.png`. The tag is stripped
from the prompt before generation, so it never reaches the model or the
image metadata.

`<couple:x1,x2,y1,y2,w | ...>` turns on Forge Couple (Advanced mode) for this
generation with the given region table, overriding the Forge Couple UI.
"""
import os
import re

import modules.scripts as scripts
from modules import script_callbacks

TAG_RE = re.compile(r"<\s*fileName\s*:([^>]*)>", re.IGNORECASE)
COUPLE_RE = re.compile(r"<\s*couple\s*:([^>]*)>", re.IGNORECASE)
COUPLE_TITLE = "Forge Couple"
# Positions inside Forge Couple's script args (lib_couple/ui.py, couple_ui()).
FC_ENABLE, FC_DISABLE_HR, FC_MODE, FC_SEPARATOR, FC_MAPPING = 0, 1, 2, 3, 7
INVALID_RE = re.compile(r'[\\/:*?"<>|\x00-\x1f]')
MAX_LEN = 80
ATTR = "_pq_filename"
# Sequence number Forge puts at the start of the name ("00000-<seed>.png").
SEQ_RE = re.compile(r"^(\d+)(?=[-.])")


def sanitize(value: str) -> str:
    value = INVALID_RE.sub("", value).strip().strip(".")
    return value[:MAX_LEN].strip()


def tidy(text: str) -> str:
    """Remove leftovers (double commas/spaces) after cutting the tag out.

    Works line by line so multi-line prompts (Forge Couple regions) keep their lines.
    """
    return "\n".join(tidy_line(line) for line in text.split("\n"))


def tidy_line(text: str) -> str:
    text = re.sub(r"[ \t]*,([ \t]*,)+", ",", text)
    text = re.sub(r"^\s*,\s*", "", text)
    text = re.sub(r"\s*,\s*$", "", text)
    return re.sub(r"[ \t]{2,}", " ", text).strip()


def extract(text, regex=TAG_RE, clean=sanitize):
    """Return (text without tags, last tag value or None)."""
    if not isinstance(text, str) or not regex.search(text):
        return text, None
    values = regex.findall(text)
    return tidy(regex.sub("", text)), clean(values[-1])


def extract_all(text):
    """Strip both tags. Return (text, fileName value, couple value)."""
    text, name = extract(text)
    text, couple = extract(text, COUPLE_RE, str.strip)
    return text, name, couple


def parse_couple(value: str):
    """'0,1,0,1,0.5 | 0.35,0.65,0,1,1' -> [[0.0, 1.0, 0.0, 1.0, 0.5], ...]."""
    regions = []
    for chunk in value.split("|"):
        chunk = chunk.strip()
        if not chunk:
            continue
        numbers = [float(v) for v in chunk.split(",") if v.strip()]
        if len(numbers) != 5:
            raise ValueError(f"region '{chunk}' needs 5 numbers (x1,x2,y1,y2,w), got {len(numbers)}")
        x1, x2, y1, y2, w = numbers
        if not all(0.0 <= v <= 1.0 for v in (x1, x2, y1, y2)):
            raise ValueError(f"region '{chunk}': x1/x2/y1/y2 must be between 0 and 1")
        if x2 < x1 or y2 < y1:
            raise ValueError(f"region '{chunk}': x2/y2 must be larger than x1/y1")
        regions.append(numbers)
    if not regions:
        raise ValueError("no regions")
    return regions


def apply_couple(p, value: str, prompt: str):
    """Rewrite Forge Couple's script args so it runs in Advanced mode with this table."""
    try:
        mapping = parse_couple(value)
    except ValueError as e:
        print(f"[Prompt Queue] <couple:...> ignored: {e}")
        return

    runner = getattr(p, "scripts", None)
    couple = next((s for s in getattr(runner, "alwayson_scripts", []) if s.title() == COUPLE_TITLE), None)
    if couple is None or p.script_args is None:
        print("[Prompt Queue] <couple:...> ignored: Forge Couple extension not found")
        return

    lines = prompt.count("\n") + 1 if isinstance(prompt, str) else 0
    if lines != len(mapping):
        print(f"[Prompt Queue] <couple:...> has {len(mapping)} regions but the prompt has {lines} lines "
              "- Forge Couple will refuse to run")

    args = list(p.script_args)
    start = couple.args_from
    args[start + FC_ENABLE] = True
    args[start + FC_DISABLE_HR] = True
    args[start + FC_MODE] = "Advanced"
    args[start + FC_SEPARATOR] = "\\n"
    args[start + FC_MAPPING] = mapping
    p.script_args = tuple(args) if isinstance(p.script_args, tuple) else args


class PromptQueueFilename(scripts.Script):
    def title(self):
        return "Prompt Queue filename tag"

    def show(self, is_img2img):
        return scripts.AlwaysVisible

    def process(self, p, *args):
        found = None
        couple = None
        p.prompt, value, couple_value = extract_all(p.prompt)
        found = value if value is not None else found
        couple = couple_value if couple_value is not None else couple

        if getattr(p, "all_prompts", None):
            cleaned = []
            for text in p.all_prompts:
                text, value, couple_value = extract_all(text)
                found = value if value is not None else found
                couple = couple_value if couple_value is not None else couple
                cleaned.append(text)
            p.all_prompts = cleaned

        if isinstance(getattr(p, "hr_prompt", None), str):
            p.hr_prompt = extract_all(p.hr_prompt)[0]
        if getattr(p, "all_hr_prompts", None):
            p.all_hr_prompts = [extract_all(t)[0] for t in p.all_hr_prompts]

        if found is not None:
            setattr(p, ATTR, found)

        # Forge Couple reads its args later (after_extra_networks_activate /
        # process_before_every_sampling), and every hook re-slices p.script_args.
        if couple:
            prompt = p.all_prompts[0] if getattr(p, "all_prompts", None) else p.prompt
            apply_couple(p, couple, prompt)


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
