'use strict';

window.addEventListener('beforeunload', event => {
    if (!document.querySelector('.proposal-editor [data-dirty]')) return;
    event.preventDefault();
    event.returnValue = true;
});

async function openProposalAssistant(card, launch, api, path) {
    const labels = {
        title: 'Title', problem: 'Problem and justification', question: 'Research question',
        objectives: 'Objectives', hypothesis: 'Hypothesis or exploratory aim (optional)',
        design: 'Study design', sampling: 'Sampling and sample size rationale',
        instruments: 'Data collection instruments', analysis: 'Analysis plan',
        ethics: 'Ethics, consent and data protection', timeline: 'Timeline and milestones',
        budget: 'Budget, currency and assumptions'
    };
    function add(parent, tag, value, cls) {
        const el = document.createElement(tag);
        el.textContent = value;
        if (cls) el.className = cls;
        parent.append(el);
        return el;
    }
    const root = document.createElement('section');
    root.className = 'proposal-editor';
    launch.after(root);
    launch.hidden = true;
    const status = add(root, 'p', 'Loading proposal…', 'notice');
    status.role = 'status';
    const panel = add(root, 'div', '');
    function reference(paper) {
        return [paper.authors, paper.year, paper.title, paper.id, paper.doi, paper.url, paper.license].filter(Boolean).join(' · ');
    }
    function documentText(state, v) {
        const refs = v.references;
        const lines = [v.sections.title, 'Research proposal · v' + v.version + (v.submitted ? ' · Submitted' : ' · Draft'),
            v.actor + ' · ' + v.at, 'Source plan ' + v.item_id + ' · ' + v.opportunity_id + ' · ' + state.searched,
            'Screening criteria ' + JSON.stringify(state.query),
            'A proposal review does not grant ethical or institutional approval. Verify each interpretation against the original paper.'];
        for (const [key, name] of Object.entries(labels)) {
            if (key !== 'title' && v.sections[key]) lines.push(name + '\n' + v.sections[key]);
            if (key === 'problem') {
                lines.push('Supporting literature');
                refs.forEach((r, i) => lines.push('[' + (i + 1) + '] ' + (r.note || 'Interpretation pending') +
                    (r.signal ? '\nAbstract excerpt — “' + r.signal + '”' : '')));
            }
        }
        lines.push('References');
        refs.forEach((r, i) => lines.push('[' + (i + 1) + '] ' + reference(r)));
        lines.push('Gap endorsements');
        for (const vote of v.validations) lines.push([vote.actor, vote.at, vote.reference, vote.rationale].join(' · '));
        for (const review of state.reviews.filter(r => r.version === v.version)) {
            lines.push(['Proposal review', review.actor, review.at, review.decision, review.rationale].join(' · '));
        }
        return lines.join('\n\n');
    }
    async function refresh(message) {
        const state = await api(path);
        panel.replaceChildren();
        const latest = state.versions.at(-1);
        status.textContent = message || 'Edit the draft and verify citations before submission. Save before closing the plan.';
        add(panel, 'h3', 'Proposal assistant');
        for (const version of [...state.versions].reverse()) {
            const detail = add(panel, 'details', '');
            const decisions = state.reviews.filter(r => r.version === version.version);
            const summary = ['Version ' + version.version, version.submitted ? 'Submitted' : 'Draft',
                decisions.length + ' reviews', version.actor, version.at];
            if (version.endorsement !== state.endorsement) summary.push('Gap assessment changed');
            add(detail, 'summary', summary.join(' · '));
            const text = documentText(state, version);
            const download = add(detail, 'button', 'Download proposal (.txt)', 'secondary');
            download.onclick = () => {
                const a = document.createElement('a');
                a.href = URL.createObjectURL(new Blob([text], {type:'text/plain;charset=utf-8'}));
                a.download = 'medintel-' + version.opportunity_id + '-v' + version.version + '.txt';
                a.click();
                setTimeout(() => URL.revokeObjectURL(a.href), 1000);
            };
            add(detail, 'pre', text);
        }
        if (!state.endorsement) {
            add(panel, 'p', 'Editing and review paused until all current gap assessments endorse investigation.');
            return;
        }
        if (latest) {
            for (const review of state.reviews.filter(r => r.version === latest.version)) {
                add(panel, 'p', [review.actor, review.decision, review.at, review.rationale].join(' · '));
            }
        }
        async function save(endpoint, data, success) {
            panel.inert = true;
            try {
                await api(endpoint, data);
                const dialog = root.closest('dialog');
                if (dialog) dialog.dataset.changed = 'true';
                await refresh(success);
            } catch (error) { status.textContent = error.message; }
            finally { panel.inert = false; status.scrollIntoView({block: 'center'}); }
        }
        if (state.can_review) {
            add(panel, 'p', 'Read the latest submitted version above. Assess citations, design, feasibility and ethics.');
            const review = add(panel, 'form', '');
            const decision = add(add(review, 'label', 'Expert assessment'), 'select', '');
            decision.add(new Option('Request changes', 'revise'));
            decision.add(new Option('Recommend for further review', 'recommend'));
            decision.add(new Option('Decline', 'decline'));
            const rationale = add(add(review, 'label', 'Reasons and requested changes'), 'textarea', '');
            rationale.minLength = 20; rationale.maxLength = 3000; rationale.required = true;
            add(review, 'button', 'Review version ' + latest.version);
            review.onsubmit = event => {
                event.preventDefault();
                save(path + '/reviews', {version:latest.version, decision:decision.value, rationale:rationale.value},
                    'Review saved for version ' + latest.version + '.');
            };
        }
        const editor = add(panel, 'details', '');
        editor.open = !state.can_review;
        add(editor, 'summary', latest ? 'Prepare a new revision' : 'Create a proposal');
        add(editor, 'p', 'Saving makes you a proposal author and prevents independent review. Use research information only. Do not enter patient details.');
        for (const guidance of state.guidance) add(editor, 'p', guidance, 'muted');
        const form = add(editor, 'form', '','grid-form');
        const meter = add(form, 'div', '', 'wide draft-meter');
        const progress = add(meter, 'progress', '');
        progress.setAttribute('aria-label', 'Required proposal sections complete');
        const completion = add(meter, 'span', '');
        const jump = add(meter, 'button', 'Next missing field', 'quiet');
        jump.type = 'button';
        const hints = {};
        for (const [key, label] of Object.entries(labels)) {
            const field = add(form, 'label', label, 'wide');
            const control = add(field, key === 'design' ? 'select' : 'textarea', '');
            control.name = key;
            if (key === 'design') {
                for (const name of Object.keys(state.designs)) control.add(new Option(name, name));
            }
            control.value = state.sections[key];
            if (key in state.designs[state.sections.design]) hints[key] = add(field, 'small', '', 'muted');
        }
        const design = form.elements.design;
        design.onchange = () => {
            for (const [key, hint] of Object.entries(hints)) hint.textContent = state.designs[design.value][key];
        };
        design.onchange();
        const literature = add(form, 'fieldset', '', 'wide');
        add(literature, 'legend', 'Supporting literature');
        add(literature, 'p', 'Endorsed records are required. Describe the finding, its relevance and limitations. Check original articles, especially title-only matches.');
        const notes = [];
        for (const paper of Object.values(state.papers)) {
            const prior = latest?.references.find(r => r.id === paper.id);
            const required = state.votes.some(v => v.reference === paper.id);
            const label = add(literature, 'label', '', 'check');
            const check = add(label, 'input', '');
            check.type = 'checkbox'; check.checked = required || !!prior; check.disabled = required;
            label.append(paper.id + ' · ' + paper.title);
            const a = add(literature, 'a', 'Read original ↗');
            a.href = paper.url; a.target = '_blank'; a.rel = 'noopener noreferrer';
            if (paper.signal) add(literature, 'blockquote', paper.signal);
            const note = add(add(literature, 'label', 'Evidence note for ' + paper.id), 'textarea', '');
            note.value = prior?.note || ''; note.maxLength = 1500;
            check.onchange = () => { note.disabled = !check.checked; };
            check.onchange();
            notes.push([paper.id, check, note]);
        }
        function checkDraft() {
            const checks = Object.entries({title:5, problem:20, question:5, objectives:10, sampling:15,
                instruments:15, analysis:15, ethics:15, timeline:15, budget:15})
                .map(([key, length]) => [form.elements[key], length]);
            for (const [, check, note] of notes) if (check.checked) checks.push([note, 20]);
            const missing = checks.filter(([control, length]) => control.value.trim().length < length);
            progress.max = checks.length;
            progress.value = checks.length - missing.length;
            completion.textContent = progress.value + '/' + progress.max + ' fields complete' +
                (form.dataset.dirty ? ' · Unsaved edits' : '');
            jump.hidden = !missing.length;
            jump.onclick = () => {
                if (!missing.length) return;
                const [field, min] = missing[0];
                field.focus();
                completion.textContent = 'Enter at least ' + min + ' characters in the highlighted field.';
            };
            return missing.length;
        }
        form.oninput = () => { form.dataset.dirty = 'yes'; checkDraft(); };
        checkDraft();
        add(form, 'button', 'Save draft', 'secondary').value = 'draft';
        add(form, 'button', 'Submit for expert review').value = 'submit';
        form.onsubmit = event => {
            event.preventDefault();
            const submit = event.submitter?.value === 'submit';
            if (submit && checkDraft()) { jump.click(); return; }
            const data = {sections:Object.fromEntries(new FormData(form)), submit,
                endorsement:state.endorsement, version:latest?.version || 0,
                notes:Object.fromEntries(notes.filter(([,check]) => check.checked).map(([id,,note]) => [id,note.value]))};
            save(path, data, submit ? 'Submitted for independent review.' : 'Draft saved. Expand the version above to download.');
        };
    }
    try { await refresh(); }
    catch (err) { status.textContent = err.message; launch.hidden = false; launch.onclick = () => {
        root.remove(); openProposalAssistant(card, launch, api, path);
    }; }
}
