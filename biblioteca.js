(() => {
  'use strict';
  const text=window.AdenEnglish.text;
  const data = window.PRELUDE_DATA || {};
  const $ = (id) => document.getElementById(id);
  const kinds = {
    item: ['Items', 'Item'],
    npc: ['NPCs and Monsters', 'NPC / Monster'], skill: ['Skills', 'Skill'],
    quest: ['Quests', 'Quest'], class: ['Classes', 'Class']
  };
  const defaultNames = {c4: 'C4', interlude: 'C6 · Interlude', classic: 'Classic'};
  const lazy=typeof data.loadVersion==='function';
  const supplied = Array.isArray(data.versions) ? data.versions : [];
  const playable = ['c4', 'interlude'];
  const archived = ['classic', 'classic-dion'];
  const previousEdition = new URLSearchParams(location.search).get('cronica') || new URLSearchParams(location.hash.slice(1)).get('v');
  const archiveMode = new URLSearchParams(location.search).get('acervo') === 'classic' || archived.includes(previousEdition);
  const editionIds = archiveMode ? archived : playable;
  const editionNames = new Map(supplied.map((v) => typeof v === 'string' ? [v, defaultNames[v] || v] : [String(v.id), v.name || v.id]));
  const versions = new Map(editionIds.map((id) => [id, editionNames.get(id) || defaultNames[id] || id]));
  const label = (v) => versions.get(v) || String(v || '');
  const normalize = (v) => String(v ?? '').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
  const format = new Intl.NumberFormat('en-US');
  const compare = new Intl.Collator('en-US', {sensitivity:'base', numeric:true});
  const key = (v,k,id) => JSON.stringify([String(v),String(k),String(id)]);
  const index = new Map();
  const byVersion = new Map();
  const glossary = (v) => Array.isArray(v) ? v.join(' ') : String(v ?? '');
  const relations = new Map();
  const groupMembers = new Map();
  const searchText = new WeakMap();
  function buildIndex(part,onlyVersion) {
    for (const r of part.records || []) {
      if (!r || r.id == null || !Object.hasOwn(kinds,r.kind) || !r.version || onlyVersion && r.version!==onlyVersion) continue;
      const id = key(r.version,r.kind,r.id);
      if (index.has(id)) continue;
      index.set(id,r);
      if (!byVersion.has(r.version)) byVersion.set(r.version,[]);
      byVersion.get(r.version).push(r);
      if (r.version.startsWith('classic') && Array.isArray(r.aliases)) {
        for (const alias of r.aliases) {
          const groupKey=key(r.version,r.kind,alias);
          if (!groupMembers.has(groupKey)) groupMembers.set(groupKey,new Set());
          groupMembers.get(groupKey).add(r);
        }
      }
      searchText.set(r, normalize([displayName(r),r.id,r.region,glossary(r.aliases),kinds[r.kind][0],kinds[r.kind][1]].filter(Boolean).join(' ')));
    }
    for (const list of byVersion.values()) list.sort(compareRecords);
    for (const l of part.loot || []) {
      if (!l || l.item == null || l.npc == null || !l.version || onlyVersion && l.version!==onlyVersion) continue;
      if(playable.includes(l.version) && !window.AdenAcquisition.hasLoot(l.version,l.item,l.npc,normalize(l.method)))continue;
      for (const k of [key(l.version,'item',l.item),key(l.version,'npc',l.npc)]) {
        if (!relations.has(k)) relations.set(k,[]);
        relations.get(k).push(l);
      }
    }
  }
  const itemKey = (r) => key(r.version,r.kind,r.id);
  const linksFor = (r) => relations.get(itemKey(r)) || [];
  let loadedVersion=null,loadTicket=0,loadStatus=lazy?'loading':'ready';
  function tag(tagName,css,txt) {
    const el=document.createElement(tagName);
    if (css) el.className=css;
    if (txt != null) el.textContent=txt;
    return el;
  }
  function button(txt,css,action) {
    const el=tag('button',css,txt);el.type='button';el.addEventListener('click',action);return el;
  }
  function section(title) {
    const el=tag('section','detail-section');el.append(tag('h3','',title));return el;
  }
  function factsText(val,depth=0) {
    if (val == null) return '';
    if (typeof val==='boolean') return val ? 'Yes' : 'No';
    if (Array.isArray(val)) return val.map((x)=>factsText(x,depth+1)).filter(Boolean).join(' · ');
    if (typeof val==='object') return depth<5 ? Object.entries(val).map(([k,v])=>text(k)+' — '+factsText(v,depth+1)).join('\n') : '';
    return text(String(val));
  }
  const STORE='prelude-codex.journal.v1';
  let goals=[]; let canSave=true;
  const integer=(n,min=0)=>/^\d+$/.test(String(n)) && Number.isSafeInteger(Number(n)) && Number(n)>=min && Number(n)<=999999999;
  try {
    const decoded=JSON.parse(localStorage.getItem(STORE) || '[]');
    if (Array.isArray(decoded)) goals=decoded.filter((g)=>g && g.version && g.item != null && integer(g.target,1) && integer(g.done)).map((g)=>({...g,target:Number(g.target),done:Number(g.done)}));
  } catch {canSave=false;}
  function persist(){
    try {localStorage.setItem(STORE,JSON.stringify(goals));canSave=true;} catch {canSave=false;}
    $('storage-warning').hidden=canSave;
    updateJournal();
  }
  let noticeTimer;
  function notice(txt) {
    clearTimeout(noticeTimer);$('notice').textContent=txt;
    noticeTimer=setTimeout(()=>{$('notice').textContent='';},3800);
  }
  let version=editionIds[0], category='item', family='', subtype='', subgroup='', skillClass='', gradeFilter='', page=1;
  let active=null, screen='catalogo', visibleRecords=[], routeTicket=0, tab='overview';
  const legacyTabs={
    geral:'overview', fontes:'overview', aparicoes:'spawn-points', habilidades:'skills',
    comercio:'trade', producao:'crafting', conjuntos:'armor-sets', relacoes:'related'
  };
  const limit=20;
  const sourceTaxonomy=window.ADEN_TAXONOMY || {menus:{},editions:{}};
  const taxonomy=window.AdenEnglish.taxonomy(sourceTaxonomy) || sourceTaxonomy;
  const params=()=>readRoute();
  function url(values={}) {
    const u=new URL(location.href);
    u.search='';u.hash='';
    if(archiveMode)u.searchParams.set('acervo','classic');
    u.searchParams.set('cronica',values.cronica || version);
    for(const [k,v] of Object.entries(values)) if(k!=='cronica' && v!=='' && v!=null)u.searchParams.set(k,v);
    return u.href;
  }
  function questSelection() {
    return category==='quest' && !archiveMode ? window.AdenQuestFilters.selection(version,params()) : null;
  }
  function filters() {
    const questState=questSelection();
    return {...(questState ? window.AdenQuestFilters.route(questState) : {}),tipo:category,categoria:family,subtipo:subtype,grupo:subgroup,classe:skillClass,grau:gradeFilter,q:$('query').value.trim(),min:$('minlevel').value,max:$('maxlevel').value,method:$('method').value,p:page>1?page:''};
  }
  const listURL=(updates={})=>url({...filters(),...updates});
  function recordURL(v,kind,id,extras={}) {return url({cronica:v,ficha:kind,id,...extras});}
  function localLink(title,href,css) {
    const a=tag('a',css,title);a.href=href;a.dataset.route='';return a;
  }
  const emblemLabels=['Resident','Monster','Boss','Merchant','Guard','Gatekeeper','Location','Object',
    'Quest','Class','Weapon','Armor','Jewelry','Recipe','Material','Skill',
    'Human class','Elven class','Dark Elven class','Orc class','Dwarven class',
    'Party quest','Repeatable quest','Class change'];
  function npcRole(r){
    const type=normalize(r.facts?.Tipo || '');
    if(/effectpoint/.test(type))return ['Effect point',6];
    if(/tower|artefact|holything|christmastree|deco/.test(type))return ['Scenery object',6];
    if(/chest|gourd/.test(type))return ['Object',7];
    if(/grandboss|grande chefe|raid.?boss/.test(type))return ['Boss',2];
    if(/merchant|mercador|warehouse|auction|blacksmith/.test(type))return ['Merchant',3];
    if(/teleport|gatekeeper/.test(type))return ['Gatekeeper',5];
    if(/guard|doorman/.test(type))return ['Guard',4];
    if(/trainer|instrutor|master|priest/.test(type))return ['Trainer',0];
    if(/monster|monstro|minion|beast|mob|invader/.test(type))return ['Monster',1];
    if(/pet|mascote|summon|invoca/.test(type))return ['Creature',1];
    return ['NPC',0];
  }
  function emblemId(r){
    if(r.kind==='npc')return npcRole(r)[1];
    if(r.kind==='skill')return 15;
    const edition=window.ADEN_TAXONOMY?.editions?.[r.version];
    const groups=edition?.[r.kind]?.[r.id] || [];
    if(r.kind==='quest'){
      if(groups.some(group=>group.startsWith('mudanca-de-classe/')))return 23;
      if(edition?.questFacts?.[r.id]?.party)return 21;
      return edition?.questFacts?.[r.id]?.repeatable?22:8;
    }
    if(r.kind==='class'){
      const race=groups.find(group=>group.startsWith('racas/'))?.slice(6);
      return ({humanos:16,elfos:17,'elfos-negros':18,orcs:19,anoes:20})[race] ?? 9;
    }
    const group=groups[0]?.split('/')[0];
    if(group==='outros' && groups.includes('outros/materiais'))return 14;
    return ({armas:10,armaduras:11,joias:12,receitas:13,conjuntos:11})[group] ?? 7;
  }
  function catalogName(r) {
    const raw=String(r?.name ?? '').trim();
    return /\p{L}/u.test(raw) ? text(raw) : '';
  }
  function displayName(r){
    const name=catalogName(r);
    if(name)return name;
    let role=kinds[r.kind]?.[1] || 'Record';
    if(r.kind==='npc')role=npcRole(r)[0];
    if(r.kind==='item'){
      const id=emblemId(r);
      if([10,11,12,13,14].includes(id))role=emblemLabels[id];
    }
    return role+' (unnamed) · ID '+r.id;
  }
  function compareRecords(a,b){
    const aName=catalogName(a),bName=catalogName(b);
    if(Boolean(aName)!==Boolean(bName))return aName?-1:1;
    const unused=/^[([](?:not used|unused)[)\]]/i;
    const aUnused=unused.test(aName),bUnused=unused.test(bName);
    if(aUnused!==bUnused)return aUnused?1:-1;
    return compare.compare(aName,bName) || compare.compare(String(a.id),String(b.id));
  }
  function icon(r,css='',level){
    const el=tag('span','record-mark mark-'+r.kind+' '+css);
    el.setAttribute('aria-hidden','true');
    const portrait=r.kind==='class' && window.AdenClassPortrait?.get(r);
    if(portrait){
      const img=tag('img');img.alt='';img.loading=css==='hero-mark'?'eager':'lazy';img.src=portrait.src;
      el.classList.add('class-portrait');el.title=portrait.caption;el.append(img);return el;
    }
    if(window.AdenIcons?.apply(el,r.version,r.kind,r.id,level)){
      const desc=window.AdenIcons.info?.(r.version,r.kind,r.id,level);
      el.title=desc?.label ? text(desc.label) : 'Game icon';
    }else{
      const id=emblemId(r);
      el.classList.add('emblema-do-catalogo');
      el.style.backgroundPosition=(id%4)*100/3+'% '+Math.floor(id/4)*100/5+'%';
      el.title='Library emblem · '+emblemLabels[id];
    }
    return el;
  }
  function editionTax(){return taxonomy.editions?.[version] || {};}
  const membership=(r)=>editionTax()[r.kind]?.[r.id] || [];
  function families(){return archiveMode?[]:(taxonomy.menus?.[category] || []);}
  const familyName=()=>families().find(f=>f.id===family);
  const hasGrades=(kind,group)=>!archiveMode && kind==='item' && ['','armas','armaduras','joias'].includes(group);
  function selected(a,isCurrent){
    if(isCurrent)a.setAttribute('aria-current','true');return a;
  }
  function familyCounts() {
    const counts=new Map();
    for(const paths of Object.values(editionTax()[category] || {})) {
      const names=new Set();
      for(const path of paths){names.add(path);names.add(path.split('/')[0]);}
      for(const name of names)counts.set(name,(counts.get(name)||0)+1);
    }
    return counts;
  }
  let countCache=new Map();
  function countsForCategory(){
    const name=key(version,'tax',category);
    if(!countCache.has(name))countCache.set(name,familyCounts());
    return countCache.get(name);
  }
  function selectionPrompt(label) {
    const option=new Option(label,'',true,true);
    option.disabled=true;
    option.hidden=true;
    return option;
  }
  function scopedSearch() {
    const p=params();
    return Boolean(family || subgroup || gradeFilter || $('minlevel').value || $('maxlevel').value ||
      $('method').value || category==='quest' && (p.has('race') || p.has('class')) ||
      category!=='search' && p.has('tipo'));
  }
  function searchURL() {
    const q=$('query').value.trim();
    return scopedSearch()?listURL({q,p:''}):url({q});
  }
  function renderControls() {
    const types=$('types');types.replaceChildren();
    const guides={
      item:['1','Equipment & materials'],npc:['20388','Monsters, bosses & shops'],
      skill:['3','Abilities by class'],quest:['401','Tasks & transfers'],class:['6','Races & professions']
    };
    for(const [id,k] of Object.entries(kinds)) {
      const choice=selected(localLink('',url({tipo:id,q:$('query').value.trim()}),'chip catalog-type'),category===id);
      choice.setAttribute('aria-label',k[0]);
      const [sample,hint]=guides[id];const record=index.get(key(version,id,sample));
      if(record)choice.append(icon(record,'small-mark'));
      choice.append(tag('strong','',k[0]),tag('small','',hint));types.append(choice);
    }
    const examples=$('hero-picks');examples.replaceChildren();
    if(!archiveMode){
      const picks=[['item','1','obtain'],['npc','20388','spawn-points'],['class','6','']];
      for(const [kind,id,aba] of picks){
        const record=index.get(key(version,kind,id));if(!record)continue;
        if(!examples.childElementCount)examples.append(tag('span','','Try'));
        examples.append(localLink(displayName(record),recordURL(version,kind,id,{aba}),''));
      }
    }
    const options=families(), counts=countsForCategory(), chosen=familyName();
    const races=category==='class' && options.find(f=>f.id==='racas');
    $('family-label').textContent=races?'Race':'Category';
    const familiesEl=$('families');familiesEl.replaceChildren();
    $('facets').hidden=!options.length;
    if(races){
      for(const race of races.children || []){
        const active=family===races.id && subtype===race.id;
        familiesEl.append(selected(localLink(race.name,listURL({categoria:active?'':races.id,subtipo:active?'':race.id,p:''}),'family'),active));
      }
    }else for(const f of options){
      const active=family===f.id;
      const nextFamily=active?'':f.id;
      const next=listURL({categoria:nextFamily,subtipo:'',classe:'',grau:hasGrades(category,nextFamily)?gradeFilter:'',grupo:'',p:''});
      const link=selected(localLink(f.name,next,'family'),active);
      if(active)link.title='Clear category filter';
      familiesEl.append(link);
    }
    const select=$('subtype');select.replaceChildren();const children=chosen?.children || [];
    $('subtypes').hidden=Boolean(races) || !children.length;
    if(children.length) {
      select.append(selectionPrompt('Choose subcategory'));
      for(const c of children){
        const n=counts.get(family+'/'+c.id) || 0;
        select.append(new Option(c.name+' ('+format.format(n)+')',c.id));
      }
      select.value=subtype;
    }
    const withClasses=category==='skill' && family==='racas' && Boolean(subtype);
    $('skill-classes').hidden=!withClasses;
    if(withClasses){
      const select=$('skill-class');select.replaceChildren(selectionPrompt('Choose class'));
      for(const record of byVersion.get(version) || [])if(record.kind==='class' && membership(record).includes('racas/'+subtype))select.append(new Option(displayName(record),record.id));
      select.value=skillClass;
    }
    $('grade-field').hidden=!hasGrades(category,family);$('grade').value=gradeFilter;
    $('level-fields').hidden=['item','class'].includes(category);
    $('method-field').hidden=!['search','item','npc'].includes(category);
    for(const option of $('method').options){
      if(['shop','craft','quest','exchange'].includes(option.value))option.hidden=archiveMode || category==='npc';
    }
    const refineCount=[gradeFilter,$('minlevel').value || $('maxlevel').value,$('method').value,subgroup].filter(Boolean).length;
    $('refine').hidden=$('grade-field').hidden && $('level-fields').hidden && $('method-field').hidden && !subgroup;
    $('refine-count').textContent=refineCount?'· '+refineCount+' active':'';
    if(refineCount)$('refine').open=true;
    $('group-filter').hidden=!subgroup;$('group-filter').textContent=subgroup+' ×';
    $('clear').hidden=!($('query').value || $('minlevel').value || $('maxlevel').value || $('method').value || gradeFilter || family || subgroup || category==='quest' && (params().has('race') || params().has('class')));
    $('clear').href=url({tipo:category==='search'?'item':category});
    $('query').placeholder=scopedSearch() && kinds[category]?'Search '+kinds[category][0].toLowerCase()+'…':'Search the catalog by name or ID…';
  }
  function updateFilters() {
    const {q,min,max,method}=filters();
    const questState=questSelection();
    const questRank=r=>window.AdenQuestFilters.rank(version,r.id,questState);
    const words=normalize(q).split(/\s+/).filter(Boolean);
    const minNum=min==='' ? -Infinity : Number(min),maxNum=max==='' ? Infinity : Number(max);
    const members=subgroup && groupMembers.get(key(version,category,subgroup));
    const path=family+(subtype?'/'+subtype:'');
    visibleRecords=(byVersion.get(version)||[]).filter(r=>{
      if(category!=='search' && r.kind!==category)return false;
      if(gradeFilter && editionTax().grades?.[r.id]!==gradeFilter)return false;
      if(subgroup && !members?.has(r))return false;
      if(questState && !Number.isFinite(questRank(r)))return false;
      if(skillClass && !(r.links || []).some(ref=>ref.kind==='class' && String(ref.id)===skillClass))return false;
      if(family && !membership(r).some(p=>p===path || (!subtype && p.startsWith(path+'/'))))return false;
      if(words.length && !words.every(word=>searchText.get(r).includes(word)))return false;
      if(min!=='' || max!==''){
        const levels=String(r.level ?? '').match(/\d+/g);if(!levels)return false;
        const low=Number(levels[0]),high=Number(levels[1] || low);
        if(maxNum<minNum || high<minNum || low>maxNum)return false;
      }
      if(!method)return true;
      if(r.kind==='item' && !archiveMode)return window.AdenAcquisition.methods(r,linksFor(r)).has(method);
      return r.kind==='npc' || r.kind==='item' ? linksFor(r).some(l=>normalize(l.method)===method) : false;
    });
    if(questState?.race)visibleRecords.sort((a,b)=>questRank(a)-questRank(b));
    if(q){
      const needle=normalize(q);
      const rank=r=>String(r.id)===needle || normalize(displayName(r))===needle ? 0 : normalize(displayName(r)).startsWith(needle)?1:2;
      visibleRecords.sort((a,b)=>rank(a)-rank(b));
    }
    renderControls();
    window.AdenQuestFilters.render($('quest-eligibility'),version,questState,listURL,href=>navigate(href,{how:''}),localLink);
    renderList();
  }
  function empty(title,txt) {
    const box=tag('div','empty');box.append(tag('h3','',title),tag('p','',txt));return box;
  }
  function renderList() {
    const results=$('results'),pager=$('pager');pager.replaceChildren();
    results.classList.toggle('class-gallery',category==='class' && !archiveMode);
    if(loadStatus!=='ready'){
      $('total').textContent=label(version);$('current-range').textContent='';
      const failed=loadStatus==='error';
      const box=empty(failed?'Could not load this chronicle':'Opening the library…',failed?'Check your connection or the local files for this chronicle.':label(version));
      if(failed)box.append(button('Try again','outline-button',()=>fromLocation()));
      results.replaceChildren(box);return;
    }
    const count=visibleRecords.length,pages=Math.max(1,Math.ceil(count/limit));
    page=Math.max(1,Math.min(page,pages));const start=(page-1)*limit;
    const chosen=familyName(), leaf=chosen?.children?.find(c=>c.id===subtype);
    $('total').textContent=format.format(count)+(count===1?' record':' records')+' · '+(leaf?.name || chosen?.name || label(version));
    $('current-range').textContent=count>limit ? format.format(start+1)+'–'+format.format(Math.min(count,start+limit)) : '';
    const out=document.createDocumentFragment();
    if(!count){
      const absent=family && !(countsForCategory().get(family+(subtype?'/'+subtype:''))>0);
      const box=empty(absent?'No records in this chronicle':'No results',absent?'The catalog for '+label(version)+' has no records in this category.':'Try another name or adjust your filters.');
      box.append(localLink('Back to '+(kinds[category]?.[0] || 'catalog'),url({tipo:category==='search'?'item':category}),'side-link'));out.append(box);
    }
    const questState=questSelection();
    for(const r of visibleRecords.slice(start,start+limit)){
      const row=localLink('',recordURL(version,r.kind,r.id),'record-row');
      const center=tag('span','record-main');const meta=[kinds[r.kind][1]];
      if(r.kind==='quest' && questState?.race)meta[0]=window.AdenQuestFilters.resultLabel(version,r.id,questState);
      if(r.level!=null && r.level!=='')meta.push('Level '+r.level);
      if(r.region)meta.push(r.region);
      if(r.kind==='class' && !archiveMode){
        const race=r.facts?.['Raça'];
        if(race)meta[0]=text(race);
        const previous=(r.links || []).find(ref=>ref.kind==='class' && ref.label?.startsWith('Classe anterior'));
        const parent=previous && index.get(key(r.version,'class',previous.id));
        if(parent)meta.push('From '+displayName(parent));
      }
      const branch=membership(r)[0];
      if(r.kind==='item' && branch){
        const [g,s]=branch.split('/');
        const parent=taxonomy.menus?.item?.find(f=>f.id===g);
        const typeName=parent?.children?.find(c=>c.id===s)?.name || parent?.name;
        if(typeName)meta[0]=typeName;
      }
      const sets=family==='conjuntos' ? (editionTax().sets?.[r.id] || []).filter(s=>String(s.chest)===String(r.id)) : [];
      const name=sets.length?sets.map(s=>s.name).join(' / '):displayName(r);
      if(sets.length)meta[0]=displayName(r);
      center.append(tag('strong','',name),tag('span','record-meta',meta.join(' · ')));
      row.append(icon(r),center);
      const grade=r.facts?.Grau;
      if(grade && !['none','no grade'].includes(normalize(grade)))row.append(tag('span','grade',String(grade)));
      const arrow=tag('span','row-arrow','›');arrow.setAttribute('aria-hidden','true');row.append(arrow);out.append(row);
    }
    results.replaceChildren(out);
    if(pages>1){
      const prev=page>1?localLink('← Previous',listURL({p:page-1>1?page-1:''}),'page-button'):tag('span','page-button disabled','← Previous');
      const next=page<pages?localLink('Next →',listURL({p:page+1}),'page-button'):tag('span','page-button disabled','Next →');
      pager.append(prev,tag('span','page-position',format.format(page)+' / '+format.format(pages)),next);
    }
  }
  function numberField(title,value,min) {
    const lab=tag('label','',title);const field=tag('input','goal-number');
    field.type='number';field.min=String(min);field.max='999999999';field.step='1';field.required=true;field.value=String(value);
    lab.append(field);return {lab,field};
  }
  function goalId(g) {return key(g.version,'item',g.item);}
  function itemGoal(r) {return goals.find((g)=>goalId(g)===itemKey(r));}
  function addGoal(r,target,npc) {
    let g=itemGoal(r);
    if (g) {g.target=target;if (npc!=null) g.npc=npc;else delete g.npc;}
    else {g={version:r.version,item:r.id,name:displayName(r),target,done:0};if(npc!=null)g.npc=npc;goals.unshift(g);}
    persist();return g;
  }
  function goalForm(r,npc) {
    const form=tag('form','goal-create');const prev=itemGoal(r);
    const locations=new Map();
    for (const row of linksFor(r)) {
      const n=index.get(key(r.version,'npc',row.npc));
      if(n)locations.set(String(n.id),n);
    }
    let choice;
    if (locations.size) {
      const lab=tag('label','goal-choice','Hunting target');choice=tag('select');
      const any=tag('option','','Any monster');any.value='';choice.append(any);
      for (const n of Array.from(locations.values()).sort(compareRecords)) {
        const opt=tag('option','',displayName(n)+(n.level!=null && n.level!==''?' · Level '+n.level:''));opt.value=String(n.id);choice.append(opt);
      }
      choice.value=String(npc ?? prev?.npc ?? '');lab.append(choice);form.append(lab);
    }
    const {lab,field}=numberField('Target quantity',prev?.target||1,1);
    const add=tag('button','gold-button',prev?'Update goal':'Add to journal');add.type='submit';
    const result=tag('span','statusline',prev?'In your journal':'');result.setAttribute('role','status');
    form.append(lab,add,result);
    form.addEventListener('submit',(event)=>{
      event.preventDefault();if (!integer(field.value,1))return;
      addGoal(r,Number(field.value),choice?.value || undefined);
      add.textContent='Update goal';result.textContent=canSave?'Goal saved to your journal.':'Goal saved for this session only.';
    });
    return form;
  }
  function batched(entries,build,size=24) {
    const wrap=tag('div','batch'),rows=tag('div');let offset=0;
    const more=button('Show more','tiny-button',append);
    function append() {
      const frag=document.createDocumentFragment();
      for(const x of entries.slice(offset,offset+size))frag.append(build(x));
      rows.append(frag);offset+=size;more.hidden=offset>=entries.length;
    }
    append();wrap.append(rows,more);return wrap;
  }
  function relatedRow(v,kind,id,title,suffix,extra={},level) {
    const row=tag('div','related'),rec=index.get(key(v,kind,id));
    const variantName=kind==='skill' && level!=null?window.AdenIcons?.info?.(v,kind,id,level)?.name?.trim():'';
    const hasVariant=variantName && normalize(variantName)!==normalize(rec?.name);
    const context=hasVariant?{...extra,nivel:level}:extra;
    const content=rec || v!==version?localLink('',recordURL(v,kind,id,context),'related-entry'):tag('span','related-entry');
    if(rec)content.append(icon(rec,'small-mark',level));
    let name=typeof title==='string'?text(title.trim()):'';
    if(hasVariant)name=variantName+' · Lv. '+level;
    if(!name || !/\p{L}/u.test(name))name=rec?displayName(rec):kinds[kind][1]+' · ID '+id;
    else if(rec && !catalogName(rec) && (/·\s*$/.test(name) || /^\d+\s*[·×]/.test(name)))name=displayName(rec)+' · '+name.replace(/^\d+\s*·\s*|\s*·\s*$/g,'');
    content.append(tag('span','',name));
    row.append(content);if(suffix)row.append(tag('span','related-info',suffix));return row;
  }
  function facts(r) {
    const values={};
    if(r.level!=null && r.level!=='')values.Nível=r.level;
    if(r.region)values.Região=r.region;
    Object.assign(values,r.facts || {});
    // For quests the dedicated section uses the starting requirements of this chronicle.
    if(r.kind==='quest' && !archiveMode)delete values['Raças'];
    const dl=tag('dl','facts');
    for(const [k,v] of Object.entries(values))if(v!=null && v!=='')dl.append(tag('dt','',text(k)),tag('dd','',factsText(v)));
    return dl;
  }
  function lootPanel(r) {
    const box=section(r.kind==='item'?'Where to obtain':'Drop / Spoil');
    const items=linksFor(r), fromNPC=r.kind==='npc';
    if(!items.length){box.append(tag('p','statusline','No drops or spoil recorded for this entry in '+label(version)+'.'));return box;}
    if(fromNPC && !archiveMode){
      const distinct=new Map(items.map(entry=>[JSON.stringify([String(entry.item),normalize(entry.method)]),entry]));
      box.append(batched([...distinct.values()],entry=>relatedRow(version,'item',entry.item,null,
        normalize(entry.method)==='spoil'?'Spoil':'Drop',{aba:'obtain',alvo:r.id})));
      return box;
    }
    box.append(batched(items,entry=>{
      const id=fromNPC?entry.item:entry.npc,k=fromNPC?'item':'npc';
      const descr=[normalize(entry.method)==='spoil'?'Spoil':'Drop'];
      if(entry.chance!=null && entry.chance!=='')descr.push(factsText(entry.chance));
      if(entry.quantity!=null && entry.quantity!=='')descr.push('Qty. '+factsText(entry.quantity));
      return relatedRow(version,k,id,null,descr.join(' · '),fromNPC?{alvo:r.id}:{});
    }));return box;
  }
  function relatedPanel(title,refs) {
    const panel=section(title);
    panel.append(batched(refs,ref=>relatedRow(ref.version || version,ref.kind,ref.id,ref.label,kinds[ref.kind][1],{},ref.level)));
    return panel;
  }
  function setsPanel(sets) {
    const panel=section('Armor sets');
    for(const set of sets){
      const group=tag('section','set-block');group.append(tag('h4','',set.name));
      for(const part of set.pieces || [])group.append(relatedRow(version,'item',part.id,part.name,'Set piece'));
      for(const effect of set.skills || [])group.append(relatedRow(version,'skill',effect.id,effect.name,'Bonus'));
      panel.append(group);
    }
    return panel;
  }
  function breadcrumbs(r,target) {
    const nav=$('breadcrumbs');nav.replaceChildren();
    nav.append(localLink('Catalog',url({tipo:'item'}),'crumb'));
    nav.append(localLink(kinds[r.kind][0],url({tipo:r.kind}),'crumb'));
    const paths=membership(r);
    let path=paths.find(p=>p.includes('/')) || paths[0];
    if(target){const source=new URL(target);const selectedPath=[source.searchParams.get('categoria'),source.searchParams.get('subtipo')].filter(Boolean).join('/');if(paths.includes(selectedPath))path=selectedPath;}
    if(path){
      const [group,leaf]=path.split('/'),f=taxonomy.menus?.[r.kind]?.find(node=>node.id===group);
      if(f)nav.append(localLink(f.name,url({tipo:r.kind,categoria:group}),'crumb'));
      const sub=f?.children?.find(node=>node.id===leaf);
      if(sub)nav.append(localLink(sub.name,url({tipo:r.kind,categoria:group,subtipo:leaf}),'crumb'));
    }
  }
  function renderDetails(r) {
    const body=$('detail-body');body.replaceChildren();
    const target=listReturn() || url({tipo:r.kind});
    breadcrumbs(r,target);
    const rawLevel=params().get('nivel');
    const level=r.kind==='skill' && /^[1-9]\d{0,3}$/.test(rawLevel || '')?Number(rawLevel):null;
    const imageInfo=window.AdenIcons?.info?.(r.version,r.kind,r.id,level ?? undefined);
    const variant=level && imageInfo?.name && normalize(imageInfo.name)!==normalize(r.name)?imageInfo.name:'';
    const pageName=variant || displayName(r);
    const header=tag('header','sheet-head'),name=tag('h1','',pageName);
    name.id='detail-name';name.tabIndex=-1;
    const stack=tag('div','sheet-title');stack.append(tag('div','eyebrow',label(version)+' · '+kinds[r.kind][1]),name);
    const info=['ID '+r.id];
    if(variant)info.push(displayName(r));
    if(level!=null)info.push('Skill level '+level);
    else if(r.level!=null && r.level!=='')info.push('Level '+r.level);
    if(r.region)info.push(r.region);
    stack.append(tag('p','sheet-meta',info.join(' · ')));
    const picture=icon(r,'hero-mark',level ?? undefined);
    if(picture.classList.contains('class-portrait'))stack.append(tag('p','image-origin',picture.title));
    else if(imageInfo && ['raca','papel'].includes(imageInfo.type))stack.append(tag('p','image-origin',text(imageInfo.label)));
    else if(picture.classList.contains('emblema-do-catalogo'))stack.append(tag('p','image-origin',picture.title));
    header.append(picture,stack);body.append(header);
    if(r.summary)body.append(tag('p','detail-summary',factsText(r.summary)));
    const recordLinks=(Array.isArray(r.links)?r.links:[]).filter(ref=>kinds[ref?.kind] && ref.id!=null);
    const trade=recordLinks.filter(ref=>ref.section==='trade');
    const craft=recordLinks.filter(ref=>ref.section==='craft');
    const skills=recordLinks.filter(ref=>ref.kind==='skill' && !['trade','craft'].includes(ref.section));
    const other=recordLinks.filter(ref=>ref.kind!=='skill' && !(r.kind==='quest' && !archiveMode && ref.kind==='class') && !['trade','craft'].includes(ref.section));
    const sets=r.kind==='item'?editionTax().sets?.[r.id] || []:[];
    const itemGuide=r.kind==='item' && !archiveMode;
    const tabs=[['overview','Overview']];
    if(itemGuide){
      tabs.push(['obtain','How to obtain']);
      if(tab==='drop')tab='obtain';
    }else if(['npc','item'].includes(r.kind))tabs.push(['drop','Drop / Spoil']);
    if(r.kind==='npc' || r.coords?.length)tabs.push(['spawn-points','Spawn Points']);
    if(skills.length)tabs.push(['skills','Skills']);
    if(trade.length)tabs.push(['trade','Trade']);
    if(craft.length)tabs.push(['crafting','Crafting']);
    if(sets.length)tabs.push(['armor-sets','Armor Sets']);
    if(other.length)tabs.push(['related','Related']);
    if(!tabs.some(([k])=>k===tab))tab='overview';
    const nav=tag('nav','sheet-tabs');nav.setAttribute('aria-label','Record sections');
    for(const [k,name] of tabs){
      const next=recordURL(version,r.kind,r.id,{aba:k==='overview'?'':k,alvo:params().get('alvo'),nivel:level});
      nav.append(selected(localLink(name,next,'sheet-tab'),k===tab));
    }
    body.append(nav);
    const grid=tag('div','sheet-grid'),details=tag('div','sheet-panel'),aside=tag('aside','sheet-aside');
    const views={obtain:()=>window.AdenAcquisition.render(r,{
      loot:linksFor(r),find:(kind,id)=>index.get(key(r.version,kind,id)),
      displayName,relatedRow,batched,factsText,section,tag
    }),drop:()=>lootPanel(r),'spawn-points':()=>window.AdenSpawnMap.render(r,version),skills:()=>relatedPanel('Skills',skills),
      trade:()=>relatedPanel('Trade',trade),crafting:()=>relatedPanel('Crafting',craft),'armor-sets':()=>setsPanel(sets),
      related:()=>relatedPanel('Related records',other)};
    if(tab==='overview'){
      if(itemGuide)details.append(localLink('How to obtain '+displayName(r)+' →',recordURL(version,'item',r.id,{aba:'obtain'}),'side-link obtain-link'));
      const panel=section(level?'Base skill parameters':'Parameters');const table=facts(r);panel.append(table.children.length?table:tag('p','statusline','No parameters are recorded for this entry in this chronicle.'));
      details.append(panel);
      if(r.kind==='class' && !archiveMode)panel.append(localLink('Browse quests for this class →',url({tipo:'quest',class:r.id}),'side-link'));
      if(r.kind==='quest') {
        const requirements=window.AdenQuestFilters.details(version,r.id,id=>localLink(displayName(index.get(key(version,'class',id))),recordURL(version,'class',id),'crumb'));
        if(requirements)details.append(requirements);
      }
    }else details.append(views[tab]());
    if(r.kind==='item'){
      const card=tag('section','journal-card');card.append(tag('span','journal-icon'),tag('h2','','Hunting Journal'),goalForm(r,params().get('alvo')));aside.append(card);
    }else if(r.kind==='npc' && linksFor(r).length){
      const card=tag('section','journal-card');card.append(tag('span','journal-icon'),tag('h2','','Plan your hunt'),tag('p','','Choose an item dropped by this monster to track it in your journal.'),localLink('View drops →',recordURL(version,r.kind,r.id,{aba:'drop'}),'side-link'));aside.append(card);
    }
    const back=localLink('← Back to results',target,'back-list');aside.append(back);
    grid.append(details,aside);body.append(grid);
    document.title=pageName+' · '+label(version)+' · Aden Library';
  }
  function listReturn(){
    const value=history.state?.adenList;
    if(typeof value!=='string')return null;
    try{const u=new URL(value);if(u.origin===location.origin && u.pathname===location.pathname)return u.href;}catch{}
    return null;
  }
  const TRAIL='aden.biblioteca.exploracao.v1';
  let visits={};
  try{visits=JSON.parse(localStorage.getItem(TRAIL) || '{}') || {};}catch{}
  function recordVisit(r) {
    const old=Array.isArray(visits[version])?visits[version]:[];
    visits[version]=[{kind:r.kind,id:String(r.id)},...old.filter(x=>x.kind!==r.kind || x.id!==String(r.id))].slice(0,5);
    try{localStorage.setItem(TRAIL,JSON.stringify(visits));}catch{}
  }
  function showTrail() {
    const entries=(Array.isArray(visits[version])?visits[version]:[]).map(x=>index.get(key(version,x.kind,x.id))).filter(Boolean);
    $('trail').hidden=!entries.length;$('trail-count').textContent='Last viewed in '+label(version)+'.';
    const wrap=$('trail-links');wrap.replaceChildren();
    for(const r of entries.slice(0,3)){
      const a=localLink('',recordURL(version,r.kind,r.id),'trail-entry');
      a.append(icon(r,'small-mark'),tag('span','',displayName(r)));wrap.append(a);
    }
  }
  function updateJournal() {
    const visibleGoals=goals.filter((g)=>versions.has(g.version));
    const nav=$('nav-count');nav.textContent=format.format(visibleGoals.length);nav.hidden=!visibleGoals.length;
    const summary=$('journal-summary');summary.replaceChildren();
    const viable=goals.filter((g)=>g.version===version);
    const pending=viable.find((g)=>g.done<g.target), sample=pending || viable[0];
    if (!sample) summary.append(tag('p','','Save an item and set a target quantity to track your hunt.'));
    else {
      const ir=index.get(key(sample.version,'item',sample.item));
      summary.append(tag('p','',ir ? displayName(ir) : text(sample.name) || 'Item '+sample.item));const prog=tag('progress');
      prog.max=sample.target;prog.value=Math.min(sample.done,sample.target);prog.setAttribute('aria-label','Hunt progress');
      summary.append(prog,tag('p','statusline',format.format(sample.done)+' of '+format.format(sample.target)+(sample.target===1?' unit':' units')));
    }
    const area=$('journal-list');area.replaceChildren();$('storage-warning').hidden=canSave;
    if (!visibleGoals.length) {area.append(empty('Your journal is empty','Open an item and choose “Add to journal” to start your first hunt.'));return;}
    for (const g of visibleGoals) {
      const found=index.get(key(g.version,'item',g.item));const card=tag('article','goal-card');
      card.append(tag('div','eyebrow',label(g.version)),tag('h3','',found ? displayName(found) : text(g.name) || 'Item '+g.item));
      const targetNPC=g.npc != null ? index.get(key(g.version,'npc',g.npc)) : null;
      if(targetNPC)card.append(tag('p','statusline',displayName(targetNPC)));
      const p=tag('progress');p.max=g.target;p.value=Math.min(g.done,g.target);p.setAttribute('aria-label','Progress for '+(found ? displayName(found) : text(g.name) || 'item'));
      const remain=Math.max(0,g.target-g.done);
      card.append(p,tag('p','statusline',remain?format.format(remain)+(remain===1?' unit':' units')+' remaining.':'Goal complete.'));
      const form=tag('form','goal-forms'), done=numberField('Collected',g.done,0), target=numberField('Target quantity',g.target,1);
      const save=tag('button','gold-button','Save');save.type='submit';form.append(done.lab,target.lab,save);
      form.addEventListener('submit',(e)=>{e.preventDefault();if(!integer(done.field.value)||!integer(target.field.value,1))return;g.done=Number(done.field.value);g.target=Number(target.field.value);persist();notice(canSave?'Progress saved.':'Progress saved for this session.');});
      card.append(form);
      if (found || lazy && versions.has(g.version))card.append(localLink('View item',recordURL(g.version,'item',g.item),'subtle'));
      card.append(button('Remove goal','subtle',()=>{goals=goals.filter((v)=>goalId(v)!==goalId(g));persist();notice('Goal removed from journal.');}));
      area.append(card);
    }
  }
  async function loadEdition(id){
    if(loadedVersion===id && loadStatus==='ready')return true;
    const ticket=++loadTicket;
    loadStatus='loading';active=null;
    index.clear();byVersion.clear();relations.clear();groupMembers.clear();
    loadedVersion=null;
    try{
      const part=lazy?await data.loadVersion(id):data;
      if(ticket!==loadTicket || version!==id)return false;
      if(!part || !Array.isArray(part.records))throw new Error('Chronicle data unavailable');
      if(!archiveMode)await Promise.all([window.AdenDetalhes?.integrar(id,part),window.AdenAcquisition.load(id)]);
      if(ticket!==loadTicket || version!==id)return false;
      const questFacts=taxonomy.editions?.[id]?.questFacts;
      if(questFacts)for(const r of part.records){
        if(r.kind!=='quest')continue;
        const q=questFacts[r.id];if(!q)continue;
        if(q.level>0)r.level=q.level;
        const facts=r.facts ??= {};
        if(typeof q.party==='boolean')facts['Modalidade']=q.party?'Em grupo':'Solo';
        if(typeof q.repeatable==='boolean')facts['Repetível']=q.repeatable?'Sim':'Não';
      }
      buildIndex(part,id);
      window.AdenQuestFilters.prepare(id,part.records,taxonomy.editions?.[id] || {});
      loadedVersion=id;loadStatus='ready';return true;
    }catch{
      if(ticket===loadTicket)loadStatus='error';
      return false;
    }
  }
  function setScreen(name){
    screen=name;
    for(const [s,id] of Object.entries({catalogo:'explore',ficha:'detail',diario:'journal'}))$(id).hidden=s!==name;
    for(const [id,on] of [['nav-atlas',['catalogo','ficha'].includes(name)],['nav-journal',name==='diario']]){
      $(id).classList.toggle('active',on);if(on)$(id).setAttribute('aria-current','page');else $(id).removeAttribute('aria-current');
    }
  }
  function readRoute(){
    const p=new URLSearchParams(location.search);
    const legacy=new URLSearchParams(location.hash.slice(1));
    if(legacy.has('v') || legacy.has('cronica')){
      if(!legacy.has('acervo') && p.has('acervo'))legacy.set('acervo',p.get('acervo'));
      return legacy;
    }
    return p;
  }
  function focusRoute(name,how,restoreY){
    if(how==='restore' && Number.isFinite(restoreY)){window.scrollTo({top:restoreY,behavior:'instant'});return;}
    if(!how)return;
    const target=name==='ficha'?'detail-name':name==='diario'?'journal-title':how==='list'?'catalogo':'hero-title';
    const el=$(target);
    if(how==='list' && name==='catalogo')$('catalogo').scrollIntoView({block:'start',behavior:'instant'});
    else window.scrollTo({top:0,behavior:'instant'});
    if(el && el!==document.activeElement){if(!el.hasAttribute('tabindex'))el.tabIndex=-1;el.focus({preventScroll:true});}
  }
  async function fromLocation(how='',restoreY) {
    const ticket=++routeTicket,p=readRoute();
    const v=p.get('cronica') || p.get('v');version=versions.has(v)?v:editionIds[0];
    $('version').value=version;$('version').title=label(version);$('hero-edition').textContent=label(version);
    const k=p.get('tipo');
    const globalQuery=(!k || k==='all' || k==='search') && Boolean(p.get('q')?.trim());
    category=Object.hasOwn(kinds,k)?k:globalQuery?'search':'item';
    family=p.get('categoria') || '';subtype=p.get('subtipo') || '';subgroup=p.get('grupo') || '';
    skillClass=category==='skill' && family==='racas' && subtype?p.get('classe') || '':'';
    gradeFilter=hasGrades(category,family) && ['none','d','c','b','a','s'].includes(p.get('grau'))?p.get('grau'):'';
    page=Math.max(1,Number.parseInt(p.get('p'),10) || 1);
    $('query').value=p.get('q') || '';$('minlevel').value=p.get('min') || '';$('maxlevel').value=p.get('max') || '';
    const methods=archiveMode || category==='npc'?['drop','spoil']:['drop','spoil','shop','exchange','craft','quest'];
    $('method').value=['item','npc','search'].includes(category) && methods.includes(p.get('method'))?p.get('method'):'';
    const name=p.has('ficha')?'ficha':p.get('tela')==='diario'?'diario':'catalogo';
    const requestedTab=p.get('aba');
    tab=Object.hasOwn(legacyTabs,requestedTab)?legacyTabs[requestedTab]:requestedTab || 'overview';
    active=null;
    if(k==='all' || Object.hasOwn(legacyTabs,requestedTab) || p.get('tela')==='guia'){
      if(tab==='overview')p.delete('aba');
      else if(requestedTab)p.set('aba',tab);
      if(p.get('tela')==='guia')p.delete('tela');
      if(k==='all'){if(globalQuery)p.delete('tipo');else p.set('tipo','item');}
      const canonical=new URL(location.href);
      if(location.hash.includes('='))canonical.hash=p.toString();
      else canonical.search=p.toString();
      try{history.replaceState(history.state,'',canonical.href);}catch{}
    }
    setScreen(name);
    $('home').href=url({});$('nav-atlas').href=listReturn() || url({tipo:'item'});
    $('back-catalog').href=$('nav-atlas').href;
    $('nav-journal').href=$('open-journal').href=url({tela:'diario'});
    if(loadedVersion!==version){
      if(name==='catalogo'){loadStatus='loading';renderList();}
      if(name==='ficha'){$('breadcrumbs').replaceChildren();$('detail-body').replaceChildren(empty('Opening entry…',label(version)));}
    }
    const ready=await loadEdition(version);
    if(ticket!==routeTicket)return;
    if(!ready){
      if(screen==='ficha'){
        const box=empty('Could not load this entry','This chronicle could not be opened. Please try again.');
        box.append(button('Try again','outline-button',()=>fromLocation(how)));$('detail-body').replaceChildren(box);
      }else if(screen==='catalogo')renderList();
      else {const box=empty('Could not load this chronicle','Try loading the chronicle files again.');box.append(button('Try again','outline-button',()=>fromLocation(how)));$('journal-list').replaceChildren(box);}
      return;
    }
    updateJournal();
    if(name==='catalogo'){
      updateFilters();showTrail();
      const f=familyName(),sub=f?.children?.find(c=>c.id===subtype);
      document.title=[sub?.name || f?.name || kinds[category]?.[0] || 'Search results',label(version),'Aden Library'].join(' · ');
    }else if(name==='ficha'){
      active=index.get(key(version,p.get('ficha'),p.get('id')));
      if(active){renderDetails(active);recordVisit(active);}
      else{
        $('breadcrumbs').replaceChildren();
        const box=empty('Entry not found','This ID does not appear in this chronicle.');box.firstChild.id='detail-name';
        box.append(localLink('Browse the catalog',url({tipo:'item'}),'side-link'));$('detail-body').replaceChildren(box);document.title='Entry not found · Aden Library';
      }
    }
    else document.title='Hunting Journal · Aden Library';
    focusRoute(name,how,restoreY);
  }
  let timer;
  function navigate(href,{replace=false,how='page'}={}){
    clearTimeout(timer);
    const target=new URL(href,location.href);
    const prior=history.state || {};
    const wasList=screen==='catalogo';
    const state={adenList:wasList?location.href:listReturn()};
    if(target.href===location.href){if(how)focusRoute(screen,how);return;}
    try{
      if(!replace)history.replaceState({...prior,adenY:window.scrollY},'',location.href);
      history[replace?'replaceState':'pushState'](state,'',target.href);
    }catch{
      if(location.protocol!=='file:'){location.assign(target.href);return;}
      const fallback=new URL(location.href);fallback.hash=target.search.slice(1);
      if(replace)location.replace(fallback.href);else location.assign(fallback.href);
      return;
    }
    fromLocation(how);
  }
  const narrow=window.matchMedia('(max-width:650px)');
  function versionOptions(){
    const compact={c4:'C4 · Scions',interlude:'C6 · Interlude',classic:'Talking Island','classic-dion':'Dion'};
    const select=$('version');select.replaceChildren();
    for(const [v,name] of versions){const o=new Option(narrow.matches?compact[v] || name:name,v);o.title=name;select.append(o);}
    select.value=version;
  }
  versionOptions();narrow.addEventListener('change',versionOptions);
  document.addEventListener('click',event=>{
    const a=event.target.closest?.('a[data-route]');
    if(!a || event.defaultPrevented || event.button!==0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || a.target==='_blank')return;
    event.preventDefault();
    const newParams=new URL(a.href).searchParams;
    const inSheet=screen==='ficha' && active && newParams.get('ficha')===active.kind && newParams.get('id')===String(active.id);
    const how=inSheet?'tabs':a.closest('.types,.family-links,.pager,.breadcrumbs,.filters') || a.id==='back-catalog' || a.classList.contains('back-list')?'list':'page';
    navigate(a.href,{how:how==='tabs'?'':how});
    if(inSheet)requestAnimationFrame(()=>document.querySelector('.sheet-tab[aria-current]')?.focus({preventScroll:true}));
  });
  $('version').addEventListener('change',e=>{
    const p=readRoute();const query=Object.fromEntries(p);delete query.v;delete query.grupo;delete query.p;delete query.alvo;
    navigate(url({...query,cronica:e.target.value}),{how:screen==='catalogo'?'list':'page'});
  });
  $('subtype').addEventListener('change',e=>navigate(listURL({subtipo:e.target.value,classe:'',p:''}),{how:''}));
  $('skill-class').addEventListener('change',e=>navigate(listURL({classe:e.target.value,p:''}),{how:''}));
  $('grade').addEventListener('change',e=>navigate(listURL({grau:e.target.value,p:''}),{how:''}));
  $('group-filter').addEventListener('click',()=>navigate(listURL({grupo:'',p:''}),{how:'list'}));
  const changeInput=()=>navigate(listURL({p:''}),{replace:true,how:''});
  $('query').addEventListener('input',()=>{clearTimeout(timer);timer=setTimeout(()=>navigate(searchURL(),{replace:true,how:''}),170);});
  for(const id of ['minlevel','maxlevel'])$(id).addEventListener('input',()=>{clearTimeout(timer);timer=setTimeout(changeInput,170);});
  $('method').addEventListener('change',()=>navigate(listURL({p:''}),{how:''}));
  $('search-form').addEventListener('submit',e=>{e.preventDefault();navigate(searchURL(),{how:'list'});});
  window.addEventListener('popstate',event=>{clearTimeout(timer);fromLocation('restore',event.state?.adenY);});
  window.addEventListener('hashchange',()=>{if(location.hash.includes('='))fromLocation();});
  const initial=readRoute();
  const filteredList=!initial.has('ficha') && !initial.has('tela') && ['tipo','categoria','subtipo','q','p','grupo','race','class'].some(key=>initial.has(key));
  fromLocation(filteredList?'list':'');
})();
