'use strict';

function researchDashboard(container, snapshot, user, launch, assess) {
    container.replaceChildren();
    const {events, benchmarks} = snapshot;
    const plans = events.filter(e => e.action === 'research_plan').reverse().map(e => e.after);
    const reviewer = ['expert', 'research_reviewer'].includes(user.role);
    function add(parent, tag, text, css) {
        const element = document.createElement(tag);
        element.textContent = text;
        if (css) element.className = css;
        parent.append(element);
        return element;
    }
    add(container, 'p', reviewer ? 'Reviewer dashboard' : 'Research dashboard', 'eyebrow');
    add(container, 'h2', 'Research plans and proposals');
    const link = add(container, 'a', 'Map a research question →');
    link.href = '/research#map';
    if (!plans.length) {
        add(container, 'p', 'Save a coverage map in Research Explorer to track reviews and develop a proposal here.', 'muted');
        return;
    }
    const tasks = [];
    const percent = n => n == null ? '—' : Math.round(n * 100) + '%';
    for (const plan of plans) {
        const history = events.filter(e => e.after?.item_id === plan.item_id);
        for (const cell of plan.opportunities) {
            const cellEvents = history.filter(e => e.after.opportunity_id === cell.id);
            const votes = new Map(cellEvents.filter(e => e.action === 'opportunity_review').map(e => [e.actor, e]));
            const versions = cellEvents.filter(e => e.action === 'proposal_revision');
            const last = versions.at(-1)?.after;
            const decisions = cellEvents.filter(e => e.action === 'proposal_review' && e.after.version === last?.version);
            const eligible = reviewer && user.username !== plan.creator;
            const endorsed = votes.size && [...votes.values()].every(e => e.after.decision === 'endorse');
            const changed = last && [...votes.values()].some(e => e.sequence > last.endorsement);
            let stage = 'Gap review';
            let mine = eligible && !votes.has(user.username);
            if (plan.partial || !cell.papers.length) stage = 'Expand search';
            else if (votes.size && !endorsed) stage = 'Revisit gap';
            else if (endorsed) {
                mine = false;
                stage = 'Ready to draft';
                if (last) {
                    stage = changed ? 'Check endorsement' : !last.submitted ? 'Draft' :
                        decisions.length ? 'Feedback received' : 'Proposal review';
                    mine = eligible && last.submitted && !changed && !versions.some(e => e.actor === user.username)
                        && !decisions.some(e => e.actor === user.username);
                }
            }
            tasks.push({plan, cell, stage, mine, last});
        }
    }
    const stats = add(container, 'div', '', 'stats');
    for (const [value, title] of [[plans.length, 'Saved plans'], [tasks.length, 'Map cells'],
        [tasks.filter(t => t.stage === 'Ready to draft').length, 'Ready to draft'],
        [tasks.filter(t => t.last).length, 'Proposals']]) {
        const stat = add(stats, 'div', '', 'stat');
        add(stat, 'strong', value);
        add(stat, 'span', title);
    }
    const filter = add(add(container, 'label', 'Show opportunities'), 'select', '');
    filter.add(new Option('All opportunities', 'all'));
    if (reviewer) filter.add(new Option('Available for my review', 'mine'));
    for (const stage of new Set(tasks.map(t => t.stage))) filter.add(new Option(stage, stage));
    const list = add(container, 'div', '', 'task-list');
    filter.onchange = () => {
        list.replaceChildren();
        for (const task of tasks.filter(t => filter.value === 'all' || (filter.value === 'mine' ? t.mine : t.stage === filter.value))) {
            const row = add(list, 'article', '', 'task-row');
            const text = add(row, 'div', '');
            add(text, 'strong', task.last?.sections.title || task.cell.question);
            add(text, 'p', [task.stage, task.last && 'v' + task.last.version, task.plan.at.slice(0,10)].filter(Boolean).join(' · '), 'muted small');
            add(row, 'button', task.last ? 'Open proposal' : 'Inspect gap', 'secondary').onclick =
                () => launch(task.plan.item_id, task.cell.id, Boolean(task.last));
        }
        if (!list.children.length) add(list, 'p', 'No matching opportunities.');
    };
    filter.onchange();

    const panel = add(container, 'details', '', 'benchmark');
    add(panel, 'summary', 'Validate map coverage · ' + plans.length + ' plans');
    add(panel, 'p', 'Check whether papers cover both the setting and population. Two or more independent reviewers must agree. Uncertain or conflicting labels stay outside the scores.');
    const select = add(add(panel, 'label', 'Saved search'), 'select', '');
    for (const plan of plans) select.add(new Option(plan.criteria.keywords + ' · ' + plan.at, plan.item_id));
    const report = add(panel, 'div', '');
    select.onchange = () => {
        report.replaceChildren();
        const plan = plans.find(p => p.item_id === select.value);
        const metrics = benchmarks[plan.item_id];
        if (plan.partial) add(report, 'p', 'Incomplete search. These results apply only to the available records.', 'notice');
        add(report, 'p', [metrics.scored + ' of ' + metrics.possible + ' paper and cell pairs scored',
            'Precision ' + percent(metrics.precision), 'Recall ' + percent(metrics.recall),
            (metrics.counts.disagreement || 0) + ' disagreements'].join(' · '), 'notice');
        add(report, 'p', 'Precision measures how many flagged matches reviewers confirmed. Recall measures how many confirmed matches the map found in this sample. A dash means the denominator is zero. Neither measure establishes novelty.', 'small');
        const papers = plan.records.filter(r => !r.registration && !r.excluded);
        if (!papers.length) return void add(report, 'p', 'No eligible publications to assess.');
        for (const cell of plan.opportunities) {
            const stats = metrics.cells.find(s => s.id === cell.id);
            const detail = add(report, 'details', '');
            add(detail, 'summary', [cell.setting, cell.population, stats.reviewers.length + ' reviewers'].join(' · '));
            if (reviewer && user.username !== plan.creator) {
                const prior = events.filter(e => e.action === 'coverage_assessment' && e.after.item_id === plan.item_id
                    && e.after.cell_id === cell.id && e.actor === user.username).at(-1);
                const form = add(detail, 'form', '');
                add(form, 'p', 'Read the original papers. Include studies that actually cover both criteria, regardless of outcome. Mark inaccessible or ambiguous evidence uncertain.');
                const controls = new Map();
                for (const paper of papers) {
                    const line = add(form, 'div', '', 'task-row');
                    const link = add(line, 'a', paper.id + ' · ' + paper.title);
                    link.href = paper.url; link.target = '_blank'; link.rel = 'noopener noreferrer';
                    const field = add(line, 'select', '');
                    field.setAttribute('aria-label', 'Assessment of ' + paper.id);
                    field.required = true;
                    field.add(new Option('Choose…', ''));
                    for (const value of ['include','exclude','uncertain']) field.add(new Option(value, value));
                    field.value = prior?.after.labels[paper.id] || '';
                    controls.set(paper.id, field);
                }
                const reason = add(add(form, 'label', 'Describe eligibility decisions and any uncertainty'), 'textarea', '');
                reason.required = true; reason.minLength = 20; reason.maxLength = 2000;
                reason.value = prior?.after.rationale || '';
                add(form, 'button', prior ? 'Update assessment' : 'Record assessment');
                form.onsubmit = e => {
                    e.preventDefault();
                    assess(plan.item_id, {cell_id:cell.id, previous:prior?.sequence || 0, rationale:reason.value,
                        labels:Object.fromEntries([...controls].map(([key,field]) => [key,field.value]))});
                };
            } else add(detail, 'p', 'Invite independent project reviewers to assess each paper.');
            if (stats.errors.length) {
                const issues = add(detail, 'details', '');
                add(issues, 'summary', 'Inspect mismatches after reviewing');
                for (const error of stats.errors) add(issues, 'p', error.paper + ' · ' + error.category.replaceAll('_',' '));
            }
        }
    };
    select.onchange();
}
