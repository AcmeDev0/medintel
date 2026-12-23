'use strict';

function renderComparison(parent, report, onGrade) {
    function add(container, tag, text, cls) {
        const node = document.createElement(tag);
        node.textContent = text;
        if (cls) node.className = cls;
        container.append(node);
        return node;
    }
    const domains = {
        bias: 'Risk of bias',
        directness: 'Mismatch with the research question',
        precision: 'Imprecision',
        measurement: 'Outcome measurement concerns'
    };
    const cite = c => (c.section || 'p. ' + c.page) + ' · passage ' + c.chunk;
    function excerpt(container, cell) {
        add(container, 'p', '“' + cell.quote + '”');
        add(container, 'small', cite(cell), 'muted');
    }
    function grading(container, paper) {
        const details = add(container, 'details', '');
        add(details, 'summary', 'Record an assessment');
        const form = add(details, 'form', '');
        const sources = Object.entries(paper.fields).filter(([, cell]) => cell);
        const source = add(add(form, 'label', 'Supporting excerpt'), 'select', '');
        sources.forEach(([field, cell], i) => source.add(new Option(field + ' · ' + cite(cell), i)));
        const preview = add(form, 'p', '');
        source.onchange = () => { preview.textContent = sources[source.value][1].quote; };
        source.onchange();
        for (const [key, label] of Object.entries(domains)) {
            const select = add(add(form, 'label', label), 'select', '');
            select.name = key;
            for (const value of ['unclear', 'low', 'some', 'high']) select.add(new Option(value, value));
        }
        const reason = add(add(form, 'label', 'Explain your ratings and cite any additional pages'), 'textarea', '');
        reason.name = 'rationale';
        reason.required = true;
        reason.minLength = 20;
        reason.maxLength = 2000;
        add(form, 'button', 'Save reviewer grade');
        form.onsubmit = e => {
            e.preventDefault();
            const {quote, chunk} = sources[source.value][1];
            onGrade({id: paper.id, sha256: paper.sha256, question: report.question, chunk, quote,
                ...Object.fromEntries(new FormData(form))});
        };
    }

    const box = add(parent, 'div', '', 'study-report');
    add(box, 'h3', report.question);
    add(box, 'p', report.caution);
    add(box, 'h4', 'Potential research gaps');
    if (!report.gaps.length) add(box, 'p', 'No recurring or individual theme detected. Inspect limitations and future research below.');
    for (const gap of report.gaps) {
        const detail = add(box, 'details', '');
        add(detail, 'summary', gap.question + ' · ' + gap.support.length + ' of ' + report.sample + ' papers flagged');
        for (const cell of gap.support) {
            add(detail, 'strong', cell.id);
            excerpt(detail, cell);
        }
    }
    add(box, 'h4', 'Study matrix');
    add(box, 'p', 'Each cell shows one candidate excerpt. Not detected means manual checking is needed. Grades reflect reviewer concerns for this question. Any high concern takes priority, then unclear, some and low. This is a screening rubric, not formal GRADE.');
    const wrap = add(box, 'div', '', 'study-scroll');
    wrap.tabIndex = 0;
    const table = add(wrap, 'table', '');
    const header = table.createTHead().insertRow();
    add(header, 'th', 'Selected papers');
    for (const paper of report.records) {
        const cell = add(header, 'th', paper.id + ' · ' + paper.title);
        add(cell, 'p', paper.url);
    }
    const body = table.createTBody();
    const row = body.insertRow();
    add(row, 'th', 'Reviewer grades');
    for (const paper of report.records) {
        const cell = row.insertCell();
        if (!paper.grades.length) add(cell, 'p', 'Ungraded', 'muted');
        for (const grade of paper.grades) {
            const detail = add(cell, 'details', '');
            add(detail, 'summary', grade.label + ' · ' + grade.reviewer);
            add(detail, 'p', grade.at);
            for (const [key, label] of Object.entries(domains)) add(detail, 'p', label + ' — ' + grade[key]);
            add(detail, 'p', grade.rationale);
            excerpt(detail, grade);
        }
        if (onGrade && Object.values(paper.fields).some(Boolean)) grading(cell, paper);
    }
    for (const name of Object.keys(report.records[0].fields)) {
        const tr = body.insertRow();
        add(tr, 'th', name).scope = 'row';
        for (const paper of report.records) {
            const cell = tr.insertCell();
            if (paper.fields[name]) excerpt(cell, paper.fields[name]);
            else add(cell, 'span', 'Not detected', 'muted');
        }
    }
    const download = add(box, 'button', 'Download comparison JSON', 'secondary');
    download.onclick = () => {
        const a = document.createElement('a');
        a.href = URL.createObjectURL(new Blob([JSON.stringify(report, null, 2)], {type: 'application/json'}));
        a.download = 'medintel-comparison.json';
        a.click();
        setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    };
}
