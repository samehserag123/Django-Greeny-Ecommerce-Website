(() => {
    const sidebar = document.getElementById('nav-sidebar');
    const backdrop = document.querySelector('.backdrop');
    const toggle = open => {
        sidebar.classList.toggle('active', open);
        backdrop.style.display = open ? 'block' : 'none';
        document.body.style.overflow = open ? 'hidden' : '';
    };
    document.querySelector('[data-open-nav]').addEventListener('click', () => toggle(true));
    sidebar.querySelector('.nav-close').addEventListener('click', () => toggle(false));
    backdrop.addEventListener('click', () => toggle(false));
    document.addEventListener('keydown', event => { if (event.key === 'Escape') toggle(false); });

    document.querySelector('[data-open-search]').addEventListener('click', () => {
        const form = document.querySelector('.header-form');
        if (form.classList.toggle('active')) form.querySelector('input').focus();
    });

    if (window.jQuery && jQuery.fn.slick) {
        const rtl = document.documentElement.dir === 'rtl';
        const slider = jQuery('[data-slider]');
        slider.slick({
            rtl, dots: true, arrows: false, speed: 600,
            autoplay: !matchMedia('(prefers-reduced-motion: reduce)').matches, autoplaySpeed: 6000,
        });
    }
})();
