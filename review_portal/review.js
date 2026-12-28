'use strict';
(() => {
    const endpoint = 'SUPABASE_URL/rest/v1/rpc/medintel_review';
    const apikey = 'PUBLISHABLE_KEY';
    const screen = document.querySelector('#screen'), notice = document.querySelector('#notice');
    const logout = document.querySelector('#logout');
    let code = '', busy = false;
    const add = (parent, tag, text = '', css = '') => {
        const child = document.createElement(tag);
        child.textContent = text;
        child.className = css;
        parent.append(child);
        return child;
    };
    function button(node, text, handler, css = '') {
        const b = add(node, 'button', text, css);
        b.type = 'button';
        b.onclick = handler;
        return b;
    }
    function field(f, name, text, options, min = 5, max = 500) {
        const x = add(add(f, 'label', text), options ? 'select' : 'textarea');
        x.name = name;
        x.required = true;
        if (options) {
            x.add(new Option('Choose…',''));
            for (const [value, title] of Object.entries(options)) x.add(new Option(title, value));
        } else {
            x.minLength = min;
            x.maxLength = max;
        }
        return x;
    }
    function submit(f, caption, action, extra = {}) {
        add(f, 'button', caption);
        f.onsubmit = e => {
            e.preventDefault();
            if (confirm('Submit now? This decision is permanent.')) {
                const values = Object.fromEntries(new FormData(f));
                for (const k of Object.keys(values)) values[k] = values[k].trim();
                request(action, {...extra, ...values});
            }
        };
    }
    function criteria() {
        const box = add(screen, 'section');
        add(box, 'h2', 'Set your review criteria');
        add(box, 'p', 'Record your own rules before seeing study results. Consider whether the study recruited participants or collected original data in Nigeria. Distinguish actual evaluation of phototherapy from a mention of equipment.');
        const f = add(box, 'form');
        field(f,'population','Which newborn populations will you include?');
        field(f,'intervention','Which phototherapy interventions or devices qualify?');
        field(f,'location','What evidence will establish a Nigerian study site?');
        field(f,'outcomes','Which outcomes or exclusions matter?');
        submit(f,'Lock criteria and see assignments','register');
    }
    function tasks(data) {
        const box = add(screen, 'section');
        const done = data.papers.filter(p => p.done).length;
        add(box,'h2', data.role === 'C' ? 'Adjudication' : 'Your assignments');
        if (!data.papers.length) add(box,'p','No disagreements require adjudication right now. Check again after both reviewers finish.');
        else add(box,'p',done + ' of ' + data.papers.length + ' completed. Each assessment covers the study location, phototherapy and a draft claim.');
        if (done && done === data.papers.length) add(box,'p','Thank you. Your decisions have been recorded. You can sign out.','done');
        for (const p of data.papers) {
            const row = add(box,'div','','row');
            add(row,'span',p.title);
            if (p.done) add(row,'span','Submitted','done');
            else button(row,'Review',()=>request('read',{paper:p.id}));
        }
        button(box,'Refresh',()=>request('open'),'quiet');
    }
    function article(data) {
        const p = data.article, box = add(screen,'section');
        button(box,'← Assignments',()=>{if(confirm('Leave this paper? Unsaved work will be lost.')) request('open');},'quiet');
        add(box,'h2',p.title);
        const link = add(box,'a',p.id + ' · Open original article ↗');
        link.href = 'https://europepmc.org/articles/' + p.id;
        link.rel = 'noopener noreferrer';
        link.target = '_blank';
        add(box,'p','DOI ' + p.doi + ' · ' + p.rights + ' · Extracted text','muted');
        if (data.previous) {
            add(box,'h3','Two independent decisions');
            for (const r of data.previous) add(box,'blockquote',[r.location,r.scope,r.support,'Passage '+r.chunk,r.quote,r.reason,r.claimReason].join(' · '));
        }
        const f = add(box,'form');
        add(f,'h3','1 · Study setting');
        add(f,'p','Read the original and select the passage that best supports your assessment. You can use the methods even if Nigeria is absent. Copy 10–300 characters exactly.');
        const list = field(f,'chunk','Evidence passage',Object.fromEntries(p.passages.map(x=>[x.chunk,x.chunk+' · '+x.section])));
        const quote = add(f,'blockquote');
        const evidence = field(f,'quote','Exact supporting excerpt',null,10,300);
        list.onchange = () => {
            quote.textContent = p.passages.find(x => String(x.chunk) === list.value)?.text || '';
            evidence.value = '';
        };
        list.value = '1';
        list.onchange();
        field(f,'location','What role does Nigeria play?',{site:'Actual recruitment or primary data collection',background:'Background reference or another study site',affiliation:'Author affiliation only',review:'Evidence review',external_dataset:'Secondary use of an external dataset',uncertain:'Uncertain'});
        field(f,'scope','How is phototherapy addressed?',{evaluated:'Evaluated as an intervention',availability:'Availability or facility readiness',incidental:'Incidental mention',uncertain:'Uncertain'});
        field(f,'reason','Explain the setting and scope with the source location (20–1,500 characters)',null,20,1500);
        add(f,'h3','2 · Citation check');
        add(f,'p','Draft statement');
        add(f,'strong',p.claim);
        const cited = p.passages.find(x=>x.chunk === p.anchor);
        add(f,'p',cited.section+' · Passage '+p.anchor,'muted');
        add(f,'blockquote',cited.text);
        field(f,'support','Does this passage support the draft statement?',{supported:'Supported',partial:'Partially supported',contradicted:'Contradicted',unsupported:'Unsupported',uncertain:'Uncertain'});
        field(f,'claimReason','Explain any missing context or qualification (20–1,500 characters)',null,20,1500);
        if (!data.done) submit(f,data.previous?'Submit adjudication':'Submit independent assessment','submit',{paper:p.id});
    }
    function owner(data) {
        const box = add(screen,'section');
        add(box,'h2','Coordinator dashboard');
        add(box,'p','Invitations expire on '+new Date(data.expires).toLocaleDateString()+'. Keep your coordinator code private.');
        button(box,'Refresh',()=>request('open'));
        button(box,'Download results',()=>{
            const a=document.createElement('a');
            a.href=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));
            a.download='medintel-nigeria-decisions.json';
            a.click();
            setTimeout(()=>URL.revokeObjectURL(a.href),2000);
        },'quiet');
        for (const p of data.papers) {
            add(box,'h3',p.id+' · '+p.state);
            add(box,'p',p.title);
            add(box,'p','A '+(p.first?'complete':'pending')+' · B '+(p.second?'complete':'pending'),'muted');
        }
        const roster=add(screen,'section');
        add(roster,'h2','Reviewer access');
        add(roster,'p','A and B review independently. C adjudicates disputes. Replacing a seat permanently deactivates the current code. Existing votes remain locked. Reserves complete only outstanding tasks.');
        for(const s of data.seats) {
            const row=add(roster,'div','','row');
            add(row,'span',[s.name,s.active?(s.seat || 'Standby'):'Disabled',s.registered?'Criteria locked':''].filter(Boolean).join(' · '));
            if(s.active && s.seat) for(const r of data.seats.filter(x=>x.active&&!x.seat)) {
                button(row,'Use '+r.name,()=>{
                    if(confirm('Permanently retire '+s.name+' and activate '+r.name+'?')) request('replace',{seat:s.seat,reserve:r.name});
                },'quiet');
            }
        }
    }
    async function request(action, form={}) {
        if(busy) return;
        busy=true;
        screen.inert=true;
        notice.textContent='Connecting securely…';
        try {
            const response=await fetch(endpoint,{method:'POST',credentials:'omit',redirect:'error',cache:'no-store',
                headers:{apikey,'Content-Type':'application/json'},body:JSON.stringify({code,action,form}),signal:AbortSignal.timeout(30000)});
            if (!response.ok) {
                const message=(await response.json()).message;
                throw new Error(['Invalid, inactive or expired code','Check decisions, reasons and exact quote','Check criteria or reload','Reserve unavailable','Read only or already submitted','Not assigned'].includes(message)?message:'The request failed. Check your connection and access code.');
            }
            const data=await response.json();
            screen.replaceChildren();
            logout.hidden=false;
            if(data.role==='owner') owner(data);
            else if(data.register) criteria();
            else if(data.article) article(data);
            else tasks(data);
            notice.textContent=action==='submit'?'Assessment saved.':'';
            window.scrollTo(0,0);
        } catch(e) {
            notice.textContent=e.message+' If a submission was interrupted, check your assignments before retrying.';
            notice.focus();
        } finally {screen.inert=false;busy=false;}
    }
    logout.onclick=()=>{code='';location.reload();};
    document.querySelector('#login').onsubmit=e=>{
        e.preventDefault();
        const input=e.target.querySelector('input');
        code=input.value.trim();
        input.value='';
        request('open');
    };
})();
