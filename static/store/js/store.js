// Everything here is an extra: each form also works without JavaScript.
(() => {
    const toasts = document.querySelector('.toasts');
    const fade = toast => setTimeout(() => toast.remove(), 5000);
    const notify = (text, type = '') => {
        const toast = document.createElement('div');
        toast.className = `toast ${type}`;
        toast.textContent = text;
        toasts.replaceChildren(toast);  // Only the latest matters when several buttons are pressed.
        fade(toast);
    };
    toasts.querySelectorAll('.toast').forEach(fade);

    const menu = document.querySelector('.menu-btn');
    menu?.addEventListener('click', () => {
        menu.setAttribute('aria-expanded', document.getElementById('nav').classList.toggle('open'));
    });

    const account = document.querySelector('.account');
    if (account) {
        document.addEventListener('click', event => { if (!account.contains(event.target)) account.open = false; });
        document.addEventListener('keydown', event => { if (event.key === 'Escape') account.open = false; });
    }

    document.querySelectorAll('[data-qty]').forEach(box => {
        const input = box.querySelector('input');
        box.addEventListener('click', event => {
            const step = Number(event.target.dataset.step);
            if (!step) return;
            const value = Math.min(Number(input.max) || 99, Math.max(1, (Number(input.value) || 1) + step));
            if (value === Number(input.value)) return;
            input.value = value;
            input.dispatchEvent(new Event('change', { bubbles: true }));
        });
    });

    // Wait for a pause, so pressing + several times sends one request.
    document.querySelectorAll('[data-autosubmit]').forEach(form => {
        let timer;
        form.addEventListener('change', () => {
            clearTimeout(timer);
            timer = setTimeout(() => form.requestSubmit(), 500);
        });
    });

    document.querySelectorAll('[data-add]').forEach(form => {
        form.addEventListener('submit', async event => {
            event.preventDefault();
            const button = form.querySelector('[type=submit]');
            button.disabled = true;
            try {
                const response = await fetch(form.action, {
                    method: 'POST', body: new FormData(form), headers: { 'X-Requested-With': 'XMLHttpRequest' },
                });
                const data = await response.json();
                if (data.login) { location.href = data.login; return; }
                document.querySelectorAll('[data-cart-count]').forEach(badge => {
                    badge.textContent = data.count;
                    badge.hidden = !data.count;
                });
                notify(data.message, data.ok ? '' : 'error');
            } catch {
                notify(document.body.dataset.error, 'error');
            } finally {
                button.disabled = false;
            }
        });
    });

    // The same product can be on the page twice, so every button for it is updated.
    document.querySelectorAll('[data-toggle]').forEach(form => {
        form.addEventListener('submit', async event => {
            event.preventDefault();
            try {
                const response = await fetch(form.action, {
                    method: 'POST', body: new FormData(form), headers: { 'X-Requested-With': 'XMLHttpRequest' },
                });
                const data = await response.json();
                if (data.login) { location.href = data.login; return; }
                document.querySelectorAll(`form[action="${form.getAttribute('action')}"] [aria-pressed]`)
                    .forEach(button => button.setAttribute('aria-pressed', data.on));
                document.querySelectorAll(`[data-${form.dataset.toggle}-count]`).forEach(badge => {
                    badge.textContent = data.count;
                    badge.hidden = !data.count;
                });
                notify(data.message, data.ok ? '' : 'error');
            } catch {
                notify(document.body.dataset.error, 'error');
            }
        });
    });

    document.querySelectorAll('[data-gallery]').forEach(gallery => {
        const main = gallery.querySelector('.gallery-main');
        gallery.querySelectorAll('.thumbs button').forEach(button => button.addEventListener('click', () => {
            gallery.querySelector('[aria-current]').removeAttribute('aria-current');
            button.setAttribute('aria-current', 'true');
            main.src = button.querySelector('img').src;
        }));
    });

    document.querySelectorAll('[data-filters]').forEach(form => {
        const box = form.closest('details');
        if (box && matchMedia('(max-width: 1020px)').matches) box.open = false;
        // Leave empty fields out of the address.
        form.addEventListener('formdata', event => {
            [...event.formData].forEach(([name, value]) => { if (!value) event.formData.delete(name); });
        });
    });

    document.querySelectorAll('[data-once]').forEach(form => form.addEventListener('submit', () => {
        form.querySelector('.btn[type=submit]').disabled = true;
    }));
    // Coming back with the browser's Back button must not leave the button disabled.
    addEventListener('pageshow', event => { if (event.persisted) document.querySelectorAll('[data-once] .btn').forEach(b => { b.disabled = false; }); });
})();
