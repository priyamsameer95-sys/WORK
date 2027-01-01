function switchTab(tab) {
  refine({tab,guides:false},['countries','explore'].includes(tab)?'browse-views':'tab-'+tab);
}
function clearFilters() {
  refine({...freshScope(),tab:scope.tab,guides:scope.guides,top:scope.top},'tab-'+scope.tab);
}
function hasFilters() { return scope.try || facetKeys.some(k=>scope[k]) || decisionKeys.some(k=>scope[k]); }

const tabIcons={
  all:'M20 20l-4.5-4.5 M17 10.5a6.5 6.5 0 1 1-13 0 6.5 6.5 0 1 1 13 0',
  apis:'M7 7l-5 5 5 5m10-10 5 5-5 5M14 4l-4 16',
  datasets:'M4 6a8 3 0 1 0 16 0 8 3 0 1 0-16 0v12a8 3 0 0 0 16 0V6M4 12a8 3 0 0 0 16 0',
  countries:'M21 12a9 9 0 1 0-18 0 9 9 0 1 0 18 0M3 12h18M12 3q-8 9 0 18 8-9 0-18',
  explore:'M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20 M16.5 7.5l-2.9 6.1-6.1 2.9 2.9-6.1z',
};
function navigationMarkup() {
  const choices=Object.entries(modes).filter(([id])=>!['countries','explore'].includes(id));

  return '<nav class="views" aria-label="Result views">'+choices.map(([id,label])=>
    `<button type="button" id="tab-${id}" data-act="tab:${id}" ${scope.tab===id?'aria-current="page"':''}>${label}</button>`
  ).join('')+'</nav>';
}
