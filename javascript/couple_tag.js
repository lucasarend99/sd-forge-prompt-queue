// Couple tag UI sync: when the txt2img prompt has a <couple:x1,x2,y1,y2,w | ...> tag,
// mirror it in the Forge Couple panel (Enable, Compatibility, Advanced, region table).
// The server-side script (prompt_queue_filename.py) already applies the tag to the
// generation by itself; this only keeps the panel showing the same settings.
// Runs while typing/pasting (debounced, also covers the queue) and on Generate.
(function () {
    const TAB = 'txt2img';
    const ROOT_ID = 'forge_couple_t2i';
    const DEBOUNCE_MS = 400;
    const TAG_RE = /<\s*couple\s*:([^>]*)>/gi;

    const log = (...args) => console.log('[prompt-queue couple]', ...args);

    /** Last <couple:...> value in the prompt, or null. */
    function findTag(prompt) {
        const matches = [...prompt.matchAll(TAG_RE)];
        return matches.length ? matches[matches.length - 1][1].trim() : null;
    }

    /** Same rules as parse_couple() in the Python script. Returns null if invalid. */
    function parse(value) {
        const regions = [];
        for (const raw of value.split('|')) {
            const chunk = raw.trim();
            if (!chunk) continue;
            const numbers = chunk.split(',').filter((v) => v.trim()).map(Number);
            if (numbers.length !== 5 || numbers.some((n) => Number.isNaN(n))) return null;
            const [x1, x2, y1, y2] = numbers;
            if (![x1, x2, y1, y2].every((v) => v >= 0 && v <= 1)) return null;
            if (x2 < x1 || y2 < y1) return null;
            regions.push(numbers);
        }
        return regions.length ? regions : null;
    }

    /** Gradio 4 label (checkbox/radio) inside the Couple panel by its visible text. */
    function labelInput(root, text, type) {
        for (const label of root.querySelectorAll('label')) {
            const input = label.querySelector(`input[type=${type}]`);
            if (input && label.textContent.trim() === text) return input;
        }
        return null;
    }

    function check(input) {
        if (input && !input.checked) input.click();
    }

    /** Current Advanced table as [[x1,x2,y1,y2,w], ...] (numbers rounded like the UI). */
    function currentTable(root) {
        const rows = root.querySelectorAll('.fc_mapping tbody tr');
        return [...rows].map((tr) => [...tr.querySelectorAll('td')].slice(0, 5).map((td) => Number(td.textContent)));
    }

    const sameTable = (a, b) =>
        a.length === b.length && a.every((row, r) => row.length === 5 && row.every((v, c) => Math.abs(v - b[r][c]) < 0.005));

    function apply() {
        const textarea = gradioApp().querySelector(`#${TAB}_prompt textarea`);
        const root = gradioApp().getElementById(ROOT_ID);
        if (!textarea || !root) return;

        const value = findTag(textarea.value);
        if (value === null) return; // no tag: leave the panel as the user set it
        const mapping = parse(value);
        if (!mapping) return; // half-typed or malformed tag: ignore

        check(labelInput(root, 'Enable', 'checkbox'));
        check(labelInput(root, 'Compatibility', 'checkbox'));
        check(labelInput(root, 'Advanced', 'radio'));

        if (sameTable(currentTable(root), mapping)) return;
        const paste = root.querySelector('.fc_paste_field textarea');
        if (!paste) {
            log('Forge Couple paste field not found, table not updated');
            return;
        }
        // Same path as "Send to txt2img": the Couple backend loads the JSON into its
        // mapping and then ForgeCouple.onPaste() redraws the table and the preview.
        paste.value = JSON.stringify(mapping);
        updateInput(paste);
        log(`table set to ${mapping.length} regions`);
    }

    function install() {
        const textarea = gradioApp().querySelector(`#${TAB}_prompt textarea`);
        const generate = gradioApp().getElementById(`${TAB}_generate`);
        if (!textarea || !gradioApp().getElementById(ROOT_ID)) {
            log('prompt or Forge Couple panel not found, UI sync disabled');
            return;
        }

        let timer = null;
        textarea.addEventListener('input', () => {
            clearTimeout(timer);
            timer = setTimeout(apply, DEBOUNCE_MS);
        });

        // Capture phase: runs before Gradio's own click handler (also for Ctrl+Enter,
        // which clicks the button). The table is only rewritten if it differs from the tag.
        if (generate) generate.addEventListener('click', apply, true);
    }

    onUiLoaded(install);
})();
