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
    async function openProject(id) {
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
        const { project, items, evidence, summary, events } = state.project;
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
        form.elements.reviewer.value = item.reviewer;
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
    onForm('unlock-form', async form => {
        state.key = el('access-key').value.trim(); state.session++;
        try {
            await refreshProjects();
            const corpus = await api('/corpus');
            el('source-select').replaceChildren(new Option('Planning prompt — no source', ''));
            corpus.documents.forEach(source => el('source-select').append(new Option(`${source.title} (${source.review_status})`, source.doc_id)));
            el('access').hidden = true; el('workspace').hidden = false; el('lock').hidden = false;
        } catch (error) { state.key = ''; throw error; }
        finally { form.reset(); }
    });
    el('lock').addEventListener('click', () => {
        state.key = ''; state.project = null; state.decision = null; state.mapping = null; state.session++;
        ['project-list', 'matrix', 'evidence-list', 'event-list', 'evidence-choices', 'summary'].forEach(id => el(id).replaceChildren());
        ['project-title', 'project-meta', 'project-use', 'project-context', 'decision-title'].forEach(id => { el(id).textContent = ''; });
        document.querySelectorAll('form').forEach(form => form.reset());
        ['workspace', 'project-detail', 'project-create', 'decision-panel', 'mapping-panel', 'lock'].forEach(id => { el(id).hidden = true; });
        el('access').hidden = false; el('empty').hidden = false; feedback('Workspace locked.');
    });
    el('new-project').addEventListener('click', () => {
        el('project-create').hidden = false; el('project-detail').hidden = true; el('empty').hidden = true;
        el('project-form').elements.name.focus();
    });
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
