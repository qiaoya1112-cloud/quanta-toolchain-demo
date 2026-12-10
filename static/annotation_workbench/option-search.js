(() => {
  function highlight(label, text, query) {
    label.replaceChildren();
    const lower = text.toLowerCase();
    let offset = 0;
    for (let match = query ? lower.indexOf(query) : -1; match >= 0; match = lower.indexOf(query, offset)) {
      const mark = document.createElement('mark');
      mark.textContent = text.slice(match, match + query.length);
      label.append(text.slice(offset, match), mark);
      offset = match + query.length;
    }
    label.append(text.slice(offset));
  }

  function attach(menu, {options, label, groups, onFilter} = {}) {
    const input = document.createElement('input');
    input.type = 'search';
    input.className = 'wb-option-search';
    input.placeholder = '搜索选项';
    input.setAttribute('aria-label', input.placeholder);
    input.autocomplete = 'off';
    const empty = document.createElement('div');
    empty.className = 'wb-option-search-empty';
    empty.textContent = '未找到匹配项';
    const labelsByOption = new WeakMap();
    function labelsFor(option) {
      if (labelsByOption.has(option)) return labelsByOption.get(option);
      const labels = Array.from(option.querySelectorAll(label || '[lang]'));
      if (!labels.length) {
        const textNode = Array.from(option.childNodes).find(node => node.nodeType === Node.TEXT_NODE);
        const textLabel = document.createElement('span');
        textLabel.className = 'wb-option-label';
        textLabel.textContent = textNode.textContent;
        textNode.replaceWith(textLabel);
        labels.push(textLabel);
      }
      const entries = labels.map(element => ({element, text: element.textContent}));
      labelsByOption.set(option, entries);
      return entries;
    }
    const openBranches = new Map();
    function filter() {
      const query = input.value.trim().toLowerCase();
      let count = 0;
      for (const option of menu.querySelectorAll(options)) {
        const labels = labelsFor(option);
        const texts = option.dataset.tagLeaf ? [option.title] : labels.map(entry => entry.text);
        const matched = !option.hasAttribute('data-option-unavailable') &&
          texts.some(text => text.toLowerCase().includes(query));
        option.hidden = !matched;
        if (matched) count++;
        for (const {element, text} of labels) highlight(element, text, query);
      }
      const sections = groups ? Array.from(menu.querySelectorAll(groups)).reverse() : [];
      for (const group of sections) {
        group.hidden = !group.querySelector(options + ':not([hidden])');
        if (group.tagName !== 'DETAILS') continue;
        if (query) {
          if (!openBranches.has(group)) openBranches.set(group, group.open);
          group.open = !group.hidden;
        } else if (openBranches.has(group)) {
          group.open = openBranches.get(group);
          openBranches.delete(group);
        }
      }
      empty.hidden = count > 0;
      onFilter?.();
    }
    menu.classList.add('wb-searchable-options');
    menu.prepend(input);
    menu.append(empty);
    input.addEventListener('input', filter);
    filter();
    return {
      input,
      filter,
      update(value = '') {
        input.value = value;
        filter();
      },
      focus() {
        input.focus({preventScroll: true});
      },
    };
  }

  function restore(menu, selector, previous, label, groups) {
    if (!menu || menu.hidden) return;
    const search = attach(menu, {options: selector, label, groups});
    search.update(previous?.value);
    if (!previous || previous === document.activeElement || document.activeElement === document.body) search.focus();
  }

  window.workbenchOptionSearch = {attach, highlight, restore};
})();
