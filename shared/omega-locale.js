/* Shared locale controller. Pages opt in with data-omega-i18n. */
(() => {
  'use strict';
  const supported = ['fa','en','ar'], key = 'omega.locale.v1';
  let locale = 'fa';
  try { const saved = localStorage.getItem(key); if (supported.includes(saved)) locale = saved; } catch (_) {}
  const dictionaries = {};
  const root = document.documentElement;
  function t(scope, id, values = {}) {
    const dict = dictionaries[scope] || {};
    const message = dict[locale]?.[id] ?? dict.fa?.[id] ?? id;
    return message.replace(/\{(\w+)\}/g, (_, name) => Object.prototype.hasOwnProperty.call(values,name) ? String(values[name]) : '{'+name+'}');
  }
  function apply() {
    root.lang = locale;
    root.dir = locale === 'en' ? 'ltr' : 'rtl';
    document.querySelectorAll('[data-i18n]').forEach(el => {el.textContent = t(el.dataset.i18nScope || 'page', el.dataset.i18n);});
    document.querySelectorAll('[data-i18n-attr]').forEach(el => {
      for (const entry of el.dataset.i18nAttr.split(';')) {
        const [attr,id] = entry.split(':');
        if (attr && id) el.setAttribute(attr,t(el.dataset.i18nScope || 'page',id));
      }
    });
    document.querySelectorAll('[data-locale-picker]').forEach(el=>{el.value=locale;});
    window.dispatchEvent(new CustomEvent('omega:locale',{detail:{locale,dir:root.dir}}));
  }
  function set(value) {
    if (!supported.includes(value)) return;
    locale = value;
    try { localStorage.setItem(key,locale); } catch (_) {}
    apply();
  }
  function register(scope, dictionary) {
    const keys = Object.keys(dictionary.fa || {}).sort().join('|');
    for(const lang of supported) {
      if(Object.keys(dictionary[lang] || {}).sort().join('|') !== keys) throw Error('Locale key mismatch: '+scope+'/'+lang);
    }
    dictionaries[scope] = dictionary;
  }
  window.OmegaLocale = Object.freeze({get:()=>locale,set,t,register,apply});
  document.addEventListener('change',e=>{if(e.target.matches('[data-locale-picker]')) set(e.target.value);});
})();
