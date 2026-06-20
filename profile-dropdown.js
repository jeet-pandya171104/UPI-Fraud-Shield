/**
 * Profile Dropdown Component - Vanilla JS
 * Toggles dropdown on click; closes on outside click or Escape.
 */
(function () {
    'use strict';

    function init() {
        var wrapper = document.querySelector('.profile-dropdown-wrapper');
        if (!wrapper) return;

        var btn = wrapper.querySelector('.profile-avatar-btn');
        var menu = wrapper.querySelector('.profile-dropdown-menu');
        if (!btn || !menu) return;

        function isOpen() {
            return btn.getAttribute('aria-expanded') === 'true';
        }

        function open() {
            btn.setAttribute('aria-expanded', 'true');
            btn.classList.add('show');
            menu.classList.add('show');
        }

        function close() {
            btn.setAttribute('aria-expanded', 'false');
            btn.classList.remove('show');
            menu.classList.remove('show');
        }

        function toggle() {
            if (isOpen()) close();
            else open();
        }

        function handleClickOutside(e) {
            if (!wrapper.contains(e.target)) close();
        }

        function handleKeydown(e) {
            if (e.key === 'Escape') close();
        }

        btn.addEventListener('click', function (e) {
            e.preventDefault();
            e.stopPropagation();
            toggle();
        });

        document.addEventListener('click', handleClickOutside);
        document.addEventListener('keydown', handleKeydown);
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
})();
