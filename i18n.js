/**
 * UPI FraudShield - Lightweight i18n support.
 * Loads English labels and applies them to [data-i18n].
 */
(function () {
    'use strict';

    var STORAGE_KEY = 'upi-fraudshield-lang';
    var DEFAULT_LANG = 'en';
    var SUPPORTED = ['en'];
    var TRANSLATIONS_BASE = null; // set by script tag data attribute or default path

    function getBasePath() {
        if (typeof window.UPI_I18N_BASE === 'string' && window.UPI_I18N_BASE) return window.UPI_I18N_BASE;
        var script = document.querySelector('script[data-i18n-base]');
        if (script && script.getAttribute('data-i18n-base')) return script.getAttribute('data-i18n-base');
        return '';
    }

    function getStored() {
        try {
            var lang = localStorage.getItem(STORAGE_KEY);
            return lang && SUPPORTED.indexOf(lang) !== -1 ? lang : DEFAULT_LANG;
        } catch (e) {
            return DEFAULT_LANG;
        }
    }

    function setStored(lang) {
        try {
            localStorage.setItem(STORAGE_KEY, lang);
        } catch (e) {}
    }

    var currentTranslations = {};

    function getTranslations(lang, callback) {
        var base = getBasePath();
        var path = base.replace(/\/$/, '') + '/' + lang + '.json';
        var xhr = new XMLHttpRequest();
        xhr.open('GET', path, true);
        xhr.onreadystatechange = function () {
            if (xhr.readyState !== 4) return;
            if (xhr.status === 200) {
                try {
                    var data = JSON.parse(xhr.responseText);
                    currentTranslations = data;
                    if (typeof callback === 'function') callback(null, data);
                } catch (e) {
                    if (typeof callback === 'function') callback(e, {});
                }
            } else {
                if (typeof callback === 'function') callback(new Error('Failed to load'), {});
            }
        };
        xhr.send();
    }

    function t(key) {
        return currentTranslations[key] != null ? currentTranslations[key] : key;
    }

    function apply() {
        document.querySelectorAll('[data-i18n]').forEach(function (el) {
            var key = el.getAttribute('data-i18n');
            if (!key) return;
            var value = t(key);
            if (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA') {
                var attr = el.getAttribute('data-i18n-attr');
                if (attr === 'placeholder') el.placeholder = value;
                else el.placeholder = value;
            } else {
                el.textContent = value;
            }
        });
        document.querySelectorAll('[data-i18n-placeholder]').forEach(function (el) {
            var key = el.getAttribute('data-i18n-placeholder');
            if (key) el.placeholder = t(key);
        });
        document.querySelectorAll('[data-i18n-title]').forEach(function (el) {
            var key = el.getAttribute('data-i18n-title');
            if (key) el.title = t(key);
        });
    }

    function setLanguage(lang, callback) {
        if (SUPPORTED.indexOf(lang) === -1) lang = DEFAULT_LANG;
        getTranslations(lang, function (err) {
            if (!err) {
                setStored(lang);
                apply();
                document.documentElement.setAttribute('lang', lang === 'hi' || lang === 'ta' ? 'hi' : lang);
                var ev = new CustomEvent('languagechange', { detail: { language: lang } });
                document.dispatchEvent(ev);
            }
            if (typeof callback === 'function') callback(err);
        });
    }

    function init() {
        var lang = getStored();
        getTranslations(lang, function (err) {
            if (!err) {
                currentTranslations = window.UPI_I18N_CURRENT || currentTranslations;
                apply();
            }
        });
        var select = document.getElementById('languageSelect');
        if (select) {
            select.value = getStored();
            select.addEventListener('change', function () {
                setLanguage(select.value);
            });
        }
    }

    window.UPI_I18N = {
        getLanguage: getStored,
        setLanguage: setLanguage,
        t: t,
        apply: apply,
        supported: SUPPORTED
    };

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
})();
