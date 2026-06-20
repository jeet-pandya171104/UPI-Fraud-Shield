/**
 * Theme toggle: Dark / Light. Persists in localStorage and applies to document.
 */
(function () {
    'use strict';
    var KEY = 'upi-fraudshield-theme';
    var LIGHT = 'light';
    var DARK = 'dark';

    function getStored() {
        try {
            return localStorage.getItem(KEY) || DARK;
        } catch (e) {
            return DARK;
        }
    }

    function setStored(value) {
        try {
            localStorage.setItem(KEY, value);
        } catch (e) {}
    }

    function apply(value) {
        var root = document.documentElement;
        if (value === LIGHT) {
            root.setAttribute('data-bs-theme', 'light');
            if (root.classList) {
                root.classList.remove('theme-dark');
                root.classList.add('theme-light');
            }
        } else {
            root.setAttribute('data-bs-theme', 'dark');
            if (root.classList) {
                root.classList.remove('theme-light');
                root.classList.add('theme-dark');
            }
        }
        var label = document.getElementById('themeLabel');
        if (label) label.textContent = value === LIGHT ? 'Light' : 'Dark';
    }

    function init() {
        var stored = getStored();
        apply(stored);
        var toggle = document.getElementById('themeToggle');
        if (toggle) {
            toggle.checked = stored === LIGHT;
            toggle.addEventListener('change', function () {
                var next = toggle.checked ? LIGHT : DARK;
                setStored(next);
                apply(next);
            });
        }
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
})();
