(() => {
  'use strict';
  const data = window.PRELUDE_DATA || {};
  const $ = (id) => document.getElementById(id);
  const kinds = {
    all: ['Tudo', 'Todos'], item: ['Itens', 'Item'],
    npc: ['NPCs e monstros', 'NPC / monstro'], skill: ['Habilidades', 'Habilidade'],
    quest: ['Quests', 'Quest'], class: ['Classes', 'Classe']
  };
  const defaultNames = {c4: 'C4', interlude: 'C6 · Interlude', classic: 'Classic'};
  const lazy=typeof data.loadVersion==='function';
  const records = Array.isArray(data.records) ? data.records : [];
  const supplied = Array.isArray(data.versions) ? data.versions : [];
  const playable = ['c4', 'interlude'];
  const archived = ['classic', 'classic-dion'];
  const previousEdition = new URLSearchParams(location.search).get('cronica') || new URLSearchParams(location.hash.slice(1)).get('v');
  const archiveMode = new URLSearchParams(location.search).get('acervo') === 'classic' || archived.includes(previousEdition);
  const editionIds = archiveMode ? archived : playable;
  const editionNames = new Map(supplied.map((v) => typeof v === 'string' ? [v, defaultNames[v] || v] : [String(v.id), v.name || v.id]));
  const versions = new Map(editionIds.map((id) => [id, editionNames.get(id) || defaultNames[id] || id]));
  if (archiveMode) {
    $('other-catalog').href = 'index.html';
    $('other-catalog').textContent = 'Voltar à biblioteca C4 e C6';
  }
  const label = (v) => versions.get(v) || String(v || '');
  const normalize = (v) => String(v ?? '').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
  const format = new Intl.NumberFormat('pt-BR');
  const compare = new Intl.Collator('pt-BR', {sensitivity:'base', numeric:true});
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
      for (const k of [key(l.version,'item',l.item),key(l.version,'npc',l.npc)]) {
        if (!relations.has(k)) relations.set(k,[]);
        relations.get(k).push(l);
      }
    }
  }
  const itemKey = (r) => key(r.version,r.kind,r.id);
  const linksFor = (r) => relations.get(itemKey(r)) || [];
  const sourceArray=(value)=>Array.isArray(value)?value:Object.entries(value || {}).map(([id,v])=>typeof v==='string'?{id,url:v}:{...v,id});
  let sourceList=sourceArray(data.sources), navigation=data.navigation || [];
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
  function validURL(value) {
    try {
      const link=new URL(String(value));
      return ['http:','https:'].includes(link.protocol) ? link.href : '';
    } catch {return '';}
  }
  function anchor(title,href,css) {
    const url=validURL(href);
    if (!url) return tag('span',css,title);
    const a=tag('a',css,title);
    a.href=url;a.target='_blank';a.rel='noopener noreferrer';return a;
  }
  function section(title) {
    const el=tag('section','detail-section');el.append(tag('h3','',title));return el;
  }
  function factsText(val,depth=0) {
    if (val == null) return '';
    if (typeof val==='boolean') return val ? 'Sim' : 'Não';
    if (Array.isArray(val)) return val.map((x)=>factsText(x,depth+1)).filter(Boolean).join(' · ');
    if (typeof val==='object') return depth<5 ? Object.entries(val).map(([k,v])=>k+' — '+factsText(v,depth+1)).join('\n') : '';
    return String(val);
  }
  function sourceData(input) {
    if (!input) return null;
    if (typeof input==='object') return input;
    return sourceList.find((o)=>o?.id===input || o?.name===input) || {label:validURL(input) ? new URL(input).hostname : input,url:validURL(input)};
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
  let version=editionIds[0], category='all', family='', subtype='', subgroup='', skillClass='', gradeFilter='', page=1;
  let active=null, screen='catalogo', visibleRecords=[], routeTicket=0, tab='geral';
  const limit=20;
  const taxonomy=window.ADEN_TAXONOMY || {menus:{},editions:{}};
  const params=()=>readRoute();
  function url(values={}) {
    const u=new URL(location.href);
    u.search='';u.hash='';
    if(archiveMode)u.searchParams.set('acervo','classic');
    u.searchParams.set('cronica',values.cronica || version);
    for(const [k,v] of Object.entries(values)) if(k!=='cronica' && v!=='' && v!=null)u.searchParams.set(k,v);
    return u.href;
  }
  function filters() {
    return {tipo:category,categoria:family,subtipo:subtype,grupo:subgroup,classe:skillClass,grau:gradeFilter,q:$('query').value.trim(),min:$('minlevel').value,max:$('maxlevel').value,method:$('method').value,p:page>1?page:''};
  }
  const listURL=(updates={})=>url({...filters(),...updates});
  function recordURL(v,kind,id,extras={}) {return url({cronica:v,ficha:kind,id,...extras});}
  function localLink(title,href,css) {
    const a=tag('a',css,title);a.href=href;a.dataset.route='';return a;
  }
  const emblemLabels=['Habitante','Monstro','Chefe','Comércio','Guarda','Portal','Local','Objeto',
    'Missão','Classe','Arma','Armadura','Joia','Receita','Material','Habilidade',
    'Classe humana','Classe élfica','Classe dos elfos negros','Classe orc','Classe dos anões',
    'Missão em grupo','Missão repetível','Mudança de classe'];
  function npcRole(r){
    const type=normalize(r.facts?.Tipo || '');
    if(/effectpoint/.test(type))return ['Ponto de efeito',6];
    if(/tower|artefact|holything|christmastree|deco/.test(type))return ['Objeto de cenário',6];
    if(/chest|gourd/.test(type))return ['Objeto',7];
    if(/grandboss|grande chefe|raid.?boss/.test(type))return ['Chefe',2];
    if(/merchant|mercador|warehouse|auction|blacksmith/.test(type))return ['Comerciante',3];
    if(/teleport|gatekeeper/.test(type))return ['Guardião de portal',5];
    if(/guard|doorman/.test(type))return ['Guarda',4];
    if(/trainer|instrutor|master|priest/.test(type))return ['Instrutor ou mestre',0];
    if(/monster|monstro|minion|beast|mob|invader/.test(type))return ['Monstro',1];
    if(/pet|mascote|summon|invoca/.test(type))return ['Criatura',1];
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
    return /\p{L}/u.test(raw) ? raw : '';
  }
  function displayName(r){
    const name=catalogName(r);
    if(name)return name;
    let role=kinds[r.kind]?.[1] || 'Registro';
    if(r.kind==='npc')role=npcRole(r)[0];
    if(r.kind==='item'){
      const id=emblemId(r);
      if([10,11,12,13,14].includes(id))role=emblemLabels[id];
    }
    return role+' sem nome · ID '+r.id;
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
    if(window.AdenIcons?.apply(el,r.version,r.kind,r.id,level)){
      const desc=window.AdenIcons.info?.(r.version,r.kind,r.id,level);
      el.title=desc?.label || 'Ícone do jogo';
    }else{
      const id=emblemId(r);
      el.classList.add('emblema-do-catalogo');
      el.style.backgroundPosition=(id%4)*100/3+'% '+Math.floor(id/4)*100/5+'%';
      el.title='Emblema da biblioteca · '+emblemLabels[id];
    }
    return el;
  }
  function editionTax(){return taxonomy.editions?.[version] || {};}
  const membership=(r)=>editionTax()[r.kind]?.[r.id] || [];
  function families(){return archiveMode?[]:(taxonomy.menus?.[category==='all'?'item':category] || []);}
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
  function renderControls() {
    const types=$('types');types.replaceChildren();
    for(const [id,k] of Object.entries(kinds)) {
      types.append(selected(localLink(k[0],url({tipo:id,q:$('query').value.trim()}),'chip'),category===id));
    }
    const options=families(), counts=countsForCategory(), chosen=familyName();
    const familiesEl=$('families');familiesEl.replaceChildren();
    $('facets').hidden=!options.length;
    $('family-label').textContent=category==='all'?'Explorar itens':'Categoria';
    if(options.length){
      if(category!=='all')familiesEl.append(selected(localLink('Todas',listURL({categoria:'',subtipo:'',classe:'',grupo:'',p:''}),'family'),!family));
      for(const f of options)familiesEl.append(selected(localLink(f.name,listURL({tipo:category==='all'?'item':category,categoria:f.id,subtipo:'',classe:'',grau:hasGrades('item',f.id)?gradeFilter:'',grupo:'',p:''}),'family'),family===f.id));
    }
    const select=$('subtype');select.replaceChildren();const children=chosen?.children || [];
    $('subtypes').hidden=!children.length;
    if(children.length) {
      select.append(new Option('Todas em '+chosen.name,''));
      for(const c of children){
        const n=counts.get(family+'/'+c.id) || 0;
        select.append(new Option(c.name+' ('+format.format(n)+')',c.id));
      }
      select.value=subtype;
    }
    const withClasses=category==='skill' && family==='racas' && Boolean(subtype);
    $('skill-classes').hidden=!withClasses;
    if(withClasses){
      const select=$('skill-class');select.replaceChildren(new Option('Todas as classes',''));
      for(const record of byVersion.get(version) || [])if(record.kind==='class' && membership(record).includes('racas/'+subtype))select.append(new Option(record.name,record.id));
      select.value=skillClass;
    }
    $('grade-field').hidden=!hasGrades(category,family);$('grade').value=gradeFilter;
    $('level-fields').hidden=['item','class'].includes(category);
    $('method-field').hidden=!['all','item','npc'].includes(category);
    $('group-filter').hidden=!subgroup;$('group-filter').textContent=subgroup+' ×';
    $('clear').hidden=!($('query').value || $('minlevel').value || $('maxlevel').value || $('method').value || gradeFilter || family || subgroup);
    $('clear').href=url({tipo:category});
    $('query').placeholder=category==='all'?'Buscar item, monstro, classe…':'Buscar em '+kinds[category][0].toLocaleLowerCase('pt-BR')+'…';
  }
  function updateFilters() {
    const {q,min,max,method}=filters();
    const words=normalize(q).split(/\s+/).filter(Boolean);
    const minNum=min==='' ? -Infinity : Number(min),maxNum=max==='' ? Infinity : Number(max);
    const members=subgroup && groupMembers.get(key(version,category,subgroup));
    const path=family+(subtype?'/'+subtype:'');
    visibleRecords=(byVersion.get(version)||[]).filter(r=>{
      if(category!=='all' && r.kind!==category)return false;
      if(gradeFilter && editionTax().grades?.[r.id]!==gradeFilter)return false;
      if(subgroup && !members?.has(r))return false;
      if(skillClass && !(r.links || []).some(ref=>ref.kind==='class' && String(ref.id)===skillClass))return false;
      if(family && !membership(r).some(p=>p===path || (!subtype && p.startsWith(path+'/'))))return false;
      if(words.length && !words.every(word=>searchText.get(r).includes(word)))return false;
      if(min!=='' || max!==''){
        const levels=String(r.level ?? '').match(/\d+/g);if(!levels)return false;
        const low=Number(levels[0]),high=Number(levels[1] || low);
        if(maxNum<minNum || high<minNum || low>maxNum)return false;
      }
      return !method || linksFor(r).some(l=>normalize(l.method)===method);
    });
    if(q){
      const needle=normalize(q);
      const rank=r=>String(r.id)===needle || normalize(displayName(r))===needle ? 0 : normalize(displayName(r)).startsWith(needle)?1:2;
      visibleRecords.sort((a,b)=>rank(a)-rank(b));
    }
    renderControls();renderList();
  }
  function empty(title,txt) {
    const box=tag('div','empty');box.append(tag('h3','',title),tag('p','',txt));return box;
  }
  function renderList() {
    const results=$('results'),pager=$('pager');pager.replaceChildren();
    if(loadStatus!=='ready'){
      $('total').textContent=label(version);$('current-range').textContent='';
      const failed=loadStatus==='error';
      const box=empty(failed?'A edição não carregou':'Abrindo a biblioteca…',failed?'Verifique sua conexão ou os arquivos locais desta crônica.':label(version));
      if(failed)box.append(button('Tentar novamente','outline-button',()=>fromLocation()));
      results.replaceChildren(box);return;
    }
    const count=visibleRecords.length,pages=Math.max(1,Math.ceil(count/limit));
    page=Math.max(1,Math.min(page,pages));const start=(page-1)*limit;
    const chosen=familyName(), leaf=chosen?.children?.find(c=>c.id===subtype);
    $('total').textContent=format.format(count)+(count===1?' registro':' registros')+' · '+(leaf?.name || chosen?.name || label(version));
    $('current-range').textContent=count>limit ? format.format(start+1)+'–'+format.format(Math.min(count,start+limit)) : '';
    const out=document.createDocumentFragment();
    if(!count){
      const absent=family && !(countsForCategory().get(family+(subtype?'/'+subtype:''))>0);
      const box=empty(absent?'Sem registros nesta crônica':'Nenhum resultado',absent?'O acervo de '+label(version)+' não traz registros nesta categoria.':'Experimente outro nome ou ajuste os filtros.');
      box.append(localLink('Voltar a '+kinds[category][0],url({tipo:category}),'side-link'));out.append(box);
    }
    for(const r of visibleRecords.slice(start,start+limit)){
      const row=localLink('',recordURL(version,r.kind,r.id),'record-row');
      const center=tag('span','record-main');const meta=[kinds[r.kind][1]];
      if(r.level!=null && r.level!=='')meta.push('Nível '+r.level);
      if(r.region)meta.push(r.region);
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
      const prev=page>1?localLink('← Anterior',listURL({p:page-1>1?page-1:''}),'page-button'):tag('span','page-button disabled','← Anterior');
      const next=page<pages?localLink('Próxima →',listURL({p:page+1}),'page-button'):tag('span','page-button disabled','Próxima →');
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
      const lab=tag('label','goal-choice','Alvo da caça');choice=tag('select');
      const any=tag('option','','Qualquer monstro');any.value='';choice.append(any);
      for (const n of Array.from(locations.values()).sort(compareRecords)) {
        const opt=tag('option','',displayName(n)+(n.level!=null && n.level!==''?' · nível '+n.level:''));opt.value=String(n.id);choice.append(opt);
      }
      choice.value=String(npc ?? prev?.npc ?? '');lab.append(choice);form.append(lab);
    }
    const {lab,field}=numberField('Meta de unidades',prev?.target||1,1);
    const add=tag('button','gold-button',prev?'Atualizar meta':'Adicionar ao diário');add.type='submit';
    const result=tag('span','statusline',prev?'Já está no diário':'');result.setAttribute('role','status');
    form.append(lab,add,result);
    form.addEventListener('submit',(event)=>{
      event.preventDefault();if (!integer(field.value,1))return;
      addGoal(r,Number(field.value),choice?.value || undefined);
      add.textContent='Atualizar meta';result.textContent=canSave?'Meta salva no diário.':'Meta disponível apenas nesta sessão.';
    });
    return form;
  }
  function batched(entries,build,size=24) {
    const wrap=tag('div','batch'),rows=tag('div');let offset=0;
    const more=button('Mostrar mais','tiny-button',append);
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
    let name=typeof title==='string'?title.trim():'';
    if(hasVariant)name=variantName+' · nv. '+level;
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
    const dl=tag('dl','facts');
    for(const [k,v] of Object.entries(values))if(v!=null && v!=='')dl.append(tag('dt','',k),tag('dd','',factsText(v)));
    return dl;
  }
  function lootPanel(r) {
    const box=section(r.kind==='item'?'Onde obter':'Itens obtidos');
    const items=linksFor(r), fromNPC=r.kind==='npc';
    if(!items.length){box.append(tag('p','statusline','Nenhum drop ou spoil registrado para esta ficha em '+label(version)+'.'));return box;}
    box.append(batched(items,entry=>{
      const id=fromNPC?entry.item:entry.npc,k=fromNPC?'item':'npc';
      const descr=[normalize(entry.method)==='spoil'?'Spoil':'Drop'];
      if(entry.chance!=null && entry.chance!=='')descr.push(factsText(entry.chance));
      if(entry.quantity!=null && entry.quantity!=='')descr.push('Qtd. '+factsText(entry.quantity));
      return relatedRow(version,k,id,null,descr.join(' · '),fromNPC?{alvo:r.id}:{});
    }));return box;
  }
  function coordsPanel(r) {
    const panel=section('Pontos de aparição'),points=r.coords || [];
    if(!points.length)panel.append(tag('p','statusline','O acervo desta crônica não informa coordenadas para este registro.'));
    else panel.append(batched(points,(point)=>{
      const parts=Array.isArray(point)?point:[point.x,point.y,point.z];
      const line=tag('div','coordinate');
      for(const [i,n] of parts.slice(0,3).entries())if(n!=null)line.append(tag('span','','XYZ'[i]+' '+n));
      return line;
    }));
    return panel;
  }
  function relatedPanel(title,refs) {
    const panel=section(title);
    panel.append(batched(refs,ref=>relatedRow(ref.version || version,ref.kind,ref.id,ref.label,kinds[ref.kind][1],{},ref.level)));
    return panel;
  }
  function sources(r) {
    const panel=section('Fonte e referências'),seen=new Set();
    const refs=[...(Array.isArray(r.source)?r.source:[r.source]).map(sourceData),...(r.links || []).filter(it=>!it?.kind)];
    for(const ref of refs.filter(Boolean)){
      const link=typeof ref==='string'?ref:(ref.url || ref.href || '');
      const name=typeof ref==='string'?ref:(ref.label || ref.name || ref.title || link);
      if(name && !seen.has(link || name)){panel.append(anchor(name,link,'source-link'));seen.add(link || name);}
    }
    if(!seen.size)panel.append(tag('p','statusline','A fonte individual não está indicada nesta edição.'));
    const questSource=taxonomy.sources?.[version+'Quests'];
    if(r.kind==='quest' && editionTax().questFacts?.[r.id] && validURL(questSource))panel.append(anchor('La2Wiki · dados da missão',questSource,'source-link'));
    if(!archiveMode && ['item','skill'].includes(r.kind)){
      const credits=tag('a','source-link','Créditos e origem dos ícones');credits.href='acervo/ORIGEM-DOS-ICONES.md';panel.append(credits);
    }
    return panel;
  }
  function setsPanel(sets) {
    const panel=section('Conjuntos de armadura');
    for(const set of sets){
      const group=tag('section','set-block');group.append(tag('h4','',set.name));
      for(const part of set.pieces || [])group.append(relatedRow(version,'item',part.id,part.name,'Peça'));
      for(const effect of set.skills || [])group.append(relatedRow(version,'skill',effect.id,effect.name,'Bônus'));
      panel.append(group);
    }
    return panel;
  }
  function breadcrumbs(r,target) {
    const nav=$('breadcrumbs');nav.replaceChildren();
    nav.append(localLink('Catálogo',url({tipo:'all'}),'crumb'));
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
    if(level!=null)info.push('Nível do vínculo '+level);
    else if(r.level!=null && r.level!=='')info.push('Nível '+r.level);
    if(r.region)info.push(r.region);
    stack.append(tag('p','sheet-meta',info.join(' · ')));
    const picture=icon(r,'hero-mark',level ?? undefined);
    if(imageInfo && ['raca','papel'].includes(imageInfo.type))stack.append(tag('p','image-origin',imageInfo.label));
    else if(picture.classList.contains('emblema-do-catalogo'))stack.append(tag('p','image-origin',picture.title));
    header.append(picture,stack);body.append(header);
    if(r.summary)body.append(tag('p','detail-summary',factsText(r.summary)));
    const recordLinks=(Array.isArray(r.links)?r.links:[]).filter(ref=>kinds[ref?.kind] && ref.id!=null);
    const trade=recordLinks.filter(ref=>ref.section==='trade');
    const craft=recordLinks.filter(ref=>ref.section==='craft');
    const skills=recordLinks.filter(ref=>ref.kind==='skill' && !['trade','craft'].includes(ref.section));
    const other=recordLinks.filter(ref=>ref.kind!=='skill' && !['trade','craft'].includes(ref.section));
    const sets=r.kind==='item'?editionTax().sets?.[r.id] || []:[];
    const tabs=[['geral','Ficha']];
    if(['npc','item'].includes(r.kind))tabs.push(['drop','Drop / Spoil']);
    if(r.kind==='npc' || r.coords?.length)tabs.push(['aparicoes','Aparições']);
    if(skills.length)tabs.push(['habilidades','Habilidades']);
    if(trade.length)tabs.push(['comercio','Comércio']);
    if(craft.length)tabs.push(['producao','Produção']);
    if(sets.length)tabs.push(['conjuntos','Conjuntos']);
    if(other.length)tabs.push(['relacoes','Relacionados']);
    tabs.push(['fontes','Fontes']);
    if(!tabs.some(([k])=>k===tab))tab='geral';
    const nav=tag('nav','sheet-tabs');nav.setAttribute('aria-label','Seções da ficha');
    for(const [k,name] of tabs){
      const next=recordURL(version,r.kind,r.id,{aba:k==='geral'?'':k,alvo:params().get('alvo'),nivel:level});
      nav.append(selected(localLink(name,next,'sheet-tab'),k===tab));
    }
    body.append(nav);
    const grid=tag('div','sheet-grid'),details=tag('div','sheet-panel'),aside=tag('aside','sheet-aside');
    const views={drop:()=>lootPanel(r),aparicoes:()=>coordsPanel(r),habilidades:()=>relatedPanel('Habilidades',skills),
      comercio:()=>relatedPanel('Comércio',trade),producao:()=>relatedPanel('Produção',craft),conjuntos:()=>setsPanel(sets),
      relacoes:()=>relatedPanel('Registros relacionados',other),fontes:()=>sources(r)};
    if(tab==='geral'){
      const panel=section(level?'Parâmetros da ficha-base':'Parâmetros');const table=facts(r);panel.append(table.children.length?table:tag('p','statusline','O acervo desta edição não detalha os parâmetros deste registro.'));
      details.append(panel);
      if(r.detailStatus && ['index','related','level'].includes(r.detailStatus))details.append(tag('p','coverage-note','Os dados desta ficha vêm da listagem da edição. Consulte a aba Fontes para ver a referência.'));
    }else details.append(views[tab]());
    if(r.kind==='item'){
      const card=tag('section','journal-card');card.append(tag('span','journal-icon'),tag('h2','','Diário de caça'),goalForm(r,params().get('alvo')));aside.append(card);
    }else if(r.kind==='npc' && linksFor(r).length){
      const card=tag('section','journal-card');card.append(tag('span','journal-icon'),tag('h2','','Planejar caçada'),tag('p','','Escolha um item deste monstro para acompanhar sua meta no diário.'),localLink('Consultar itens →',recordURL(version,r.kind,r.id,{aba:'drop'}),'side-link'));aside.append(card);
    }
    const back=localLink('← Voltar à lista',target,'back-list');aside.append(back);
    grid.append(details,aside);body.append(grid);
    document.title=pageName+' · '+label(version)+' · Biblioteca de Aden';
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
    $('trail').hidden=!entries.length;$('trail-count').textContent='Últimas fichas visitadas em '+label(version)+'.';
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
    if (!sample) summary.append(tag('p','','Salve um item, defina quantas unidades deseja e acompanhe seu progresso.'));
    else {
      const ir=index.get(key(sample.version,'item',sample.item));
      summary.append(tag('p','',ir ? displayName(ir) : sample.name || 'Item '+sample.item));const prog=tag('progress');
      prog.max=sample.target;prog.value=Math.min(sample.done,sample.target);prog.setAttribute('aria-label','Progresso da caça');
      summary.append(prog,tag('p','statusline',format.format(sample.done)+' de '+format.format(sample.target)+' unidades'));
    }
    const area=$('journal-list');area.replaceChildren();$('storage-warning').hidden=canSave;
    if (!visibleGoals.length) {area.append(empty('Seu diário está vazio','Abra um item no catálogo e use “Adicionar ao diário” para iniciar a primeira caça.'));return;}
    for (const g of visibleGoals) {
      const found=index.get(key(g.version,'item',g.item));const card=tag('article','goal-card');
      card.append(tag('div','eyebrow',label(g.version)),tag('h3','',found ? displayName(found) : g.name || 'Item '+g.item));
      const targetNPC=g.npc != null ? index.get(key(g.version,'npc',g.npc)) : null;
      if(targetNPC)card.append(tag('p','statusline',displayName(targetNPC)));
      const p=tag('progress');p.max=g.target;p.value=Math.min(g.done,g.target);p.setAttribute('aria-label','Progresso de '+(found?.name||g.name||'item'));
      const remain=Math.max(0,g.target-g.done);
      card.append(p,tag('p','statusline',remain?'Faltam '+format.format(remain)+' unidades.':'Meta concluída.'));
      const form=tag('form','goal-forms'), done=numberField('Já consegui',g.done,0), target=numberField('Minha meta',g.target,1);
      const save=tag('button','gold-button','Salvar');save.type='submit';form.append(done.lab,target.lab,save);
      form.addEventListener('submit',(e)=>{e.preventDefault();if(!integer(done.field.value)||!integer(target.field.value,1))return;g.done=Number(done.field.value);g.target=Number(target.field.value);persist();notice(canSave?'Progresso salvo.':'Progresso registrado nesta sessão.');});
      card.append(form);
      if (found || lazy && versions.has(g.version))card.append(localLink('Abrir ficha',recordURL(g.version,'item',g.item),'subtle'));
      card.append(button('Remover meta','subtle',()=>{goals=goals.filter((v)=>goalId(v)!==goalId(g));persist();notice('Meta removida do diário.');}));
      area.append(card);
    }
  }
  async function loadEdition(id){
    if(loadedVersion===id && loadStatus==='ready')return true;
    const ticket=++loadTicket;
    loadStatus='loading';active=null;
    index.clear();byVersion.clear();relations.clear();groupMembers.clear();
    loadedVersion=null;sourceList=sourceArray(data.sources);navigation=[];
    try{
      const part=lazy?await data.loadVersion(id):data;
      if(ticket!==loadTicket || version!==id)return false;
      if(!part || !Array.isArray(part.records))throw new Error('Dados da edição indisponíveis');
      if(!archiveMode)await window.AdenDetalhes?.integrar(id,part);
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
      sourceList=[...sourceArray(part.sources),...sourceArray(data.sources)];
      navigation=[...(part.navigation || []),...(data.navigation || [])];
      loadedVersion=id;loadStatus='ready';return true;
    }catch{
      if(ticket===loadTicket)loadStatus='error';
      return false;
    }
  }
  function setScreen(name){
    screen=name;
    for(const [s,id] of Object.entries({catalogo:'explore',ficha:'detail',diario:'journal',guia:'guide'}))$(id).hidden=s!==name;
    for(const [id,on] of [['nav-atlas',['catalogo','ficha'].includes(name)],['nav-journal',name==='diario'],['nav-guide',name==='guia']]){
      $(id).classList.toggle('active',on);if(on)$(id).setAttribute('aria-current','page');else $(id).removeAttribute('aria-current');
    }
  }
  function renderGuide(){
    const wrap=$('resource-links');wrap.replaceChildren();$('guide-edition').textContent=label(version);
    if(!archiveMode){
      const panel=section('Fontes desta crônica'),unique=new Map();
      for(const raw of sourceList){const href=validURL(raw.url || raw.href);if(href){const host=new URL(href).hostname;if(!unique.has(host))unique.set(host,raw);}}
      for(const [host,r] of unique)panel.append(anchor(r.label || r.name || host,r.url || r.href,'source-link'));
      wrap.append(panel);return;
    }
    const groups=new Map();
    for(const n of navigation){
      if(n.version && n.version!==version)continue;
      const name=n.group || n.section || 'Referências',items=groups.get(name) || [];items.push(n);groups.set(name,items);
    }
    for(const [name,items] of groups){
      const group=tag('details','guide-group');group.append(tag('summary','',name));
      group.append(batched(items,n=>{
        let k=['item','npc','skill','quest'].find(k=>groupMembers.has(key(version,k,n.label)));
        if(k)return localLink(n.label,url({tipo:k,grupo:n.label}),'source-link');
        if(versions.has(n.targetVersion))return localLink(n.label,url({cronica:n.targetVersion}),'source-link');
        return anchor(n.label || n.name || n.url,n.url,'source-link');
      }));
      wrap.append(group);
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
    const target=name==='ficha'?'detail-name':name==='guia'?'guide-title':name==='diario'?'journal-title':how==='list'?'catalogo':'hero-title';
    const el=$(target);
    if(how==='list' && name==='catalogo')$('catalogo').scrollIntoView({block:'start',behavior:'instant'});
    else window.scrollTo({top:0,behavior:'instant'});
    if(el && el!==document.activeElement){if(!el.hasAttribute('tabindex'))el.tabIndex=-1;el.focus({preventScroll:true});}
  }
  async function fromLocation(how='',restoreY) {
    const ticket=++routeTicket,p=readRoute();
    const v=p.get('cronica') || p.get('v');version=versions.has(v)?v:editionIds[0];
    $('version').value=version;$('version').title=label(version);$('hero-edition').textContent=label(version);
    const k=p.get('tipo');category=Object.hasOwn(kinds,k)?k:'all';
    family=p.get('categoria') || '';subtype=p.get('subtipo') || '';subgroup=p.get('grupo') || '';
    skillClass=category==='skill' && family==='racas' && subtype?p.get('classe') || '':'';
    gradeFilter=hasGrades(category,family) && ['none','d','c','b','a','s'].includes(p.get('grau'))?p.get('grau'):'';
    page=Math.max(1,Number.parseInt(p.get('p'),10) || 1);
    $('query').value=p.get('q') || '';$('minlevel').value=p.get('min') || '';$('maxlevel').value=p.get('max') || '';
    $('method').value=['drop','spoil'].includes(p.get('method'))?p.get('method'):'';
    const name=p.has('ficha')?'ficha':['diario','guia'].includes(p.get('tela'))?p.get('tela'):'catalogo';
    tab=p.get('aba') || 'geral';active=null;
    setScreen(name);
    $('home').href=url({});$('nav-atlas').href=listReturn() || url({tipo:'all'});
    $('back-catalog').href=$('nav-atlas').href;
    $('nav-journal').href=$('open-journal').href=url({tela:'diario'});
    $('nav-guide').href=$('open-guide').href=url({tela:'guia'});
    if(loadedVersion!==version){
      if(name==='catalogo'){loadStatus='loading';renderList();}
      if(name==='ficha'){$('breadcrumbs').replaceChildren();$('detail-body').replaceChildren(empty('Abrindo a ficha…',label(version)));}
    }
    const ready=await loadEdition(version);
    if(ticket!==routeTicket)return;
    if(!ready){
      if(screen==='ficha'){
        const box=empty('A ficha não carregou','A edição não pôde ser aberta. Tente novamente.');
        box.append(button('Tentar novamente','outline-button',()=>fromLocation(how)));$('detail-body').replaceChildren(box);
      }else if(screen==='catalogo')renderList();
      else {const box=empty('A edição não carregou','Tente abrir os arquivos da edição novamente.');box.append(button('Tentar novamente','outline-button',()=>fromLocation(how)));$(screen==='guia'?'resource-links':'journal-list').replaceChildren(box);}
      return;
    }
    updateJournal();
    if(name==='catalogo'){
      updateFilters();showTrail();
      const f=familyName(),sub=f?.children?.find(c=>c.id===subtype);
      document.title=[sub?.name || f?.name || kinds[category][0],label(version),'Biblioteca de Aden'].join(' · ');
    }else if(name==='ficha'){
      active=index.get(key(version,p.get('ficha'),p.get('id')));
      if(active){renderDetails(active);recordVisit(active);}
      else{
        $('breadcrumbs').replaceChildren();
        const box=empty('Registro não encontrado','Este ID não consta nesta crônica.');box.firstChild.id='detail-name';
        box.append(localLink('Consultar catálogo',url({tipo:'all'}),'side-link'));$('detail-body').replaceChildren(box);document.title='Ficha não encontrada · Biblioteca de Aden';
      }
    }else if(name==='guia'){renderGuide();document.title='Fontes e acervo · Biblioteca de Aden';}
    else document.title='Diário de caça · Biblioteca de Aden';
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
  $('query').addEventListener('input',()=>{clearTimeout(timer);timer=setTimeout(changeInput,170);});
  for(const id of ['minlevel','maxlevel'])$(id).addEventListener('input',()=>{clearTimeout(timer);timer=setTimeout(changeInput,170);});
  $('method').addEventListener('change',()=>navigate(listURL({p:''}),{how:''}));
  $('search-form').addEventListener('submit',e=>{e.preventDefault();navigate(listURL({p:''}),{how:'list'});});
  window.addEventListener('popstate',event=>{clearTimeout(timer);fromLocation('restore',event.state?.adenY);});
  window.addEventListener('hashchange',()=>{if(location.hash.includes('='))fromLocation();});
  const initial=readRoute();
  const filteredList=!initial.has('ficha') && !initial.has('tela') && ['categoria','subtipo','q','p','grupo'].some(key=>initial.has(key));
  fromLocation(filteredList?'list':'');
})();
