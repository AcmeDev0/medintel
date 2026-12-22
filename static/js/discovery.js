(() => {
    'use strict';
    const el = id => document.getElementById(id);
    const form = el('search'), fields = form.elements, out = el('results');
    let key = '';
    function add(parent, tag, value, css) {
        const child = document.createElement(tag);
        child.textContent = value;
        if (css) child.className = css;
        parent.append(child);
        return child;
    }
    function message(text) {
        el('feedback').hidden = !text;
        el('feedback').textContent = text;
    }
    async function api(path, data) {
        const response = await fetch('/api/' + path, {
            method: data ? 'POST' : 'GET', cache: 'no-store',
            headers: {'X-API-Key': key, 'Content-Type': 'application/json'},
            body: data ? JSON.stringify(data) : undefined
        });
        const body = await response.json();
        if (!response.ok) throw new Error(typeof body.detail === 'string' ? body.detail : 'Check your keywords and access.');
        return body;
    }
    el('lock').onclick = () => location.reload();
    el('login').onsubmit = async e => {
        e.preventDefault();
        key = el('key').value.trim();
        el('key').value = '';
        el('login').querySelector('button').disabled = true;
        try {
            const result = await api('projects');
            for (const project of result.projects) fields.project_id.append(new Option(project.name, project.id));
            el('access').hidden = true;
            el('workspace').hidden = el('lock').hidden = false;
            message('');
        } catch (err) { key = ''; message(err.message); }
        finally { el('login').querySelector('button').disabled = false; }
    };
    const remote = el('notice').textContent;
    fields.library.onchange = () => {
        const local = fields.library.value === 'local';
        fields.synthesize.disabled = local || fields.library.value === 'trials';
        fields.synthesize.checked = false;
        el('notice').textContent = local ? 'Search stays within the local collection. Selecting a project saves this search as a new review item.' :
            fields.library.value === 'trials' ? 'ClinicalTrials.gov receives your keywords. This search checks registration titles only. A registered study may have no results. Selecting a project creates a review item.' : remote;
    };
    function exportReferences(records) {
        const clean = value => String(value).replace(/[\r\n]+/g, ' ').trim();
        const lines = [];
        for (const r of records) {
            lines.push('TY  - GEN', 'TI  - ' + clean(r.title), 'UR  - ' + clean(r.url), 'ID  - ' + clean(r.id));
            if (r.doi) lines.push('DO  - ' + clean(r.doi));
            if (/^\d{4}$/.test(r.year)) lines.push('PY  - ' + r.year);
            if (r.authors) lines.push('N1  - ' + clean(r.authors));
            lines.push('ER  - ', '');
        }
        const url = URL.createObjectURL(new Blob([lines.join('\r\n')], {type: 'application/x-research-info-systems'}));
        const a = document.createElement('a');
        a.href = url;
        a.download = 'medintel-references.ris';
        a.click();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
    }
    function render(result, keywords) {
        out.hidden = false;
        add(out, 'p', result.library + ' · ' + result.at, 'eyebrow');
        add(out, 'h2', 'Coverage in this search');
        const stats = add(out, 'div', '', 'stats');
        for (const [count, label] of [[result.total,'Library matches'], [result.sample,'Records counted'],
            [result.abstracts,'With abstract text'], [result.focus ? result.mentions : '—','Focus mentions']]) {
            const stat = add(stats, 'div', '', 'stat');
            add(stat, 'strong', count);
            add(stat, 'span', label);
        }
        add(out, 'p', 'Search: ' + result.query + ' · Up to 25 results before exclusions. Counts describe this sample only. Check each match for relevance.', 'muted');
        if (result.sample) add(out, 'p', Object.entries(result.years).map(([y,n]) => y + ' (' + n + ')').join(' · '), 'small');
        if (result.focus) add(out, 'p', result.mentions + ' of ' + result.sample + ' sampled records mention “' + result.focus +
            '”. Missing abstracts, different terminology and search ranking can hide relevant studies. Check synonyms and other libraries before proposing a gap.', 'notice');
        if (result.item_id) add(out, 'a', 'Review item saved · Open Evidence Workbench').href = '/workbench';
        if (result.state !== 'off') {
            add(out, 'h2', 'Abstract comparison');
            add(out, 'p', result.state);
            for (const claim of result.claims) {
                add(out, 'strong', claim.text);
                for (const ref of claim.citations) add(out, 'blockquote', '“' + ref.quote + '” · ' + ref.id);
            }
        }
        if (result.sample && !result.synthetic) {
            const download = add(out, 'button', 'Export references for Zotero (.ris)', 'secondary');
            download.onclick = () => exportReferences(result.records.filter(r => !r.excluded));
        }
        add(out, 'h2', 'Study records');
        if (!result.records.length) add(out, 'p', 'No matching records returned. Try fewer keywords.');
        for (const r of result.records) {
            const card = add(out, 'article', '');
            add(card, 'p', [r.id, r.year, r.kind, r.site, r.license].filter(Boolean).join(' · '), 'muted small');
            const link = add(add(card, 'h3', ''), 'a', r.title);
            link.href = r.url;
            link.target = '_blank';
            link.rel = 'noopener noreferrer';
            add(card, 'p', r.authors, 'small');
            if (r.mentions) add(card, 'span', 'Focus phrase found', 'pill');
            add(card, 'p', r.excluded ? 'Correction or retraction flag · excluded from screening.' :
                (r.excerpt ? r.excerpt + '…' : 'Metadata only · open the original to check details.'));
        }
        const ieee = add(out, 'a', 'Continue this keyword search on IEEE Xplore ↗');
        ieee.href = 'https://ieeexplore.ieee.org/search/searchresult.jsp?queryText=' + encodeURIComponent(keywords);
        ieee.target = '_blank'; ieee.rel = 'noopener noreferrer';
        out.scrollIntoView();
    }
    form.onsubmit = async e => {
        e.preventDefault();
        const request = Object.fromEntries(new FormData(form));
        request.synthesize = fields.synthesize.checked;
        out.replaceChildren(); out.hidden = true;
        form.querySelector('button').disabled = true;
        message('Searching the selected library…');
        try {
            const result = await api('discovery/search', request);
            message('');
            render(result, request.keywords);
        } catch (err) { message(err.message); }
        finally { form.querySelector('button').disabled = false; }
    };
})();
