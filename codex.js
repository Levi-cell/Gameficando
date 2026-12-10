(() => {
  'use strict';
  const data = window.PRELUDE_DATA || {};
  const $ = (id) => document.getElementById(id);
  const kinds = {
    all: ['Tudo', 'Todos', '◇'], item: ['Itens', 'Item', '◇'],
    npc: ['NPCs e monstros', 'NPC / monstro', '♞'], skill: ['Habilidades', 'Habilidade', '✦'],
    quest: ['Quests', 'Quest', '☷'], class: ['Classes', 'Classe', '♜']
  };
  const defaultNames = {c4: 'C4', interlude: 'C6 · Interlude', classic: 'Classic'};
  const lazy=typeof data.loadVersion==='function';
  const records = Array.isArray(data.records) ? data.records : [];
  const supplied = Array.isArray(data.versions) ? data.versions : [];
  const playable = ['c4', 'interlude'];
  const archived = ['classic', 'classic-dion'];
  const previousEdition = new URLSearchParams(location.hash.slice(1)).get('v');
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
      searchText.set(r, normalize([r.name,r.id,r.region,glossary(r.aliases),kinds[r.kind][0],kinds[r.kind][1]].filter(Boolean).join(' ')));
    }
    for (const list of byVersion.values()) list.sort((a,b) => compare.compare(a.name || '',b.name || '') || compare.compare(String(a.id),String(b.id)));
    for (const l of part.loot || []) {
      if (!l || l.item == null || l.npc == null || !l.version || onlyVersion && l.version!==onlyVersion) continue;
      for (const k of [key(l.version,'item',l.item),key(l.version,'npc',l.npc)]) {
        if (!relations.has(k)) relations.set(k,[]);
        relations.get(k).push(l);
      }
    }
  }
  if (!lazy)buildIndex(data);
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
  let version=versions.keys().next().value;
  let category='all', subgroup='', page=1, visibleRecords=[], active=null;
  const limit=12;
  function readFilters() {
    return {q:$('query').value.trim(),min:$('minlevel').value,max:$('maxlevel').value,method:$('method').value};
  }
  function updateFilters(resetPage=true) {
    if (resetPage) page=1;
    const {q,min,max,method}=readFilters();const words=normalize(q).split(/\s+/).filter(Boolean);
    const minNum=min==='' ? -Infinity : Number(min), maxNum=max==='' ? Infinity : Number(max);
    const members=subgroup && groupMembers.get(key(version,category,subgroup));
    visibleRecords=(byVersion.get(version)||[]).filter((r)=>{
      if (category!=='all' && r.kind!==category) return false;
      if (subgroup && !members?.has(r)) return false;
      const tags=searchText.get(r);
      if (words.length && !words.every((word)=>tags.includes(word))) return false;
      if (min!=='' || max!=='') {
        if (r.level==null || String(r.level).trim()==='') return false;
        const levels=String(r.level).match(/\d+/g);
        if (!levels) return false;
        const low=Number(levels[0]), high=Number(levels[1] || low);
        if (maxNum<minNum || high<minNum || low>maxNum) return false;
      }
      if (method && !linksFor(r).some((l)=>normalize(l.method)===method)) return false;
      return true;
    });
    const normalized=normalize(q);
    if (normalized) {
      const rank=(rec)=>normalize(rec.name)===normalized ? 0 : normalize(rec.name).startsWith(normalized) ? 1 : 2;
      visibleRecords.sort((a,b)=>rank(a)-rank(b));
    }
    $('clear').hidden=!(q || min || max || method || subgroup || category!=='all');
    $('group-filter').hidden=!subgroup;
    $('group-filter').textContent=subgroup+' ×';
    $('group-filter').setAttribute('aria-label','Remover subcategoria '+subgroup);
    for (const el of $('types').children) el.setAttribute('aria-pressed',String(el.dataset.kind===category));
    renderList();
  }
  function setCategory(kind, group='') {
    $('query').value='';$('minlevel').value='';$('maxlevel').value='';$('method').value='';category=kind;subgroup=group;
    updateFilters();syncLocation();
  }
  function resetFilters() {setCategory('all');}
  function empty(title,txt) {
    const box=tag('div','empty');box.append(tag('h3','',title),tag('p','',txt));return box;
  }
  function renderList() {
    if(loadStatus!=='ready'){
      const err=loadStatus==='error';
      $('total').textContent=label(version);$('current-range').textContent='';
      const box=empty(err?'Não foi possível abrir esta crônica':'Carregando '+label(version),err?'Confira se a pasta data acompanha a página e tente novamente.':'Preparando os registros desta edição.');
      if(err)box.append(button('Tentar novamente','outline-button',fromLocation));
      $('results').replaceChildren(box);$('pager').replaceChildren();return;
    }
    const count=visibleRecords.length, pages=Math.max(1, Math.ceil(count/limit));
    page=Math.max(1,Math.min(page,pages));const start=(page-1)*limit;
    $('total').textContent=format.format(count)+(count===1?' registro':' registros')+' · '+label(version);
    $('current-range').textContent=count>limit ? (start+1)+'–'+format.format(Math.min(start+limit,count)) : '';
    const out=document.createDocumentFragment();
    if (!count) {
      const filtered=!$('clear').hidden;
      const box=empty(filtered?'Nenhum registro com esses filtros':'Sem registros desta edição',
        filtered?'Experimente outro nome, outra categoria ou amplie o intervalo de níveis.':'Escolha outra crônica para consultar o material já disponível.');
      if (filtered) box.append(button('Limpar filtros','subtle',resetFilters));
      out.append(box);
    }
    for (const r of visibleRecords.slice(start,start+limit)) {
      const row=button('','record-row',()=>openRecord(r));
      const k=kinds[r.kind];const mark=tag('span','record-mark mark-'+r.kind,k[2]);mark.setAttribute('aria-hidden','true');
      const center=tag('span','record-main');
      const meta=[k[1]];if (r.level != null && r.level!=='') meta.push('Nível '+r.level);if (r.region) meta.push(r.region);
      center.append(tag('strong','',r.name || String(r.id)),tag('span','record-meta',meta.join('  ·  ')));
      const arrow=tag('span','row-arrow','↗');arrow.setAttribute('aria-hidden','true');row.append(mark,center,arrow);out.append(row);
    }
    $('results').replaceChildren(out);const pager=$('pager');pager.replaceChildren();
    if (pages>1) {
      const go=(n)=>{page=n;renderList();syncLocation();$('catalogo').scrollIntoView({block:'start'});$('catalogo').focus({preventScroll:true});};
      const prev=button('← Anterior','page-button',()=>go(page-1));prev.disabled=page===1;
      const next=button('Próxima →','page-button',()=>go(page+1));next.disabled=page===pages;
      pager.append(prev,tag('span','page-position','Página '+format.format(page)+' de '+format.format(pages)),next);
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
    else {g={version:r.version,item:r.id,name:r.name,target,done:0};if(npc!=null)g.npc=npc;goals.unshift(g);}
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
      for (const n of Array.from(locations.values()).sort((a,b)=>compare.compare(a.name,b.name))) {
        const opt=tag('option','',n.name+(n.level!=null && n.level!==''?' · nível '+n.level:''));opt.value=String(n.id);choice.append(opt);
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
  function showDetails(r,preferredNPC) {
    active=r;const body=$('detail-body');body.replaceChildren();
    $('detail-edition').textContent=label(r.version);
    body.append(tag('div','eyebrow',kinds[r.kind][1]));
    const title=tag('h2','',r.name || String(r.id));title.id='detail-name';body.append(title);
    if (r.summary) body.append(tag('p','detail-summary',factsText(r.summary)));
    if (r.version==='classic' || r.version.startsWith('classic-')) {
      const notes={
        index:'Esta ficha reúne os dados da listagem.',
        related:'Este registro foi identificado em uma tabela de obtenção de itens.',
        level:'Os dados deste nível vêm da tabela da habilidade.'
      };
      if (Object.hasOwn(notes,r.detailStatus)) {
        const note=tag('p','coverage-note',notes[r.detailStatus]);
        const source=sourceData(Array.isArray(r.source)?r.source[0]:r.source);
        if (validURL(source?.url || source?.href)) {
          note.append(document.createTextNode(' '),anchor('Ver detalhes na fonte ↗',source.url || source.href,''));
        }
        body.append(note);
      }
    }
    const facts={};
    if (r.level!=null && r.level!=='') facts['Nível']=r.level;
    if (r.region) facts['Região']=r.region;
    Object.assign(facts,r.facts || {});
    if (Object.keys(facts).length) {
      const dl=tag('dl','facts');
      for (const [k,v] of Object.entries(facts)) if(v!==null && v!==undefined && v!=='') dl.append(tag('dt','',k),tag('dd','',factsText(v)));
      body.append(dl);
    }
    if (Array.isArray(r.coords) && r.coords.length) {
      const sec=section('Coordenadas de aparição');
      const disclosure=tag('details','coords');disclosure.append(tag('summary','','Ver '+format.format(r.coords.length)+(r.coords.length===1?' ponto registrado':' pontos registrados')));
      const dl=tag('ol');
      for(const point of r.coords) {
        const parts=Array.isArray(point)?point:[point?.x,point?.y,point?.z];
        if(parts.length>=2 && parts.slice(0,2).every((n)=>n!=null && Number.isFinite(Number(n)))) dl.append(tag('li','',parts.slice(0,3).map((n,i)=>['X','Y','Z'][i]+' '+n).join(' · ')));
      }
      disclosure.append(dl);sec.append(disclosure);body.append(sec);
    }
    if (r.kind==='item') body.append(goalForm(r,preferredNPC));
    if (r.kind==='npc' || r.kind==='item') {
      const sec=section(r.kind==='item'?'Onde obter':'Itens obtidos');const related=linksFor(r);
      if (!related.length) sec.append(tag('p','statusline','Ainda não há registros de drop ou spoil no acervo local para esta ficha.'));
      else {
        let shown=0;
        const list=tag('div');const load=button('Mostrar mais','tiny-button',appendBatch);
        function appendBatch() {
          const frag=document.createDocumentFragment();
          for (const rel of related.slice(shown,shown+20)) {
            const npcFirst=r.kind==='item', nextType=npcFirst?'npc':'item', otherID=npcFirst?rel.npc:rel.item;
            const other=index.get(key(r.version,nextType,otherID));
            const row=tag('div','related');
            const title=other?.name || (npcFirst?'NPC ':'Item ')+otherID;
            if (other) row.append(button(title,'anchor',()=>openRecord(other,r.kind==='npc'?r.id:undefined)));
            else row.append(tag('span','',title));
            const detail=[normalize(rel.method)==='spoil'?'Spoil':normalize(rel.method)==='drop'?'Drop':rel.method];
            if (rel.chance!=null && rel.chance!=='') detail.push(factsText(rel.chance));
            if (rel.quantity!=null && rel.quantity!=='') detail.push('Qtd. '+factsText(rel.quantity));
            if (npcFirst && other?.region) detail.push(other.region);
            row.append(tag('span','related-info',detail.filter(Boolean).join(' · ')));frag.append(row);
          }
          list.append(frag);shown+=20;load.hidden=shown>=related.length;
        }
        appendBatch();sec.append(list,load);
      }
      body.append(sec);
    }
    const recordLinks=Array.isArray(r.links)?r.links:[];
    const linkedRecords=recordLinks.filter((it)=>it && Object.hasOwn(kinds,it.kind) && it.id!=null && (index.has(key(it.version || r.version,it.kind,it.id)) || lazy && it.version && versions.has(it.version) && it.version!==r.version));
    if (linkedRecords.length) {
      const sec=section('Registros relacionados');const list=tag('div');
      let cursor=0;const more=button('Mostrar mais registros','tiny-button',nextRecords);
      function nextRecords() {
        const frag=document.createDocumentFragment();
        for (const link of linkedRecords.slice(cursor,cursor+18)) {
          const entry=index.get(key(link.version || r.version,link.kind,link.id));
          const row=tag('div','related');row.append(button(link.label || entry?.name || String(link.id),'anchor',()=>openById(link.version || r.version,link.kind,link.id)),tag('span','related-info',kinds[link.kind][1]));frag.append(row);
        }
        list.append(frag);cursor+=18;more.hidden=cursor>=linkedRecords.length;
      }
      nextRecords();sec.append(list,more);body.append(sec);
    }
    const refs=section('Fonte e referências');
    const seen=new Set();const rawSources=Array.isArray(r.source)?r.source:[r.source];
    const allSources=[...rawSources.map(sourceData),...recordLinks.filter((it)=>!(it?.kind && it?.id!=null))].filter(Boolean);
    for (const s of allSources) {
      const u=typeof s==='string'?s:(s.url||s.href||'');
      const nm=typeof s==='string'?s:(s.label||s.name||s.title||u);
      if (!nm || seen.has(u || nm)) continue;
      seen.add(u || nm);refs.append(anchor(nm,u,'source-link'));
    }
    if (!seen.size) refs.append(tag('p','statusline','Referência individual não informada no catálogo.'));
    body.append(refs);
    const modal=$('detail');if (!modal.open) modal.showModal();
    modal.scrollTop=0;
  }
  function openRecord(r,preferredNPC) {
    if (!r)return;
    showDetails(r,preferredNPC);syncLocation(true);
  }
  async function openById(v,k,id) {
    if(version!==v || loadStatus!=='ready') {
      active=null;if($('detail').open)$('detail').close();
      if(version!==v)subgroup='';
      version=v;$('version').value=v;syncLocation(true);
      if(!await editionChanged())return;
    }
    const r=index.get(key(v,k,id));
    if(r)openRecord(r);else notice('Registro não encontrado nesta edição.');
  }
  function closeRecord() {
    if ($('detail').open)$('detail').close();
    active=null;syncLocation();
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
      summary.append(tag('p','',ir?.name || sample.name || 'Item '+sample.item));const prog=tag('progress');
      prog.max=sample.target;prog.value=Math.min(sample.done,sample.target);prog.setAttribute('aria-label','Progresso da caça');
      summary.append(prog,tag('p','statusline',format.format(sample.done)+' de '+format.format(sample.target)+' unidades'));
    }
    const area=$('journal-list');area.replaceChildren();$('storage-warning').hidden=canSave;
    if (!visibleGoals.length) {area.append(empty('Seu diário está vazio','Abra um item no catálogo e use “Adicionar ao diário” para iniciar a primeira caça.'));return;}
    for (const g of visibleGoals) {
      const found=index.get(key(g.version,'item',g.item));const card=tag('article','goal-card');
      card.append(tag('div','eyebrow',label(g.version)),tag('h3','',found?.name || g.name || 'Item '+g.item));
      const targetNPC=g.npc != null ? index.get(key(g.version,'npc',g.npc)) : null;
      if(targetNPC)card.append(tag('p','statusline',targetNPC.name));
      const p=tag('progress');p.max=g.target;p.value=Math.min(g.done,g.target);p.setAttribute('aria-label','Progresso de '+(found?.name||g.name||'item'));
      const remain=Math.max(0,g.target-g.done);
      card.append(p,tag('p','statusline',remain?'Faltam '+format.format(remain)+' unidades.':'Meta concluída.'));
      const form=tag('form','goal-forms'), done=numberField('Já consegui',g.done,0), target=numberField('Minha meta',g.target,1);
      const save=tag('button','gold-button','Salvar');save.type='submit';form.append(done.lab,target.lab,save);
      form.addEventListener('submit',(e)=>{e.preventDefault();if(!integer(done.field.value)||!integer(target.field.value,1))return;g.done=Number(done.field.value);g.target=Number(target.field.value);persist();notice(canSave?'Progresso salvo.':'Progresso registrado nesta sessão.');});
      card.append(form);
      if (found || lazy && versions.has(g.version))card.append(button('Abrir ficha','subtle',()=>openById(g.version,'item',g.item)));
      card.append(button('Remover meta','subtle',()=>{goals=goals.filter((v)=>goalId(v)!==goalId(g));persist();notice('Meta removida do diário.');}));
      area.append(card);
    }
  }
  function renderResources() {
    const wrap=$('resource-links');wrap.replaceChildren();$('guide-edition').textContent=label(version);
    const groups=new Map(),seen=new Set();
    function groupOf(raw) {
      const n=normalize(raw);
      if (/select.server|servidor|selecionar.servidor/.test(n))return 'Selecionar servidor';
      if (/^item|^iten/.test(n))return 'Itens';
      if (/npc|monstro|monster/.test(n))return 'NPCs e monstros';
      if (/skill|habilidade/.test(n))return 'Habilidades';
      if (/quest|miss(ao|oes)/.test(n))return 'Quests';
      if (/play.free|jogar/.test(n))return 'Play Free';
      return raw || 'Outros links';
    }
    const groupKinds={'Itens':'item','NPCs e monstros':'npc','Habilidades':'skill','Quests':'quest'};
    const entries=Array.isArray(navigation)?navigation:[];
    for(const r of entries) {
      const url=validURL(r?.url),go=r?.targetVersion;
      if (!r || r.version && r.version!==version || (!url && !versions.has(go)))continue;
      const title=r.label || r.nome || r.name || url;
      const name=groupOf(r.group || r.section || r.secao || (r.targetVersion?'Selecionar servidor':r.label==='Play Free'?r.label:'Outros links'));
      const signature=JSON.stringify([name,title,url,go]);if(seen.has(signature))continue;seen.add(signature);
      if(!groups.has(name))groups.set(name,[]);
      groups.get(name).push({title,url,go});
    }
    const classicVersions=Array.from(versions.keys()).filter((v)=>v==='classic'||v.startsWith('classic-'));
    if(groups.size && classicVersions.includes(version) && classicVersions.length>1){
      const group=groups.get('Selecionar servidor')||[];groups.set('Selecionar servidor',group);
      for(const v of classicVersions)if(!group.some((r)=>r.go===v))group.push({title:label(v)+' · abrir no catálogo',go:v,url:''});
    }
    const order=['Selecionar servidor','Itens','NPCs e monstros','Habilidades','Quests','Play Free'];
    const available=[...groups.keys()].sort((a,b)=>{
      const x=order.indexOf(a),y=order.indexOf(b);return (x<0?99:x)-(y<0?99:y)||compare.compare(a,b);
    });
    for(const groupName of available){
      const list=groups.get(groupName),panel=tag('details','guide-group');
      panel.append(tag('summary','',groupName));
      const kind=groupKinds[groupName];
      function openGroup(group=''){
          $('guide').close();setMode(false);setCategory(kind,group);
          $('catalogo').scrollIntoView({block:'start'});$('catalogo').focus({preventScroll:true});
      }
      if(kind)panel.append(button('Ver no catálogo local','subtle',()=>openGroup()));
      let cursor=0;const more=button('Mostrar mais links','tiny-button',nextLinks);
      function nextLinks(){
        for(const ref of list.slice(cursor,cursor+18)){
          if(ref.go && versions.has(ref.go)){
            panel.append(button(ref.title,'subtle',()=>{
              $('guide').close();version=ref.go;$('version').value=version;setMode(false,true);resetFilters();editionChanged();syncLocation(true);
            }));
          }else if(ref.url && kind && groupMembers.has(key(version,kind,ref.title))){
            const row=tag('div','guide-subgroup');
            const origin=anchor('Fonte ↗',ref.url,'source-link');
            origin.setAttribute('aria-label','Abrir '+ref.title+' na fonte');
            row.append(button(ref.title,'subtle',()=>openGroup(ref.title)),origin);panel.append(row);
          }else if(ref.url)panel.append(anchor(ref.title+' ↗',ref.url,'source-link'));
        }
        cursor+=18;more.hidden=cursor>=list.length;panel.append(more);
      }
      nextLinks();wrap.append(panel);
    }
    $('resources').hidden=false;$('nav-guide').hidden=false;
    $('resource-info').textContent=groups.size?available.join(' · '):'Consulte a cobertura por edição e baixe os dados do catálogo.';
  }
  async function editionChanged() {
    const ticket=++loadTicket,current=version;
    $('hero-edition').textContent=label(version);
    if(lazy && loadedVersion!==current) {
      loadStatus='loading';loadedVersion=null;index.clear();byVersion.clear();relations.clear();groupMembers.clear();visibleRecords=[];
      sourceList=sourceArray(data.sources);navigation=data.navigation || [];
      renderResources();updateJournal();updateFilters();
      try {
        const part=await data.loadVersion(current);
        if(ticket!==loadTicket)return false;
        if(!part || !Array.isArray(part.records))throw new Error('Catálogo inválido');
        buildIndex(part,current);
        sourceList=[...sourceArray(part.sources),...sourceArray(data.sources)];
        navigation=[...(part.navigation || []),...(data.navigation || [])];
        loadedVersion=current;loadStatus='ready';
      } catch {
        if(ticket!==loadTicket)return false;
        index.clear();byVersion.clear();relations.clear();loadStatus='error';renderList();return false;
      }
    }
    renderResources();updateJournal();updateFilters();return true;
  }
  function setMode(journal,focus=false) {
    $('journal').hidden=!journal;$('explore').hidden=journal;
    $('nav-journal').classList.toggle('active',journal);$('nav-atlas').classList.toggle('active',!journal);
    $('nav-journal').setAttribute('aria-current',journal?'page':'false');$('nav-atlas').setAttribute('aria-current',journal?'false':'page');
    if (focus) {
      window.scrollTo(0,0);
      if (journal) $('journal-title').focus({preventScroll:true});
    }
  }
  function syncLocation(push=false) {
    const s=new URLSearchParams();s.set('v',version);
    if (!$('journal').hidden)s.set('tela','diario');
    const f=readFilters();
    if(category!=='all')s.set('tipo',category);
    if(subgroup)s.set('grupo',subgroup);
    for (const [k,val] of Object.entries(f))if(val!=='')s.set(k,val);
    if (page>1)s.set('p',String(page));
    if (active) {s.set('ficha',active.kind);s.set('id',String(active.id));}
    const hash='#'+s.toString();
    if (location.hash===hash)return;
    try {history[push?'pushState':'replaceState'](null,'',hash);} catch {location.hash=hash;}
  }
  async function fromLocation() {
    const v=new URLSearchParams(location.hash.slice(1));
    const id=v.get('v');if(id && versions.has(id))version=id;
    $('version').value=version;category=Object.hasOwn(kinds,v.get('tipo')) ? v.get('tipo') : 'all';
    subgroup=v.get('grupo')||'';
    $('query').value=v.get('q')||'';$('minlevel').value=v.get('min')||'';$('maxlevel').value=v.get('max')||'';
    $('method').value=['drop','spoil'].includes(v.get('method')) ? v.get('method') : '';
    setMode(v.get('tela')==='diario');
    if(active && (active.version!==version || active.kind!==v.get('ficha') || String(active.id)!==v.get('id'))){active=null;if($('detail').open)$('detail').close();}
    if(!await editionChanged())return;
    page=Math.max(1,Number.parseInt(v.get('p'),10)||1);renderList();
    const selected=v.has('id') ? index.get(key(version,v.get('ficha'),v.get('id'))) : null;
    if (selected)showDetails(selected);else {active=null;if ($('detail').open)$('detail').close();}
  }
  for (const [v,name] of versions) {const o=tag('option','',name);o.value=v;$('version').append(o);}
  for (const [k,d] of Object.entries(kinds)) {
    const chip=button(d[0],'chip',()=>{category=k;subgroup='';updateFilters();syncLocation();});
    chip.dataset.kind=k;$('types').append(chip);
  }
  $('group-filter').addEventListener('click',()=>{subgroup='';updateFilters();syncLocation();});
  $('version').addEventListener('change',(e)=>{version=e.target.value;page=1;subgroup='';editionChanged();syncLocation(true);});
  const atlas=()=>{setMode(false,true);syncLocation(true);};
  const journal=()=>{setMode(true,true);updateJournal();syncLocation(true);};
  $('home').addEventListener('click',(e)=>{e.preventDefault();setMode(false,true);resetFilters();});
  $('nav-atlas').addEventListener('click',atlas);$('back-catalog').addEventListener('click',atlas);
  $('nav-journal').addEventListener('click',journal);$('open-journal').addEventListener('click',journal);
  for(const id of ['nav-guide','open-guide'])$(id).addEventListener('click',()=>{if(!$('guide').open)$('guide').showModal();});
  $('close-guide').addEventListener('click',()=>$('guide').close());
  const onFilter=()=>{updateFilters();syncLocation();};let timer;
  $('query').addEventListener('input',()=>{clearTimeout(timer);timer=setTimeout(onFilter,130);});
  for (const id of ['minlevel','maxlevel'])$(id).addEventListener('input',onFilter);
  $('method').addEventListener('change',onFilter);$('clear').addEventListener('click',resetFilters);
  $('search-form').addEventListener('submit',(e)=>{e.preventDefault();clearTimeout(timer);onFilter();$('catalogo').scrollIntoView({block:'start'});$('catalogo').focus({preventScroll:true});});
  $('close').addEventListener('click',closeRecord);
  $('detail').addEventListener('cancel',(e)=>{e.preventDefault();closeRecord();});
  $('detail').addEventListener('click',(e)=>{if(e.target!==$('detail'))return;const bounds=e.target.getBoundingClientRect();if(e.clientX<bounds.left||e.clientX>bounds.right||e.clientY<bounds.top||e.clientY>bounds.bottom)closeRecord();});
  window.addEventListener('hashchange',fromLocation);
  fromLocation();
})();
