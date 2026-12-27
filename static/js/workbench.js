/* Local workbench: no third-party scripts, credential storage or HTML interpolation. */
(() => {
    'use strict';
    const el = id => document.getElementById(id);
    const state = { key: '', project: null, decision: null, mapping: null, session: 0, busy: false };
    const names = { missing: 'Missing', evidence_supplied: 'Evidence supplied', under_review: 'Under review', reviewer_accepted: 'Reviewer accepted evidence', not_applicable: 'Not applicable' };
    function node(tag, text, className) {
        const value = document.createElement(tag);
        if (text !== undefined) value.textContent = String(text);
        if (className) value.className = className;
        return value;
    }
    function feedback(text, error = false) {
        el('feedback').textContent = text;
        el('feedback').className = error ? 'error' : '';
        el('feedback').hidden = !text;
    }
    async function api(path, body, blob = false) {
        const session = state.session;
        const response = await fetch(`/api${path}`, {
            method: body === undefined ? 'GET' : 'POST',
            headers: { 'X-API-Key': state.key, ...(body === undefined ? {} : { 'Content-Type': 'application/json' }) },
            body: body === undefined ? undefined : JSON.stringify(body), cache: 'no-store',
        });
        if (session !== state.session) throw new Error('Workspace session changed.');
        if (!response.ok) {
            let detail;
            try { detail = (await response.json()).detail; } catch { /* Generic fallback below. */ }
            if (response.status === 401) throw new Error('The workspace key was not accepted. Lock and reopen with the correct key.');
            if (Array.isArray(detail)) detail = detail.map(item => `${item.loc.slice(1).join('.')}: ${item.msg}`).join('; ');
            throw new Error(typeof detail === 'string' ? detail : `Request failed (${response.status}). Please try again.`);
        }
        return blob ? response.blob() : response.json();
    }
    async function perform(action) {
        if (state.busy) return;
        state.busy = true;
        document.querySelectorAll('button').forEach(button => { button.disabled = true; });
        feedback('');
        try { await action(); } catch (error) { feedback(error.message, true); }
        finally {
            state.busy = false;
            document.querySelectorAll('button').forEach(button => { button.disabled = false; });
        }
    }
    function formData(form) { return Object.fromEntries(new FormData(form)); }
    function onForm(id, action) {
        el(id).addEventListener('submit', event => {
            event.preventDefault();
            perform(() => action(event.target));
        });
    }
    async function refreshProjects() {
        const data = await api('/projects');
        const list = el('project-list');
        list.replaceChildren();
        if (!data.projects.length) list.append(node('p', 'No saved projects yet.', 'muted small'));
        data.projects.forEach(project => {
            const button = node('button', project.name, 'project-button');
            button.setAttribute('aria-current', String(state.project?.project.id === project.id));
            button.addEventListener('click', () => perform(() => openProject(project.id)));
            list.append(button);
        });
    }
    let collection;
    function clearResearch() {
        collection = null;
        el('research-browser').hidden = true;
        el('study-search').value = '';
        el('study-form').reset();
        for (const id of ['coverage', 'study-choice', 'study-item', 'study-detail', 'study-count', 'collection-name']) {
            el(id).replaceChildren();
        }
    }
    function describeStudy() {
        const record = collection.records.find(s => s.id === el('study-choice').value);
        const detail = el('study-detail');
        detail.replaceChildren();
        if (!record) return;
        detail.append(node('strong', record.title),
            node('p', [record.institution, record.site, record.year, record.method, record.access].join(' · ')),
            node('p', record.abstract || 'No abstract available.'));
        const link = node('a', record.url);
        link.href = record.url;
        link.target = '_blank';
        link.rel = 'noopener noreferrer';
        detail.append(link);
    }
    function filterStudies() {
        const terms = el('study-search').value.toLowerCase().trim().split(/\s+/);
        const matches = collection.records.filter(s => {
            const text = [s.title, s.abstract, s.topic, s.site, s.year, s.institution, s.method].join(' ').toLowerCase();
            return terms.every(term => text.includes(term));
        });
        el('study-count').textContent = matches.length + ' of ' + collection.records.length + ' records' +
            (state.project.items.length ? '' : ' · Create a review item to attach a study.');
        const groups = new Map();
        const list = el('study-choice');
        list.replaceChildren();
        for (const record of matches) {
            const key = JSON.stringify([record.site, record.topic, record.year, record.method]);
            groups.set(key, (groups.get(key) || 0) + 1);
            list.append(new Option(record.title, record.id));
        }
        const table = el('coverage');
        table.replaceChildren();
        for (const [key, count] of groups) {
            const row = node('tr');
            for (const value of [...JSON.parse(key), count]) row.append(node('td', value));
            table.append(row);
        }
        el('study-form').hidden = !matches.length;
        describeStudy();
    }
    el('load-studies').addEventListener('click', () => perform(async () => {
        clearResearch();
        collection = await api('/projects/research/catalogue');
        el('collection-name').textContent = (collection.synthetic ? 'Synthetic examples · ' : '') + collection.name;
        for (const item of state.project.items) el('study-item').append(new Option(item.title, item.id));
        el('research-browser').hidden = false;
        filterStudies();
    }));
    el('study-search').addEventListener('input', filterStudies);
    el('study-choice').addEventListener('change', describeStudy);
    onForm('study-form', async form => {
        const { item, ...data } = formData(form);
        const id = state.project.project.id;
        await api('/projects/' + id + '/items/' + item + '/research', { ...data, revision: collection.revision });
        await openProject(id);
        feedback('Research attached as background. The evidence decision is unchanged.');
    });
    async function openProject(id) {
        clearResearch();
        state.project = await api(`/projects/${id}`);
        state.decision = null;
        state.mapping = null;
        ['project-create', 'empty', 'item-create', 'decision-panel', 'mapping-panel'].forEach(id => { el(id).hidden = true; });
        el('project-detail').hidden = false;
        ['item-form', 'evidence-form', 'decision-form'].forEach(id => el(id).reset());
        renderProject();
        await refreshProjects();
    }
    function renderProject() {
        const { project, items, evidence, summary, events, members } = state.project;
        el('members').textContent = members.map(m => m.username + ' (' + m.access + ')').join(', ');
        el('membership-form').hidden = !members.some(m => m.username === state.user.username && m.access === 'owner');
        el('membership-form').reset();
        el('assign-owner').disabled = state.user.role !== 'admin';
        el('project-title').textContent = project.name;
        el('project-meta').textContent = `${project.jurisdiction} · ${project.product_version} · ${project.owner}`;
        el('project-use').textContent = project.intended_use;
        el('project-context').textContent = `Role: ${project.clinical_role} · Users: ${project.users} · Population: ${project.population}`;
        el('summary').replaceChildren();
        [[summary.total, 'Review items'], [summary.missing, 'Missing evidence'], [summary.under_review + summary.evidence_supplied, 'Awaiting review'], [summary.reviewer_accepted + summary.not_applicable, 'Decisions recorded']].forEach(([count, label]) => {
            const card = node('div', undefined, 'stat');
            card.append(node('strong', count), node('span', label));
            el('summary').append(card);
        });
        const inventory = new Map(evidence.map(record => [record.id, record]));
        el('matrix').replaceChildren();
        if (!items.length) {
            const row = node('tr'); const cell = node('td', 'No review items yet. Add a planning prompt or proposed source mapping.');
            cell.colSpan = 4; row.append(cell); el('matrix').append(row);
        }
        const plans = new Map(events.filter(e => e.action === 'research_plan').map(e => [e.after.item_id, e.after]));
        const launchers = new Map();
        researchDashboard(el('research-dashboard'), state.project, state.user,
            (item, cell, proposal) => launchers.get(item)(cell, proposal),
            (item, data) => perform(async () => {
                await api('/discovery/' + project.id + '/' + item + '/coverage', data);
                await openProject(project.id);
                feedback('Coverage assessment saved. The research dashboard now reflects the latest reviews.');
            }));
        const searches = new Map(events.filter(e => e.action === 'literature_search').map(e => [e.after.item_id, e.after]));
        items.forEach(item => {
            const row = node('tr');
            const description = node('td');
            description.append(node('strong', item.title), node('p', item.requested_evidence));
            if (item.source) {
                const source = item.source;
                description.append(node('p', `${(source.effective_mapping_status ?? source.mapping_status).replaceAll('_', ' ')} · ${source.document_status}`, 'muted'));
                description.append(node('p', `Source: ${source.currency.replaceAll('_', ' ')}`, 'muted'));
                const link = node('a', `${source.title} — ${source.locator}`);
                try {
                    const url = new URL(source.url);
                    if (['https:', 'http:'].includes(url.protocol)) {
                        link.href = url.href; link.target = '_blank'; link.rel = 'noopener noreferrer';
                    }
                } catch { /* Invalid links stay inert. */ }
                description.append(link, node('p', `Page ${source.page ?? 'not specified'} · “${source.excerpt}”`));
                if (source.mapping_review) description.append(node('p', `${source.mapping_review.reviewer}: ${source.mapping_review.applicability_note}`, 'muted'));
                const check = node('button', 'Check & review source', 'secondary');
                check.addEventListener('click', () => perform(() => showMapping(item)));
                description.append(check);
            } else description.append(node('p', 'Planning prompt · no verified regulatory source', 'muted'));
            const plan = plans.get(item.id);
            if (plan) {
                const reviews = events.filter(e => e.action === 'opportunity_review' && e.after.item_id === item.id);
                const revisions = events.filter(e => e.action === 'proposal_revision' && e.after.item_id === item.id);
                const current = new Map(revisions.map(e => [e.after.opportunity_id, e.after]));
                for (const proposal of current.values()) {
                    const assessments = events.filter(e => e.action === 'proposal_review' && e.after.item_id === item.id &&
                        e.after.opportunity_id === proposal.opportunity_id && e.after.version === proposal.version);
                    const changed = reviews.some(e => e.after.opportunity_id === proposal.opportunity_id &&
                        e.sequence > proposal.endorsement);
                    description.append(node('p', [proposal.sections.title, proposal.opportunity_id, 'v' + proposal.version,
                        changed ? 'Gap assessment changed' : proposal.submitted ? 'Submitted' : 'Draft',
                        assessments.length + ' proposal reviews'].join(' · ')));
                }
                const open = node('button', 'Inspect plan and proposals · ' + reviews.length + ' gap reviews', 'secondary');
                description.append(open);
                open.onclick = () => launchers.get(item.id)();
                launchers.set(item.id, (cellId, proposal) => {
                    const dialog = node('dialog', '', 'plan-dialog');
                    const close = node('button', 'Close plan', 'secondary');
                    const discard = () => !dialog.querySelector('[data-dirty]') || confirm('Discard unsaved proposal edits?');
                    close.onclick = () => { if (discard()) dialog.close(); };
                    dialog.oncancel = event => { if (!discard()) event.preventDefault(); };
                    dialog.onclose = () => {
                        dialog.remove();
                        if (dialog.dataset.changed && state.project?.project.id === project.id && !state.busy) {
                            perform(() => openProject(project.id));
                        }
                    };
                    dialog.append(close);
                    const eligible = ['expert', 'research_reviewer'].includes(state.user.role) && state.user.username !== plan.creator;
                    if (!eligible) dialog.append(node('p', 'Only another project expert or research reviewer can validate this plan.'));
                    renderPlan(dialog, plan, reviews, eligible ? async data => {
                        if (!discard()) throw new Error('Gap assessment cancelled. Your proposal edits are still open.');
                        await api('/discovery/' + project.id + '/' + item.id + '/validations', data);
                        dialog.close();
                        if (state.project?.project.id === project.id) await perform(async () => {
                            await openProject(project.id);
                            feedback('Assessment saved separately from the evidence decision.');
                        });
                    } : null, (cell, card, launch) => {
                        const path = '/discovery/' + project.id + '/' + item.id + '/proposals/' + cell.id;
                        openProposalAssistant(card, launch, api, path);
                    }, current);
                    description.append(dialog);
                    dialog.showModal();
                    if (cellId) {
                        const selected = [...dialog.querySelectorAll('.plan-cell')].find(c => c.dataset.cell === cellId);
                        if (selected) {
                            selected.open = true;
                            if (proposal) selected.querySelector('.open-proposal')?.click();
                            selected.querySelector('summary').focus();
                            selected.scrollIntoView({block:'start'});
                        }
                    }
                });
            }
            const search = searches.get(item.id);
            if (search) {
                const info = node('details');
                info.append(node('summary', 'Inspect literature search · ' + search.sample + ' sampled'),
                    node('p', [search.library, search.at, search.query, search.question].join(' · ')),
                    node('p', search.method || (search.embedding ? 'Retrieved passages · ' + search.embedding : search.abstracts + ' available abstracts. Limited sample only.')));
                if (search.method && search.gaps) renderComparison(info, search);
                if (search.focus) info.append(node('p', search.mentions + ' mention “' + search.focus + '”. Verify other terms and sources.'));
                for (const claim of search.claims) {
                    info.append(node('p', claim.text));
                    for (const c of claim.citations) info.append(node('p', c.id + ' · “' + c.quote + '”'));
                }
                for (const record of search.records) info.append(node('p', [record.locator || record.id, record.title, record.url, record.excluded ? 'Excluded' : ''].join(' · ')));
                const reviews = events.filter(e => e.action === 'literature_appraisal' && e.after.item_id === item.id);
                info.append(node('strong', reviews.length ? 'Research appraisals' : 'Research appraisal pending'));
                for (const review of reviews) info.append(node('p', [review.actor, review.at,
                    review.after.decision.replaceAll('_', ' '), review.after.rationale].join(' · ')));
                if (['expert', 'research_reviewer'].includes(state.user.role)) {
                    const form = node('form');
                    const choice = node('select');
                    choice.setAttribute('aria-label', 'Research appraisal');
                    choice.append(new Option('Broaden the search', 'broaden_search'), new Option('Worth investigating', 'investigate'),
                        new Option('Gap unsupported', 'unsupported'));
                    const reason = node('textarea');
                    reason.required = true; reason.minLength = 20; reason.maxLength = 2000;
                    reason.placeholder = 'Explain coverage limits, supporting studies and next searches.';
                    reason.setAttribute('aria-label', 'Appraisal rationale');
                    form.append(choice, reason, node('button', 'Record research appraisal'));
                    form.onsubmit = e => {
                        e.preventDefault();
                        perform(async () => {
                            await api('/discovery/' + project.id + '/' + item.id + '/appraisals',
                                { decision: choice.value, rationale: reason.value });
                            await openProject(project.id);
                            feedback('Appraisal saved separately from the evidence decision.');
                        });
                    };
                    info.append(form);
                }
                description.append(info);
            }
            for (const study of item.research) {
                const context = node('details');
                context.append(node('summary', (study.synthetic ? 'Synthetic background · ' : 'Research background · ') + study.title),
                    node('p', [study.collection, study.institution, study.site, study.year, study.access].join(' · ')),
                    node('p', study.url), node('p', study.rationale));
                description.append(context);
            }
            const refs = node('td');
            item.evidence_ids.forEach(id => refs.append(node('p', `${inventory.get(id)?.title ?? 'Unavailable'} · ${inventory.get(id)?.version ?? ''}`)));
            if (!item.evidence_ids.length) refs.append(node('span', 'No evidence linked', 'muted'));
            const status = node('td'); status.append(node('span', names[item.status], `badge ${item.status}`));
            if (item.reviewer) status.append(node('p', item.reviewer, 'muted'), node('p', item.rationale));
            const action = node('td'); const button = node('button', 'Review', 'secondary');
            button.setAttribute('aria-label', `Review ${item.title}`);
            button.addEventListener('click', () => showDecision(item)); action.append(button);
            row.append(description, refs, status, action); el('matrix').append(row);
        });
        el('evidence-list').replaceChildren();
        if (!evidence.length) el('evidence-list').append(node('p', 'No evidence references registered.', 'muted'));
        evidence.forEach(record => {
            const entry = node('div', undefined, 'evidence-entry');
            entry.append(node('strong', `${record.title} · ${record.version}`), node('p', record.reference), node('p', `${record.owner} — ${record.purpose}`, 'muted small'));
            el('evidence-list').append(entry);
        });
        el('event-list').replaceChildren();
        [...events].reverse().forEach(event => {
            const entry = node('li', `${event.action.replaceAll('_', ' ')} · ${event.actor}`);
            entry.append(node('small', `${new Date(event.at).toLocaleString()}${event.after?.title ? ` · ${event.after.title}` : ''}`));
            if (event.action === 'decision_recorded') entry.append(node('p', `${names[event.before.status]} → ${names[event.after.status]}: ${event.after.rationale}`));
            if (event.action === 'mapping_review_recorded') entry.append(node('p', `${event.after.source.mapping_review.decision}: ${event.after.source.mapping_review.rationale}`));
            el('event-list').append(entry);
        });
    }
    async function showMapping(item) {
        const check = await api(`/projects/${state.project.project.id}/items/${item.id}/source-check`);
        state.mapping = { item, version: check.item_version };
        el('mapping-title').textContent = `Source review: ${item.title}`;
        el('mapping-check').textContent = `Quote ${check.quote_matched ? 'matched on the selected page' : 'not verified'} · ${check.reason.replaceAll('_', ' ')}. ${check.approval_allowed ? 'An expert may record an applicability decision.' : 'Acceptance is blocked. Correct or re-register the source mapping and review the document first.'}`;
        el('mapping-form').reset();
        el('mapping-accept').disabled = !check.approval_allowed;
        el('mapping-panel').hidden = false;
        el('mapping-panel').scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
    function showDecision(item) {
        if (state.busy) return;
        state.decision = item;
        el('decision-title').textContent = `Review: ${item.title}`;
        const form = el('decision-form');
        form.elements.status.value = item.status;
        form.elements.reviewer.value = form.elements.reviewer.readOnly ? state.user.username : item.reviewer;
        form.elements.rationale.value = item.rationale;
        el('evidence-choices').replaceChildren();
        if (!state.project.evidence.length) el('evidence-choices').append(node('p', 'Register an evidence reference below before selecting evidence supplied, under review or reviewer accepted.', 'muted'));
        state.project.evidence.forEach(record => {
            const label = node('label', undefined, 'check'); const input = node('input');
            input.type = 'checkbox'; input.name = 'evidence_ids'; input.value = record.id;
            input.checked = item.evidence_ids.includes(record.id);
            label.append(input, node('span', `${record.title} · ${record.version}`)); el('evidence-choices').append(label);
        });
        el('decision-panel').hidden = false;
        el('decision-panel').scrollIntoView({ behavior: 'smooth', block: 'start' });
        form.elements.status.focus({ preventScroll: true });
    }
    onForm('account-form', async form => {
        const { action, username, role } = formData(form);
        const create = action === 'create';
        el('issued-key').textContent = '';
        const result = await api('/projects/accounts' + (create ? '' : '/' + action), create ? { username, role } : { username });
        el('issued-key').hidden = false;
        el('issued-key').textContent = result.key ? username + ' · Copy once and deliver privately: ' + result.key : username + ' disabled.';
        form.reset();
    });
    el('hide-key').onclick = () => { el('issued-key').textContent = ''; el('issued-key').hidden = true; };
    onForm('membership-form', async form => {
        const id = state.project.project.id;
        const data = formData(form);
        await api('/projects/' + id + '/members', data);
        if (data.access === 'owner') {
            location.reload();
            return;
        }
        await openProject(id);
        feedback('Project access updated.');
    });
    let queue;
    function displaySource() {
        const doc = queue.documents.find(d => d.doc_id === el('review-doc').value);
        const form = el('source-review-form');
        form.reset();
        form.hidden = !doc;
        el('preview-form').hidden = !doc;
        el('preview-form').reset();
        el('page-text').textContent = '';
        const info = el('review-context');
        info.replaceChildren();
        if (!doc) { info.textContent = 'No matching sources.'; return; }
        const publisher = node('a', doc.title);
        publisher.href = doc.url;
        publisher.target = '_blank';
        publisher.rel = 'noopener noreferrer';
        info.append(publisher, node('p', [doc.authority, doc.jurisdiction, doc.review_status, doc.status, doc.reported_status].join(' · ')),
            node('p', 'File integrity: ' + doc.integrity + ' · ' + (doc.supported_format ? 'Supported format' : 'Unsupported format')),
            node('p', 'SHA-256: ' + doc.sha256, 'small'), node('p', doc.licence_note));
        const brief = doc.pilot;
        form.elements.decision.querySelector('option[value=verified]').disabled = Boolean(brief?.hold);
        if (brief) {
            info.append(node('strong', 'Pilot 01 · ' + brief.lead + ' lead · ' + brief.second + ' second reader'),
                node('p', 'Start with PDF pages ' + brief.pages + ' of ' + brief.page_count + '. ' + brief.question));
            if (brief.number > 12) info.append(node('p', 'US reference only. Identify transferable methods and limits for Nigeria.', 'notice'));
            if (brief.hold) info.append(node('p', 'Verification on hold. ' + brief.hold, 'notice'));
            el('preview-form').elements.page.value = parseInt(brief.pages, 10);
        }
        form.elements.status.value = doc.status;
        form.elements.effective_date.value = doc.effective_date || '';
        for (const review of doc.history) info.append(node('p', [review.at, review.fields.reviewed_by, review.decision, review.status, review.rationale, review.rights].join(' · ')));
    }
    function filterQueue() {
        const query = el('review-search').value.trim().toLowerCase();
        const list = el('review-doc');
        list.replaceChildren();
        const pilot = el('review-batch').value === 'pilot';
        const docs = pilot ? queue.documents.filter(d => d.pilot).sort((a, b) => a.pilot.number - b.pilot.number) : queue.documents;
        for (const doc of docs) {
            const b = doc.pilot;
            const terms = [doc.doc_id, doc.title, doc.authority, doc.jurisdiction, doc.review_status, b?.lead, b?.second, b?.name];
            if (terms.join(' ').toLowerCase().includes(query)) {
                const label = b ? String(b.number).padStart(2, '0') + ' · ' + b.name + (b.hold ? ' · HOLD' : '') : doc.title;
                list.append(new Option(doc.review_status + ' · ' + label, doc.doc_id));
            }
        }
        el('review-count').textContent = list.length + ' of ' + docs.length + ' sources' +
            (pilot ? ' · ' + docs.filter(d => d.review_status === 'pending').length + ' pending · ' +
                docs.filter(d => d.pilot.hold).length + ' on hold' : '');
        displaySource();
    }
    async function loadQueue() {
        const initial = !queue;
        queue = await api('/source-reviews');
        if (initial) el('review-batch').value = queue.documents.some(d => d.pilot) ? 'pilot' : 'all';
        el('review-queue').hidden = false;
        filterQueue();
    }
    el('refresh-queue').onclick = () => perform(loadQueue);
    el('review-batch').onchange = filterQueue;
    el('review-search').oninput = filterQueue;
    el('review-doc').onchange = displaySource;
    onForm('preview-form', async form => {
        const doc = el('review-doc').value;
        el('page-text').textContent = '';
        const result = await api('/source-reviews/' + doc + '/page?revision=' + queue.revision + '&page=' + formData(form).page);
        if (el('review-doc').value === doc) el('page-text').textContent =
            'Page ' + result.page + ' of ' + result.pages + (result.truncated ? ' · truncated' : '') + '\n' + (result.text || 'No extractable text.');
    });
    onForm('source-review-form', async form => {
        const data = formData(form);
        data.revision = queue.revision;
        data.effective_date ||= null;
        for (const name of ['original_checked', 'currency_checked', 'reuse_confirmed']) data[name] = form.elements[name].checked;
        await api('/source-reviews/' + el('review-doc').value, data);
        el('review-queue').hidden = true;
        await loadQueue();
        el('source-select').replaceChildren(new Option('Planning prompt — no source', ''));
        for (const doc of queue.documents) el('source-select').append(new Option(doc.title + ' (' + doc.review_status + ')', doc.doc_id));
        if (state.project) await openProject(state.project.project.id);
        feedback('Source decision saved. Rebuild the index before using updated sources in Ask.');
    });
    onForm('unlock-form', async form => {
        state.key = el('access-key').value.trim(); state.session++;
        try {
            state.user = await api('/projects/me');
            el('signed-in').textContent = state.user.username + ' · ' + state.user.role;
            el('account-tools').hidden = state.user.role !== 'admin';
            el('expert-tools').hidden = state.user.role !== 'expert';
            for (const field of ['decision-form', 'mapping-form', 'study-form']) {
                const input = el(field).querySelector('[name=reviewer], [name=recorder]');
                input.readOnly = state.user.role !== 'admin';
                input.defaultValue = input.readOnly ? state.user.username : '';
                input.value = input.defaultValue;
            }
            await refreshProjects();
            const corpus = await api('/corpus');
            el('source-select').replaceChildren(new Option('Planning prompt — no source', ''));
            corpus.documents.forEach(source => el('source-select').append(new Option(`${source.title} (${source.review_status})`, source.doc_id)));
            el('access').hidden = true; el('workspace').hidden = false; el('lock').hidden = false;
            el('welcome').hidden = true;
            if (location.hash === '#new') startProject();
        } catch (error) { state.key = ''; throw error; }
        finally { form.reset(); }
    });
    el('lock').addEventListener('click', () => {
        clearResearch();
        state.user = null;
        queue = null;
        for (const id of ['review-count', 'page-text', 'issued-key', 'signed-in', 'members', 'review-context', 'review-doc', 'mapping-title', 'mapping-check']) el(id).replaceChildren();
        el('review-queue').hidden = true;
        el('account-tools').open = el('expert-tools').open = false;
        state.key = ''; state.project = null; state.decision = null; state.mapping = null; state.session++;
        ['research-dashboard', 'project-list', 'matrix', 'evidence-list', 'event-list', 'evidence-choices', 'summary'].forEach(id => el(id).replaceChildren());
        ['project-title', 'project-meta', 'project-use', 'project-context', 'decision-title'].forEach(id => { el(id).textContent = ''; });
        document.querySelectorAll('form').forEach(form => form.reset());
        ['workspace', 'project-detail', 'project-create', 'decision-panel', 'mapping-panel', 'lock'].forEach(id => { el(id).hidden = true; });
        el('welcome').hidden = false; el('access').hidden = false; el('empty').hidden = false; feedback('Workspace locked.');
    });
    el('new-project').addEventListener('click', startProject);
    function startProject() {
        el('project-create').hidden = false; el('project-detail').hidden = true; el('empty').hidden = true;
        el('project-form').elements.name.focus();
    }
    onForm('project-form', async form => {
        const data = formData(form); data.include_planning_prompts = form.elements.include_planning_prompts.checked;
        const project = await api('/projects', data); form.reset(); await openProject(project.id); feedback('Project saved. Start by registering evidence references.');
    });
    el('sample-project').addEventListener('click', () => perform(async () => {
        const project = await api('/projects', { name: 'Example Chest-AI Research', product_version: '0.1-synthetic', jurisdiction: 'Nigeria', owner: 'Example research team', intended_use: 'Fictional research-only system for studying image triage workflows. Not intended for clinical use.', clinical_role: 'Synthetic research demonstration', users: 'Research engineers and expert reviewers', population: 'Fictional adult study population; no patient data', include_planning_prompts: true });
        await openProject(project.id); feedback('Synthetic example created. All evidence starts missing.');
    }));
    el('show-item').addEventListener('click', () => { el('item-create').hidden = !el('item-create').hidden; });
    onForm('item-form', async form => {
        const data = formData(form);
        if (data.doc_id && (!data.locator.trim() || !data.excerpt.trim())) throw new Error('Provide a page/clause and short excerpt for the proposed source mapping.');
        await api(`/projects/${state.project.project.id}/items`, { title: data.title, requested_evidence: data.requested_evidence, source: data.doc_id ? { doc_id: data.doc_id, locator: data.locator, excerpt: data.excerpt, page: Number(data.page) } : null });
        await openProject(state.project.project.id); feedback('Review item saved. Source mappings remain unverified.');
    });
    onForm('evidence-form', async form => {
        await api(`/projects/${state.project.project.id}/evidence`, formData(form));
        await openProject(state.project.project.id); feedback('Evidence reference saved. Select Review to link it to an item.');
    });
    onForm('decision-form', async form => {
        const data = formData(form); data.evidence_ids = new FormData(form).getAll('evidence_ids');
        data.expected_version = state.decision.version;
        await api(`/projects/${state.project.project.id}/items/${state.decision.id}/decisions`, data);
        await openProject(state.project.project.id); feedback('Review decision saved with its rationale and history.');
    });
    el('cancel-decision').addEventListener('click', () => { el('decision-panel').hidden = true; state.decision = null; });
    onForm('mapping-form', async form => {
        await api(`/projects/${state.project.project.id}/items/${state.mapping.item.id}/mapping-reviews`, { ...formData(form), expected_version: state.mapping.version });
        await openProject(state.project.project.id); feedback('Source review recorded. Evidence acceptance remains a separate decision.');
    });
    el('cancel-mapping').addEventListener('click', () => { el('mapping-panel').hidden = true; state.mapping = null; });
    document.querySelectorAll('[data-export]').forEach(button => button.addEventListener('click', () => perform(async () => {
        const format = button.dataset.export;
        const blob = await api(`/projects/${state.project.project.id}/export?format=${format}`, undefined, true);
        const url = URL.createObjectURL(blob); const link = node('a');
        link.href = url; link.download = `medintel-${state.project.project.id}.${format}`;
        document.body.append(link); link.click(); link.remove(); setTimeout(() => URL.revokeObjectURL(url), 1000);
        feedback('Export prepared. Keep the review record with the project version it describes.');
    })));
})();
