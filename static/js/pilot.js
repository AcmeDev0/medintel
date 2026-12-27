'use strict';

function setupPilot(el, add, api) {
    const project = el('pilot-project'), track = el('pilot-track'), domain = el('pilot-domain');
    const panel = el('pilot-board'), status = el('pilot-status'), refresh = el('pilot-refresh');
    const controls = [project, track, domain, refresh];
    const path = () => 'pilot/' + encodeURIComponent(project.value);
    const percent = n => n == null ? 'Pending' : (100 * n).toFixed(1) + '%';
    const pretty = s => s.replaceAll('_', ' ');
    const button = (parent, label, action) => {
        const b = add(parent, 'button', label, 'secondary');
        b.type = 'button';
        b.onclick = action;
        return b;
    };
    function field(form, name, label, options, min = 5, max = 500) {
        const input = add(add(form, 'label', label), options ? 'select' : 'textarea', '');
        input.name = name;
        input.required = true;
        if (options) {
            input.add(new Option('Choose', ''));
            for (const option of options) input.add(new Option(pretty(option), option));
        } else {
            input.minLength = min;
            input.maxLength = max;
        }
        return input;
    }
    function metrics(data) {
        const summary = data.summary, n = summary.nigeria;
        add(panel, 'h3', 'Nigeria · Phototherapy screening');
        add(panel, 'p', ['evaluated', 'availability', 'incidental', 'other_location_or_source', 'pending']
            .map(k => (n[k] || 0) + ' ' + pretty(k)).join(' · '));
        add(panel, 'p', 'Five candidate papers mention Nigeria and match phototherapy. Review actual recruitment or data collection, then distinguish evaluation from equipment availability or a passing mention. Sparse counts cannot establish a research gap.', 'muted small');
        const wrap = add(panel, 'div', '');
        wrap.style.overflowX = 'auto';
        const table = add(wrap, 'table', '');
        const header = add(table, 'tr', '');
        for (const title of ['Queue', 'Pending', 'Agreed', 'Disputed', 'Adjudicated', 'Unresolved', 'Agreement']) add(header, 'th', title);
        for (const [name, row] of Object.entries(summary.tracks)) {
            const tr = add(table, 'tr', '');
            add(tr, 'th', pretty(name));
            for (const col of ['pending', 'agreed', 'disputed', 'adjudicated', 'unresolved']) add(tr, 'td', String(row[col] || 0));
            const agreement = summary.agreement[name];
            add(tr, 'td', percent(agreement.agreement) + ' (' + agreement.pairs + ' pairs)');
        }
        const details = add(panel, 'details', '');
        add(details, 'summary', 'Retrieval and country screening metrics');
        for (const [arm, score] of Object.entries(summary.comparison)) {
            add(details, 'p', arm + ' · ' + score.questions + ' fully reviewed questions · Precision@5 ' +
                percent(score.precision_at_5) + ' · Success@5 ' + percent(score.success_at_5));
            add(details, 'p', score.controls_scored + ' of 10 out-of-period questions assessed separately · ' +
                score.controls_with_positive + ' with a positive rating to investigate.', 'muted small');
        }
        add(details, 'p', 'Methods mentions · Precision ' + percent(summary.site_precision) +
            ' · Recall ' + percent(summary.site_recall) + ' · Balanced review sample only');
        for (const [name, counts] of Object.entries(summary.agreement)) {
            const labels = Object.entries(counts.decisions).map(([label, count]) => pretty(label) + ' ' + count);
            if (labels.length) add(details, 'p', name + ' · ' + labels.join(' · '));
        }
        add(details, 'p', 'Only resolved cases are scored. Agreement compares the first two decisions, including uncertain ratings. Country results describe the sampled pairs only.');
        button(details, 'Download summary', () => {
            const url = URL.createObjectURL(new Blob([JSON.stringify({packet:data.packet, summary}, null, 2)], {type:'application/json'}));
            const link = document.createElement('a');
            link.href = url;
            link.download = 'pilot-summary.json';
            link.click();
            setTimeout(() => URL.revokeObjectURL(url), 1000);
        });
    }
    function register(data) {
        add(panel, 'h3', 'Lock your screening criteria before reviewing');
        add(panel, 'p', 'Describe your eligibility rules independently. These answers are fixed for this project and packet. Do not include personal or patient data.');
        const f = add(panel, 'form', '', 'grid-form');
        field(f, 'population', 'Eligible newborn population');
        field(f, 'intervention', 'Phototherapy intervention or device');
        field(f, 'location', 'Evidence of a Nigerian study site');
        field(f, 'outcomes', 'Outcomes and exclusions');
        add(f, 'button', 'Lock criteria');
        f.onsubmit = e => {
            e.preventDefault();
            if (confirm('Lock your independent criteria for this evaluation?')) load('', 1, 'criteria', {packet:data.packet, ...Object.fromEntries(new FormData(f))});
        };
    }
    function detail(data, selected, start) {
        const d = data.detail;
        const card = add(panel, 'article', '');
        add(card, 'h3', track.value === 'site' ? 'Were participants recruited or data collected in ' + d.prompt + '?' : d.prompt);
        const link = add(card, 'a', d.paper.title);
        link.href = d.paper.url;
        link.target = '_blank';
        link.rel = 'noopener noreferrer';
        add(card, 'p', [d.paper.id, d.paper.doi, d.paper.year].join(' · '), 'small');
        add(card, 'p', d.rights + ' · Extracted text', 'muted small');
        if (d.contents.length) {
            const sections = add(add(card, 'label', 'Jump to a section'), 'select', '');
            sections.add(new Option('Choose a section', ''));
            for (const item of d.contents) sections.add(new Option(item.section + ' · ' + item.start, String(item.start)));
            sections.onchange = () => { if (sections.value) load(selected, Number(sections.value)); };
        }
        for (const p of d.passages) {
            add(card, 'strong', p.section + ' · Passage ' + p.chunk + ' of ' + d.chunks);
            add(card, 'blockquote', p.text);
        }
        if (track.value === 'site') {
            if (start > 1) button(card, 'Previous passages', () => load(selected, Math.max(1, start - 4)));
            if (start + 4 <= d.chunks) button(card, 'Next passages', () => load(selected, start + 4));
        }
        if (d.decisions) {
            for (const r of d.decisions) add(card, 'p', [pretty(r.label), r.scope, 'Passage ' + r.chunk, r.quote, r.rationale].filter(Boolean).join(' · '));
        }
        if (!d.can_rate) {
            add(card, 'p', d.label ? 'Resolved · ' + pretty(d.label) : 'Read-only. Independent review may still be needed.');
            return;
        }
        add(card, 'h3', d.adjudicate ? 'Independent adjudication' : 'Independent assessment');
        add(card, 'p', 'Open the original and check the population, setting and qualifiers. Use uncertain if there is insufficient evidence. Copy an exact excerpt from the selected passage. Navigating away clears the draft.');
        const f = add(card, 'form', '', 'grid-form');
        field(f, 'label', track.value === 'site' ? 'Country role · site requires direct recruitment or data collection' :
            track.value === 'citation' ? 'Does this passage support the draft claim?' : 'Does this passage directly address the question?', data.labels);
        if (d.scope_required) field(f, 'scope', 'Phototherapy in this paper', ['evaluated','availability','incidental','uncertain']);
        const chunk = field(f, 'chunk', 'Passage', d.passages.map(p => String(p.chunk)));
        chunk.value = String(d.passages[0].chunk);
        field(f, 'quote', 'Exact excerpt · 10–300 characters', null, 10, 300);
        field(f, 'rationale', 'Reason and source location · 20–1,500 characters', null, 20, 1500);
        add(f, 'button', d.adjudicate ? 'Record adjudication' : 'Record decision');
        f.onsubmit = e => {
            e.preventDefault();
            if (!confirm('Submit this permanent decision?')) return;
            load('', 1, 'ratings', {packet:data.packet, case_id:selected, adjudicate:d.adjudicate,
                ...Object.fromEntries(new FormData(f)), chunk:Number(chunk.value)});
        };
    }
    async function load(selected = '', start = 1, endpoint = '', payload) {
        if (!project.value) {
            panel.replaceChildren();
            status.textContent = 'Choose a project first.';
            return;
        }
        if (project.disabled) return;
        controls.forEach(c => c.disabled = true);
        panel.inert = true;
        status.textContent = 'Loading evaluation…';
        let saved = false;
        try {
            if (endpoint) { await api(path() + '/' + endpoint, payload); saved = true; }
            panel.replaceChildren();
            const params = new URLSearchParams({track:track.value, domain:domain.value, case_id:selected, start});
            const data = await api(path() + '?' + params);
            status.textContent = (saved ? 'Saved. ' : '') + (data.reviewer ? 'Reviewer access' : 'Read-only · ask a project expert or research reviewer to assess cases.');
            if (data.reviewer && !data.registered) return register(data);
            metrics(data);
            const picker = add(add(panel, 'label', 'Cases · ' + data.queue.length), 'select', '');
            picker.add(new Option('Select a case', ''));
            for (const [i, c] of data.queue.entries()) picker.add(new Option(
                [i + 1, c.first_case ? 'Nigeria pilot' : '', c.domain, c.status, c.mine ? 'rated' : ''].filter(Boolean).join(' · '), c.id));
            picker.value = selected;
            picker.onchange = () => load(picker.value);
            if (data.detail) {
                detail(data, selected, start);
                picker.scrollIntoView({block:'start'});
            }
        } catch (err) {
            status.textContent = (saved ? 'Saved. Refresh failed. ' : '') + err.message;
            status.scrollIntoView();
        } finally { controls.forEach(c => c.disabled = false); panel.inert = false; }
    }
    project.onchange = track.onchange = domain.onchange = refresh.onclick = () => load();
}
