'use strict';

function renderPlan(root, plan, reviews = [], submitReview = null, openProposal = null, revisions = new Map()) {
    function add(parent, tag, text, css) {
        const element = document.createElement(tag);
        element.textContent = text;
        if (css) element.className = css;
        parent.append(element);
        return element;
    }
    const box = add(root, 'section', '', 'research-plan');
    const {settings, populations, keywords, outcome} = plan.criteria;
    add(box, 'p', plan.method + ' · ' + plan.at + ' · ' + plan.creator, 'eyebrow');
    add(box, 'h2', keywords + ' · ' + outcome);
    if (plan.partial) add(box, 'p', plan.criteria.sample_only ? 'Local sample only. Check coverage with independent reviewers and run a live search before endorsement.' : 'Incomplete search. Retry before ranking or endorsing any opportunity.', 'notice');
    for (const source of plan.coverage) {
        add(box, 'p', source.library + ' — ' + (source.error ||
            source.sample + ' sampled from ' + source.total + ' results · ' + source.query), 'small');
    }
    const papers = plan.records.filter(r => !r.excluded && !r.registration);
    add(box, 'p', [papers.length + ' publication records', papers.filter(r => r.abstract_hash).length + ' with abstract text',
        plan.records.filter(r => r.registration).length + ' registrations', plan.duplicates + ' duplicates merged',
        plan.records.filter(r => r.excluded).length + ' excluded'].join(' · '));
    add(box, 'p', plan.caution, 'notice');
    add(box, 'h3', 'Coverage map');
    add(box, 'p', 'Each cell shows publication and trial mentions. Select a cell to inspect its plan. Records may appear in multiple cells.');
    const table = add(add(box, 'div', '', 'table-wrap'), 'table', '');
    table.className = 'coverage-grid';
    const peak = Math.max(1, ...plan.opportunities.map(c => c.papers.length));
    add(box, 'p', 'Darker cells show more publication mentions within this search. Rows and columns can overlap.', 'muted small');
    const head = table.createTHead().insertRow();
    add(head, 'th', 'Setting');
    for (const p of populations) add(head, 'th', p);
    const body = table.createTBody();
    const cards = new Map();
    for (const s of settings) {
        const row = body.insertRow();
        add(row, 'th', s).scope = 'row';
        for (const p of populations) {
            const c = plan.opportunities.find(cell => cell.setting === s && cell.population === p);
            const paperLabel = c.papers.length === 1 ? 'paper' : 'papers';
            const trialLabel = c.trials.length === 1 ? 'trial' : 'trials';
            const button = add(row.insertCell(), 'button', '');
            const level = Math.ceil(c.papers.length / peak * 4);
            button.className = 'coverage-tile level-' + level;
            button.setAttribute('aria-label', [s, p, c.papers.length + ' ' + paperLabel, c.trials.length + ' ' + trialLabel].join(' · '));
            add(button, 'strong', c.papers.length);
            add(button, 'span', paperLabel + ' · ' + c.trials.length + ' ' + trialLabel);
            button.onclick = () => {
                const card = cards.get(c.id);
                card.open = true;
                card.scrollIntoView({block: 'nearest'});
                card.querySelector('summary').focus();
            };
        }
    }

    function record(parent, r) {
        const detail = add(parent, 'details', '');
        add(detail, 'summary', [r.id, r.title, r.excluded ? 'Excluded' : ''].filter(Boolean).join(' · '));
        add(detail, 'p', [r.authors, r.year, r.kind, r.license, r.doi, r.pmcid].filter(Boolean).join(' · '), 'small');
        add(detail, 'p', [r.settings.join(', '), r.populations.join(', '), r.outcome ? 'Outcome mentioned' : '',
            r.registration ? 'Registration title and site countries' : r.abstract_hash ? 'Title and eligible abstract' : 'Title only'].filter(Boolean).join(' · '));
        if (r.registration) {
            add(detail, 'p', 'Registry site countries — ' + (r.countries?.join(', ') || 'Unavailable'));
            if (r.country_matches.length) add(detail, 'p', 'Setting matched by site country — ' + r.country_matches.join(', '));
        }
        if (r.signal) add(detail, 'blockquote', '“' + r.signal + '”');
        for (const src of r.sources) {
            const a = add(add(detail, 'p', ''), 'a', src.library + ' · ' + src.id + ' ↗');
            a.href = src.url; a.target = '_blank'; a.rel = 'noopener noreferrer';
        }
    }
    add(box, 'h3', 'Priorities for follow-up');
    add(box, 'p', 'Each paper with a limitation or future-work marker adds 2 points (up to 4). Outcome mentions add 1 per paper (up to 2). Trial overlap subtracts 1, with a minimum score of 0. Higher scores prioritise manual review. No matching paper means unranked.', 'muted');
    for (const cell of plan.opportunities) {
        const card = add(box, 'details', '', 'plan-cell');
        card.dataset.cell = cell.id;
        cards.set(cell.id, card);
        const history = reviews.filter(r => r.after.opportunity_id === cell.id);
        const rank = cell.score === null ? 'Unranked' : cell.score + '/6';
        add(card, 'summary', [rank, cell.setting, cell.population, cell.stage,
            history.length ? history.length + ' reviews' : 'Awaiting review',
            revisions.has(cell.id) ? 'Proposal v' + revisions.get(cell.id).version : ''].filter(Boolean).join(' · '));
        add(card, 'h4', cell.question);
        add(card, 'p', cell.score === null ? 'Search coverage needs checking.' :
            Object.entries(cell.points).map(([k,v]) => k + ' (' + v + ')').join(' · '));
        add(card, 'p', cell.objective);
        add(card, 'p', cell.method);
        const list = add(card, 'ol', '');
        for (const step of cell.next_steps) add(list, 'li', step);
        const ids = [...cell.papers, ...cell.trials];
        for (const r of plan.records.filter(r => ids.includes(r.id))) record(card, r);
        for (const review of history) {
            add(card, 'strong', [review.actor, review.after.decision, review.after.reference, review.at].filter(Boolean).join(' · '));
            add(card, 'p', review.after.rationale);
        }
        if (openProposal && history.some(r => r.after.decision === 'endorse')) {
            const launch = add(card, 'button', 'Open proposal assistant', 'secondary open-proposal');
            launch.onclick = () => openProposal(cell, card, launch);
        }
        if (submitReview) {
            const form = add(card, 'form', '', 'grid-form');
            const choice = add(add(form, 'label', 'Independent review'), 'select', '');
            choice.add(new Option('Request revision', 'revise'));
            choice.add(new Option('Unsupported', 'unsupported'));
            if (!plan.partial && cell.papers.length) choice.add(new Option('Endorse for investigation', 'endorse'));
            const ref = add(add(form, 'label', 'Supporting record'), 'select', '');
            ref.add(new Option('Choose a record', ''));
            for (const id of ids) ref.add(new Option(id, id));
            const reason = add(add(form, 'label', 'Explain coverage, relevance and feasibility', 'wide'), 'textarea', '');
            reason.required = true; reason.minLength = 20; reason.maxLength = 2000;
            add(form, 'button', 'Record assessment');
            const status = add(form, 'p', '', 'wide');
            status.role = 'status';
            form.onsubmit = async e => {
                e.preventDefault();
                if (choice.value === 'endorse' && !cell.papers.includes(ref.value)) {
                    status.textContent = 'Select a matching publication for endorsement.';
                    return;
                }
                form.inert = true;
                try {
                    await submitReview({opportunity_id: cell.id, decision: choice.value,
                        reference: ref.value, rationale: reason.value});
                } catch (err) { status.textContent = err.message; }
                finally { form.inert = false; }
            };
        }
    }
    const all = add(box, 'details', '');
    add(all, 'summary', 'Inspect all records, including exclusions');
    for (const r of plan.records) record(all, r);
    const download = add(box, 'button', 'Download plan and reviews (.json)', 'secondary');
    download.onclick = () => {
        const a = document.createElement('a');
        a.href = URL.createObjectURL(new Blob([JSON.stringify({...plan, reviews}, null, 2)], {type:'application/json'}));
        a.download = 'medintel-research-plan.json';
        a.click();
        setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    };
}
