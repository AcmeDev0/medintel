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
            headers: {'X-API-Key': key, ...(data instanceof FormData ? {} : {'Content-Type': 'application/json'})},
            body: data instanceof FormData ? data : data ? JSON.stringify(data) : undefined
        });
        const body = await response.json();
        if (!response.ok) throw new Error(typeof body.detail === 'string' ? body.detail : 'Check your keywords and access.');
        return body;
    }
    setupPilot(el, add, api);
    const geography = el('region-form'), areaFields = geography.elements;
    const areaGrid = el('region-grid'), areaList = el('region-papers'), areaStatus = el('region-status');
    let areasLoaded = false;
    async function coverage(offset = 0) {
        if (!key || geography.inert) return;
        geography.inert = true;
        areaStatus.textContent = 'Checking local papers…';
        areaGrid.replaceChildren();
        areaList.replaceChildren();
        const params = {domain: areaFields.domain.value, country: areaFields.country.value,
            methods: areaFields.methods.checked, keywords: areaFields.keywords.value.trim(), offset};
        try {
            const data = await api('discovery/regions', params);
            if (!areasLoaded) {
                for (const [id, name] of Object.entries(data.domains)) areaFields.domain.add(new Option(name, id));
                areasLoaded = true;
            }
            areaFields.country.length = 1;
            for (const [name, count] of Object.entries(data.countries)) {
                areaFields.country.add(new Option(name + ' · ' + count, name));
            }
            areaFields.country.value = params.country;
            areaStatus.textContent = data.matched + ' of ' + data.screened + ' papers match the country mention criteria. ' +
                data.broad_only + ' mention Africa or African without a recognized country.';
            const table = add(areaGrid, 'table', '');
            const header = add(add(table, 'thead', ''), 'tr', '');
            add(header, 'th', 'Subregion');
            const columns = Object.entries(data.domains).filter(([id]) => !params.domain || id === params.domain);
            for (const [id, name] of columns) add(header, 'th', name + ' (' + (data.totals[id] || 0) + ' screened)');
            const body = add(table, 'tbody', '');
            for (const [region, counts] of Object.entries(data.regions)) {
                const row = add(body, 'tr', '');
                add(row, 'th', region + ' Africa').scope = 'row';
                for (const [id] of columns) add(row, 'td', String(counts[id] || 0), counts[id] ? '' : 'sparse');
            }
            add(areaList, 'h3', (params.country || 'All listed countries') + ' · ' + data.selected + ' papers');
            if (params.country && params.keywords) {
                const plan = add(areaList, 'button', 'Prepare a local gap review', 'secondary');
                plan.onclick = () => {
                    if (!confirm('Start a new local map with this topic and country? This replaces unsaved criteria.')) return;
                    planner.reset();
                    planner.elements.keywords.value = params.keywords;
                    planner.elements.settings.value = params.country;
                    planner.elements.sample_only.checked = true;
                    planner.oninput();
                    el('map').open = true;
                    planner.elements.project_id.focus();
                };
                add(areaList, 'p', 'The map screens up to 25 topic matches across all domains, including papers without a country match.', 'muted small');
            }
            for (const paper of data.records) {
                const card = add(areaList, 'article', '');
                const link = add(card, 'a', paper.title);
                link.href = paper.url;
                link.target = '_blank';
                link.rel = 'noopener noreferrer';
                add(card, 'p', [paper.id, paper.year, data.domains[paper.domain]].join(' · '), 'muted small');
                add(card, 'p', Object.entries(paper.signals).map(([place, fields]) =>
                    place + ' (' + fields.join(', ') + ')').join(' · '));
            }
            for (const [label, start] of [['Previous', offset - 20], ['Next', offset + 20]]) {
                if (start >= 0 && start < data.selected) add(areaList, 'button', label, 'secondary').onclick = () => {
                    coverage(start);
                    areaStatus.scrollIntoView();
                };
            }
        } catch (err) { areaStatus.textContent = err.message; }
        finally { geography.inert = false; }
    }
    el('africa').ontoggle = () => { if (el('africa').open && !areasLoaded) coverage(); };
    geography.onsubmit = e => { e.preventDefault(); coverage(); };
    geography.oninput = () => {
        areaGrid.replaceChildren();
        areaList.replaceChildren();
        areaStatus.textContent = 'Check coverage to update the results.';
    };
    const sample = el('sample-search'), sampleResults = el('sample-results'), sampleStatus = el('sample-status');
    const sampleButton = sample.querySelector('button');
    let loadingSample = false;
    el('catalogue').ontoggle = async () => {
        if (!key || !el('catalogue').open || loadingSample || !sampleButton.disabled) return;
        loadingSample = true;
        sampleStatus.textContent = 'Checking the local index…';
        try {
            const {domains} = await api('discovery/catalogue');
            let count = 0, passages = 0;
            for (const d of domains) {
                count += d.papers;
                passages += d.passages;
                sample.elements.domain.append(new Option(d.name + ' · ' + d.papers + ' papers', d.domain));
            }
            el('sample-counts').textContent = count + ' papers · ' + passages.toLocaleString() + ' passages';
            sampleStatus.textContent = '';
            sampleButton.disabled = false;
        } catch (err) { sampleStatus.textContent = err.message; }
        finally { loadingSample = false; }
    };
    sample.onsubmit = async e => {
        e.preventDefault();
        if (loadingSample) return;
        loadingSample = sampleButton.disabled = true;
        sampleResults.replaceChildren();
        sampleStatus.textContent = 'Searching the local index…';
        try {
            const {hits} = await api('discovery/catalogue', Object.fromEntries(new FormData(sample)));
            sampleStatus.textContent = hits.length ? 'Ranked passages · Check each source before drawing conclusions.' :
                'No matches. Try another phrase or broaden the domain.';
            for (const hit of hits) {
                const card = add(sampleResults, 'article', '');
                const link = add(add(card, 'h3', ''), 'a', hit.title);
                link.href = hit.url;
                link.target = '_blank';
                link.rel = 'noopener noreferrer';
                add(card, 'p', [hit.id, hit.journal, hit.year, hit.section, 'Passage ' + hit.chunk].join(' · '), 'muted small');
                add(card, 'blockquote', hit.text);
                add(card, 'p', hit.rights + ' · Extracted excerpt', 'muted small');
                const prepare = add(card, 'button', 'Prepare project import', 'secondary');
                prepare.onclick = () => {
                    el('library-panel').open = true;
                    const f = el('pmc-import');
                    if (!project.value || project.disabled || el('index-tools').hidden || f.hidden) {
                        sampleStatus.textContent = 'Choose a project you own under Project full text, then return to this passage.';
                        project.focus();
                        return;
                    }
                    f.closest('details').open = true;
                    f.elements.pmcid.value = hit.id;
                    f.elements.from_sample.checked = true;
                    f.elements.allow_ai.checked = false;
                    f.elements.pmcid.focus();
                };
            }
        } catch (err) { sampleStatus.textContent = err.message; }
        finally { loadingSample = sampleButton.disabled = false; }
    };
    el('lock').onclick = () => location.reload();
    el('login').onsubmit = async e => {
        e.preventDefault();
        key = el('key').value.trim();
        el('key').value = '';
        el('login').querySelector('button').disabled = true;
        try {
            const result = await api('projects');
            for (const project of result.projects) {
                el('planner').elements.project_id.append(new Option(project.name, project.id));
                fields.project_id.append(new Option(project.name, project.id));
                el('pilot-project').append(new Option(project.name, project.id));
                el('full-project').append(new Option(project.name, project.id));
            }
            if (!result.projects.length) el('index-status').textContent = 'Create or join a project in Evidence Workbench first.';
            el('access').hidden = true;
            el('workspace').hidden = el('lock').hidden = false;
            message('');
            activateTool();
        } catch (err) { key = ''; message(err.message); }
        finally { el('login').querySelector('button').disabled = false; }
    };
    const project = el('full-project'), upload = el('import-paper'), status = el('index-status');
    const libraryPath = () => 'discovery/fulltext/' + project.value;
    async function libraryTask(action) {
        if (project.disabled || !project.value) return;
        project.disabled = true;
        el('index-tools').inert = true;
        status.textContent = 'Working…';
        try { await action(); }
        catch (err) { status.textContent = err.message; }
        finally { project.disabled = false; el('index-tools').inert = false; }
    }
    const comparison = el('compare-studies'), results = el('study-results');
    let canGrade = false;
    comparison.oninput = () => results.replaceChildren();
    async function runComparison(request) {
        const report = await api(libraryPath() + '/compare', request);
        results.replaceChildren();
        renderComparison(results, report, canGrade ? grade => libraryTask(async () => {
            await api(libraryPath() + '/grades', grade);
            await runComparison({...request, save: false});
            status.textContent = 'Grade recorded. Save a new snapshot to include it in a comparison.';
        }) : null);
        status.textContent = report.item_id ? 'Comparison saved in Evidence Workbench.' : 'Comparison ready.';
    }
    comparison.onsubmit = e => {
        e.preventDefault();
        const papers = [...comparison.querySelectorAll('input:checked')].map(input =>
            ({id: input.value, sha256: input.dataset.digest}));
        if (papers.length < 2 || papers.length > 8) {
            status.textContent = 'Select between 2 and 8 papers.';
            return;
        }
        const request = {question: comparison.elements.question.value.trim(), papers, save: e.submitter?.value === 'save'};
        libraryTask(() => runComparison(request));
    };
    function clearLibrary() {
        comparison.reset();
        results.replaceChildren();
        el('study-list').replaceChildren();
        upload.reset();
        el('ask-paper').reset();
        el('pmc-import').reset();
        el('papers').replaceChildren();
        el('passages').replaceChildren();
        status.textContent = '';
        el('index-tools').hidden = true;
    }
    upload.onreset = () => {
        upload.elements.previous.value = '';
        upload.elements.paper_id.readOnly = false;
        upload.querySelector('button').textContent = 'Index document';
    };
    async function refreshLibrary() {
        clearLibrary();
        const data = await api(libraryPath());
        el('index-tools').hidden = false;
        upload.hidden = el('pmc-import').hidden = !data.owner;
        status.textContent = data.documents.length + ' indexed documents';
        canGrade = data.can_grade;
        for (const doc of data.documents) {
            const label = add(el('study-list'), 'label', '', 'check');
            const select = add(label, 'input', '');
            select.type = 'checkbox';
            select.value = doc.id;
            select.dataset.digest = doc.sha256;
            label.append(doc.id + ' · ' + doc.title);
            const row = add(el('papers'), 'article', '');
            add(row, 'strong', doc.title);
            add(row, 'p', [doc.id, doc.chunks + ' passages', doc.allow_ai ? 'AI permitted' : 'Local only', doc.rights].join(' · '));
            if (!data.owner) continue;
            const replace = add(row, 'button', 'Replace version', 'secondary');
            replace.hidden = doc.format === 'JATS';
            replace.onclick = () => {
                upload.reset();
                for (const name of ['title', 'url', 'rights']) upload.elements[name].value = doc[name];
                upload.elements.previous.value = doc.sha256;
                upload.elements.paper_id.value = doc.id;
                upload.elements.paper_id.readOnly = true;
                upload.querySelector('button').textContent = 'Replace ' + doc.id;
                upload.scrollIntoView();
            };
            const withdraw = add(row, 'button', 'Withdraw', 'quiet');
            withdraw.onclick = () => {
                if (!confirm('Remove ' + doc.id + ' from search? Saved review records will remain.')) return;
                libraryTask(async () => {
                    await api(libraryPath() + '/withdraw', {id: doc.id, sha256: doc.sha256});
                    await refreshLibrary();
                });
            };
        }
    }
    project.onchange = () => { clearLibrary(); libraryTask(refreshLibrary); };
    async function importPaper(endpoint, data) {
        const task = await api(libraryPath() + endpoint, data);
        if (!task.job) return task;
        status.textContent = 'Queued for indexing. You can return to this library later.';
        for (let attempt = 0; attempt < 45; attempt++) {
            await new Promise(resolve => setTimeout(resolve, 6000));
            const job = await api(libraryPath() + '/imports/' + task.job);
            if (job.status === 'complete') return job.result;
            if (job.status === 'failed') throw new Error('Import failed. Check the file, permissions and current version.');
        }
        throw new Error('Processing continues. Reopen the project library later to check the index.');
    }
    el('pmc-import').onsubmit = e => {
        e.preventDefault();
        const f = e.target.elements;
        libraryTask(async () => {
            const result = await importPaper('/pmc', {pmcid: f.pmcid.value, from_sample: f.from_sample.checked, allow_ai: f.allow_ai.checked});
            await refreshLibrary();
            status.textContent = result.id + ' · ' + result.chunks + ' indexed passages';
        });
    };
    upload.onsubmit = e => {
        e.preventDefault();
        const data = new FormData(upload);
        libraryTask(async () => {
            const result = await importPaper('/documents', data);
            await refreshLibrary();
            status.textContent = result.id + (result.changed ? ' indexed' : ' already indexed') + ' · ' + result.chunks + ' passages' +
                (result.skipped_pages?.length ? ' · No extracted text on pages ' + result.skipped_pages.join(', ') : '');
        });
    };
    el('ask-paper').onsubmit = e => {
        e.preventDefault();
        const f = e.target.elements;
        const box = el('passages');
        box.replaceChildren();
        libraryTask(async () => {
            const result = await api(libraryPath() + '/ask', {query: f.query.value, save: f.save.checked, synthesize: f.synthesize.checked});
            status.textContent = result.state;
            if (result.item_id) add(box, 'a', 'Search saved · Open Evidence Workbench').href = '/workbench';
            for (const claim of result.claims) {
                add(box, 'p', claim.text);
                for (const c of claim.citations) add(box, 'blockquote', '“' + c.quote + '” · ' + c.id);
            }
            for (const hit of result.hits) {
                const row = add(box, 'article', '');
                const link = add(row, 'a', hit.title);
                link.href = hit.url; link.target = '_blank'; link.rel = 'noopener noreferrer';
                add(row, 'p', hit.locator + ' · ' + (hit.allow_ai ? 'AI permitted' : 'Local only'), 'muted small');
                add(row, 'p', hit.text);
                add(row, 'p', hit.rights, 'small muted');
            }
        });
    };
    const planner = el('planner'), planStatus = el('plan-status'), planResults = el('plan-results');
    function activateTool() {
        if (el('workspace').hidden) return;
        const target = location.hash.slice(1);
        if (!['map', 'library-panel', 'search', 'catalogue', 'africa', 'pilot'].includes(target)) return;
        if (target !== 'search') el(target).open = true;
        el(target).scrollIntoView();
    }
    window.addEventListener('hashchange', activateTool);
    document.querySelectorAll('.pathways a').forEach(link => {
        link.addEventListener('click', () => {
            if (link.hash && link.hash === location.hash) activateTool();
        });
    });
    el('example-map').onclick = () => {
        const sample = {keywords:'neonatal phototherapy', settings:'Nigeria|Nigerian, Ghana|Ghanaian',
            populations:'infants|newborns|neonates, mothers', outcome:'bilirubin'};
        if (Object.keys(sample).some(k => planner.elements[k].value) && !confirm('Replace the current study criteria?')) return;
        for (const [key, value] of Object.entries(sample)) planner.elements[key].value = value;
        planner.oninput();
        planner.elements.keywords.focus();
    };
    planner.oninput = () => {
        planResults.replaceChildren();
        planStatus.textContent = '';
    };
    planner.onsubmit = async e => {
        e.preventDefault();
        const request = Object.fromEntries(new FormData(planner));
        for (const name of ['settings', 'populations']) request[name] = request[name].split(',').map(s => s.trim());
        request.sample_only = planner.elements.sample_only.checked;
        planner.inert = true;
        planResults.replaceChildren();
        planStatus.textContent = request.sample_only ? 'Screening local papers…' : 'Searching PubMed, Europe PMC and ClinicalTrials.gov…';
        try {
            const plan = await api('discovery/plans', request);
            planStatus.textContent = 'Plan saved. Ask a different project reviewer to assess each opportunity.';
            add(planResults, 'a', 'Open Evidence Workbench').href = '/workbench';
            renderPlan(planResults, plan);
        } catch (err) { planStatus.textContent = err.message; }
        finally { planner.inert = false; }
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
            add(card, 'p', [r.id, r.pmcid, r.year, r.kind, r.site, r.license].filter(Boolean).join(' · '), 'muted small');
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
