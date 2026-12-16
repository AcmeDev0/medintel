// MedIntel AI - Chat & Sanitization Logic

function escapeHtml(value) {
    const str = String(value ?? '');
    return str
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

function sanitizeHtml(dirtyHtml) {
    if (typeof DOMPurify !== 'undefined') {
        return DOMPurify.sanitize(dirtyHtml, {
            USE_PROFILES: { html: true },
            FORBID_TAGS: ['style', 'iframe', 'object', 'embed', 'form'],
        });
    }
    // Fail-safe fallback if DOMPurify failed to load
    return escapeHtml(dirtyHtml);
}

window.MedIntelUI = { escapeHtml, sanitizeHtml };

document.addEventListener('DOMContentLoaded', () => {
    const chatForm = document.getElementById('chat-form');
    if (!chatForm) return; // Not on chat page

    const chatInput = document.getElementById('chat-input');
    const sendBtn = document.getElementById('send-btn');
    const messagesContainer = document.getElementById('chat-messages');
    const loadingOverlay = document.getElementById('chat-loading');
    const sourcesContainer = document.getElementById('sources-container');

    if (typeof marked !== 'undefined') {
        marked.setOptions({
            breaks: true,
            gfm: true,
        });
    }

    chatForm.addEventListener('submit', async (e) => {
        e.preventDefault();

        const message = chatInput.value.trim();
        if (!message) return;

        appendMessage('user', message);
        chatInput.value = '';

        sendBtn.disabled = true;
        chatInput.disabled = true;
        loadingOverlay.classList.remove('d-none');
        sourcesContainer.innerHTML =
            '<div class="text-center text-muted mt-5"><div class="spinner-border spinner-border-sm text-success mb-2"></div><br>Searching indexed documents...</div>';

        try {
            const response = await fetch('/api/chat', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    message,
                    jurisdiction: document.getElementById('chat-jurisdiction')?.value || null,
                    topic: document.getElementById('chat-topic')?.value || null,
                }),
            });

            if (response.status === 429) {
                throw new Error('Rate limit reached. Please wait a moment before trying again.');
            }
            if (!response.ok) {
                throw new Error('Unable to complete the request.');
            }

            const data = await response.json();
            appendMessage('ai', data.answer);
            updateSources(data.sources);
        } catch (error) {
            console.error('Chat error:', error);
            appendMessage('error', error.message || 'An error occurred while contacting the service.');
            sourcesContainer.innerHTML = '';
            const errBox = document.createElement('div');
            errBox.className = 'text-danger p-3';
            errBox.textContent = 'Failed to load sources.';
            sourcesContainer.appendChild(errBox);
        } finally {
            sendBtn.disabled = false;
            chatInput.disabled = false;
            loadingOverlay.classList.add('d-none');
            chatInput.focus();
        }
    });

    function appendMessage(sender, text) {
        const wrapper = document.createElement('div');
        wrapper.className = `d-flex mb-4 ${sender === 'user' ? 'justify-content-end' : ''}`;

        if (sender !== 'user') {
            const iconWrap = document.createElement('div');
            iconWrap.className =
                sender === 'error'
                    ? 'flex-shrink-0 bg-danger bg-opacity-10 text-danger rounded-circle d-flex align-items-center justify-content-center me-3'
                    : 'flex-shrink-0 bg-primary bg-opacity-10 text-primary rounded-circle d-flex align-items-center justify-content-center me-3';
            iconWrap.style.width = '40px';
            iconWrap.style.height = '40px';
            const icon = document.createElement('i');
            icon.className = sender === 'error' ? 'bi bi-exclamation-triangle' : 'bi bi-robot';
            iconWrap.appendChild(icon);
            wrapper.appendChild(iconWrap);
        }

        const bubble = document.createElement('div');
        bubble.style.maxWidth = '80%';

        if (sender === 'user') {
            bubble.className = 'message-bubble p-3 rounded-3 shadow-sm user-message';
            bubble.textContent = text;
        } else if (sender === 'error') {
            bubble.className = 'message-bubble p-3 rounded-3 shadow-sm bg-danger bg-opacity-10 border-danger text-danger';
            bubble.textContent = text;
        } else {
            bubble.className = 'message-bubble p-3 rounded-3 shadow-sm markdown-content bg-white border text-dark';
            const rendered = typeof marked !== 'undefined' ? marked.parse(String(text ?? '')) : escapeHtml(text);
            bubble.innerHTML = sanitizeHtml(rendered);
        }

        wrapper.appendChild(bubble);
        messagesContainer.appendChild(wrapper);
        messagesContainer.scrollTop = messagesContainer.scrollHeight;
    }

    function updateSources(sources) {
        sourcesContainer.innerHTML = '';

        if (!sources || sources.length === 0) {
            const alert = document.createElement('div');
            alert.className = 'alert alert-warning mb-0 small';
            alert.textContent =
                'No reviewed supporting sources were returned. Sources may still need review or indexing.';
            sourcesContainer.appendChild(alert);
            return;
        }

        sources.forEach((source, index) => {
            const card = document.createElement('div');
            card.className = 'source-card bg-white p-3 rounded border mb-2 shadow-sm';

            const header = document.createElement('div');
            header.className = 'd-flex justify-content-between align-items-start mb-2';
            const badge = document.createElement('span');
            badge.className = 'badge bg-success bg-opacity-10 text-success rounded-pill';
            badge.textContent = `Source ${source.source_id ?? index + 1}`;
            const pageEl = document.createElement('small');
            pageEl.className = 'text-muted';
            pageEl.textContent = `Page ${source.page ?? 'N/A'}`;
            header.appendChild(badge);
            header.appendChild(pageEl);

            const title = document.createElement('h6');
            title.className = 'fw-bold mb-1 text-truncate';
            title.title = String(source.document ?? 'Unknown');
            title.textContent = String(source.document ?? 'Unknown');

            card.appendChild(header);
            card.appendChild(title);

            const provenance = document.createElement('p');
            provenance.className = 'small text-muted mb-1';
            provenance.textContent = `${source.jurisdiction ?? 'Jurisdiction unverified'} | ${source.status ?? 'Status unverified'} | Reviewed: ${source.last_verified ?? 'not recorded'}`;
            card.appendChild(provenance);

            if (source.url) {
                try {
                    const url = new URL(source.url);
                    if (['https:', 'http:'].includes(url.protocol)) {
                        const link = document.createElement('a');
                        link.href = url.href;
                        link.target = '_blank';
                        link.rel = 'noopener noreferrer';
                        link.textContent = 'Open original source';
                        card.appendChild(link);
                    }
                } catch { /* Invalid source URLs are never rendered as links. */ }
            }

            if (source.section) {
                const sec = document.createElement('small');
                sec.className = 'text-primary d-block mb-2';
                sec.textContent = String(source.section);
                card.appendChild(sec);
            }

            const excerptBox = document.createElement('div');
            excerptBox.className = 'text-muted small mt-2 bg-light p-2 rounded';
            excerptBox.style.maxHeight = '80px';
            excerptBox.style.overflowY = 'auto';
            const em = document.createElement('em');
            em.textContent = `"...${String(source.excerpt ?? '')}..."`;
            excerptBox.appendChild(em);
            card.appendChild(excerptBox);

            sourcesContainer.appendChild(card);
        });
    }
});
