function changed() {
  if(ready && !el('searchBoot').hidden){
    ++routeVersion;
    el('searchBoot').hidden=true;
  }
  clear.hidden = !q.value;
  if (!q.value.trim() || ime) return closeList();
  if (!panel.hidden) return showSuggestions();
  resetChoices();
  timer = setTimeout(showSuggestions, 80);
}
q.addEventListener('compositionstart', () => {
  ime = true;
  closeList();
});
q.addEventListener('compositionend', () => {
  ime = false;
  changed();
});
q.addEventListener('input', changed);
q.addEventListener('click', () => {
  if ((panel.hidden || dismissal) && !ime) showSuggestions(true);
});
function dismissEditionDraft(){
  if(!results.hidden && q.value!==active){
    q.value=active;
    clear.hidden=!active;
  }
  closeList(true);
}
q.addEventListener('keydown', (e) => {
  if (e.isComposing || ime) return;
  if (e.key === '/' && !q.value && !e.metaKey && !e.ctrlKey && !e.altKey) {
    e.preventDefault();
    showSuggestions(true);
    return;
  }
  if (e.key === 'Escape') {
    e.preventDefault();
    dismissEditionDraft();
    return;
  }
  if (e.key === 'Tab') setOption(-1);
  if (e.key === 'ArrowUp' || e.key === 'ArrowDown') {
    e.preventDefault();
    if (panel.hidden) showSuggestions(true);
    if (!suggestions.length) return;
    if (e.key === 'ArrowDown') setOption(selected === suggestions.length - 1 ? -1 : selected + 1);
    else setOption(selected === -1 ? suggestions.length - 1 : selected - 1);
  } else if (e.key === 'Enter') {
    e.preventDefault();
    if (selected < 0) rememberTopic(q.value);
    if (selected >= 0) choose(selected);
    else submitQuery();
  } else if (['ArrowLeft', 'ArrowRight', 'End', 'Home'].includes(e.key)) closeList();
});
form.addEventListener('submit', (e) => {
  e.preventDefault();
  if (!ime) rememberTopic(q.value);
  if (!ime) submitQuery();
});
// Moving between Search, Clear and shortcuts must keep the field anchored.
form.addEventListener('focusout', e => {
  if (!locked && !form.contains(e.relatedTarget)) closeList();
});
form.addEventListener('pointerdown', e => {
  if (e.target.closest('button')) locked = true;
});
form.addEventListener('mousedown', e => {
  if (e.target.closest('button')) e.preventDefault();
});
quickDock.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') {
    e.preventDefault();
    q.focus();
    dismissEditionDraft();
  }
});
