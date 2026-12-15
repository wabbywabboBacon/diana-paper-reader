import grammar from './grammar-vocabulary.js';
// The paper records the relationship. Typography and word order belong here.
const symbols = {
  gt: '>', lt: '<', equals: '=', neq: '≠', approx: '≈', define: ':=',
  add: '+', subtract: '−', multiply: '×', divide: '÷', up: '↑', down: '↓',
  pos: '↔', neg: '↔', corr: '↔', association: '↔',
  affects: '—affects→', predicts: '—predicts→'
};
const operations = {
  'partition into': ['Divide','into'], 'select': ['Select'], 'estimate from': ['Estimate','from'],
  'decide from': ['Decide whether to accept','using'], 'record': ['Record'], 'average across': ['Average','across'],
  'compare': ['Compare','with'], 'compare across': ['Compare','across'], 'swap': ['Swap'],
  'reassign via': ['Reassign','by'], 'remove': ['Remove'], 'match': ['Match','to'],
  'average within': ['Average','within'], 'retain': ['Retain'], 'display': ['Display'],
  'regress on': ['Regress','on'], 'report': ['Report'], 'check': ['Check'],
  'rank correlation': ['Calculate rank correlations of','with'], 'measure': ['Measure','in'],
  'test': ['Test'], 'randomize': ['Randomize'], 'mix': ['Mix','for'], 'bake': ['Bake'], 'prepare': ['Prepare'],
  'score on': ['Score','on']
};
// The original map must round-trip without reader-only fields.
const strictRows=new WeakSet();
const hasValue=v=>typeof v==='object'&&v!==null||typeof v==='string'&&!!v.trim();
export function expressionPartsV2(row,type){
  const {a,b,op}=row;
  const verb={affects:'affect',predicts:'predict'}[op]||op;
  const question=type==='question'&&a!=='?'&&b!=='?';
  const negated=!!row.negated;
  const text=value=>({kind:'text',value}), operand=value=>({kind:'operand',value});
  const parts=[],hasB=hasValue(b);
  if(type==='method'&&Object.hasOwn(operations,op)){
    const [action,prep]=operations[op];
    parts.push(text((negated?'✕ ':'')+action),operand(a));
    if(hasB)parts.push(...(prep?[text(prep)]:[]),operand(b));
    return parts;
  }
  if(type==='method'&&op==='association')parts.push(text('Test association ·'));
  if(type==='method'&&!Object.hasOwn(grammar.symbols,op)){
    const [action,prep]=op.split(' ');
    const result=[text((negated?'✕ ':'')+action[0].toUpperCase()+action.slice(1)),operand(a)];
    if(hasB)result.push(...(prep?[text(prep)]:[]),operand(b));
    return result;
  }
  parts.push(operand(a));
  const symbol=Object.hasOwn(grammar.symbols,op)&&!['predicts','affects'].includes(op);
  if(symbol)parts.push({kind:'symbol',value:grammar.symbols[op],question,negated});
  else if(hasB)parts.push({kind:'relation',value:verb,question,negated});
  else parts.push(text((negated?'✕ ':'')+verb+(question?'?':'')));
  if(hasB)parts.push(operand(b));
  if(['neg','pos'].includes(op))parts.push(text(op==='neg'?'[−]':'[+]'));
  return parts;
}
function operandText(value){
  if(typeof value==='string')return value;
  if(value.items)return ['['+value.items.join(' & ')+']',value.qual].filter(Boolean).join(' ');
  const r=value.expr;
  return '['+[r.condition,r.aspect,statementText(r,r.type,true),r.qual].filter(Boolean).join(' · ')+']';
}
export function statementText(row,type,strict=strictRows.has(row)){
  if(strict||typeof row.a==='object'||typeof row.b==='object'||row.negated){
    return expressionPartsV2(row,type).map(p=>{
      if(p.kind==='operand')return operandText(p.value);
      const value=(p.negated?'✕ ':'')+p.value+(p.question?'?':'');
      return p.kind==='relation'?'—'+value+'→':value;
    }).join(' ');
  }
  const {a,op,b}=row, join=(...parts)=>parts.filter(Boolean).join(' ');
  let text;
  if(type==='method' && Object.hasOwn(operations,op)){
    const [verb,prep]=operations[op];
    text=join(verb,a,b && prep,b);
  } else if(type==='method' && op==='association'){
    text=join('Test association ·',a,'↔',b);
  } else {
    const sign=op==='pos'?'[+]':op==='neg'?'[−]':'';
    text=join(a,Object.hasOwn(symbols,op)?symbols[op]:op,b,sign);
  }
  return type==='question' && !text.includes('?') ? text+'?' : text;
}
export function referencesSelected(refs,selected){
  return !!selected?.length && refs?.some(([block,id])=>selected.some(([b,f])=>block===b && id===f));
}
export function frontText(card,strict) {
  const face=card.v2;
  if(!face?.rows?.length)return card.semantic_front;
  return [face.condition,...face.rows.flatMap(r=>[r.aspect,statementText(r,face.type,strict),r.qual])].filter(Boolean).join(' · ');
}

const text=s=>typeof s==='string'&&!!s.trim();
const record=v=>v!==null&&typeof v==='object'&&!Array.isArray(v);
const key=r=>JSON.stringify(r);
const kinds=['question','hypothesis','prediction','method','finding','interpretation','definition','assumption','heading'];
const rootPattern=new RegExp(grammar.pattern);
function operationsFor(verbs){
  if(!record(verbs))throw Error('Expected a dictionary of paper verbs');
  const known=new Set([...Object.keys(grammar.symbols),...grammar.verbs]);
  for(const [op,example] of Object.entries(verbs)){
    const [word,prep,...extra]=op.split(' ');
    if(!text(example)||known.has(op)||grammar.aliases.includes(op)||grammar.forbidden.includes(word)||
      grammar.prepositions.includes(word)||!rootPattern.test(word)||extra.length||
      (prep!==undefined&&!grammar.prepositions.includes(prep)))
      throw Error('Invalid paper verb or example: '+op);
    known.add(op);
  }
  return known;
}
function checkStrict(raw){
  const known=operationsFor(raw.verbs===undefined?{}:raw.verbs),targets=new Set(),references=[];
  const require=(ok,reason)=>{if(!ok)throw Error(reason);};
  const pairs=(list,where)=>{
    require(Array.isArray(list)&&list.every(p=>Array.isArray(p)&&p.length===2&&p.every(text))&&
      new Set(list.map(key)).size===list.length,where+': invalid evidence references');
    return list.map(key);
  };
  function checkOperand(v,where,depth,front,type){
    if(text(v))return;
    require(record(v),where+': missing operand');
    if(Array.isArray(v.items)){
      require(v.items.length>=2&&v.items.every(s=>text(s)&&s.trim()!=='?')&&(!('qual'in v)||typeof v.qual==='string')&&
        Object.keys(v).every(k=>['items','qual'].includes(k)),where+': invalid grouped terms');
      return;
    }
    require(record(v.expr)&&Object.keys(v).every(k=>['expr','label','refs'].includes(k))&&
      (!('label'in v)||text(v.label)),where+': invalid grouped expression');
    if(front&&depth===3)require(text(v.label),where+': deep expression needs a short label');
    if('refs'in v)for(const ref of pairs(v.refs,where))references.push([ref,where]);
    check(v.expr,v.expr.type??'finding',where,depth,front);
  }
  function check(row,type,where,depth=0,front=true){
    require(record(row)&&kinds.includes(type)&&type!=='heading'&&(!('type'in row)||row.type===type),where+': invalid statement type');
    require(known.has(row.op),where+': unknown operation '+row.op);
    for(const field of ['aspect','condition','strength','qual'])if(field in row)
      require(typeof row[field]==='string',where+': expected text in '+field);
    require(!('negated'in row)||typeof row.negated==='boolean',where+': invalid negation');
    const fields=['a','op','b','type','aspect','condition','qual','strength','negated'];
    if(front&&!depth)fields.push('refs','terms');
    require(Object.keys(row).every(k=>fields.includes(k)),where+': unexpected statement field');
    checkOperand(row.a,where,depth+1,front,type);
    if('b'in row&&row.b!=='')checkOperand(row.b,where,depth+1,front,type);
    if(Object.hasOwn(grammar.symbols,row.op)&&!['up','down'].includes(row.op))
      require(hasValue(row.b),where+': missing second operand');
    const unknown=[row.a,row.b].filter(s=>typeof s==='string'&&s.trim()==='?').length;
    require(!unknown||unknown===1&&type==='question',where+': invalid unknown operand');
    strictRows.add(row);
  }
  function visit(groups,where,owned){
    for(const g of groups||[]){
      for(const r of [...(g.rows||[]),...(g.shared_settings||[])]){
        if('v2'in r||'semantic_expression'in r||r.semantic_payload?.frame?.v2){
          check(r.v2,r.v2?.type,where+' detail '+r.id,0,false);
          const refs=pairs(r.semantic_refs,where);
          require(refs.length&&refs.every(ref=>owned.has(ref)),where+': missing or unowned detail evidence');
          for(const ref of refs)targets.add(ref);
        }
        visit(r.reading_groups,where,owned);
      }
      visit(g.children,where,owned);
    }
  }
  for(const c of raw.cards){
    for(const r of c.v2?.rows||[]){
      check(r,c.v2.type,c.id);
      for(const ref of pairs(r.refs,c.id))targets.add(ref);
    }
    visit(c.details,c.id,new Set([...(c.semantic_refs||[]),...(c.front_semantic_refs||[]),...(c.detail_semantic_refs||[])].map(key)));
  }
  for(const [ref,where] of references)require(targets.has(ref),where+': missing grouped statement '+ref);
}
// A partial v2 overlay must fail at load time, before replacing the current map.
export function validateStatements(raw) {
  const strict=raw.statement_grammar===2;
  if((raw.statement_grammar!==undefined||raw.verbs!==undefined)&&(!strict||raw.diana_version!==2))
    throw Error('Unsupported statement grammar');
  if(raw.diana_version===undefined || raw.diana_version===1)return;
  if(raw.diana_version!==2)throw Error('Unsupported Diana grammar version');
  if(strict)checkStrict(raw);
  const owners=new Map();
  for(const card of raw.cards){
    const f=card.v2;
    if(!kinds.includes(f?.type)||typeof f.condition!=='string'||!Array.isArray(f.rows)||
      (f.type==='heading')!==(f.rows.length===0))throw Error(card.id+': invalid statement front');
    const allowed=new Set([...(card.semantic_refs||[]),...(card.front_semantic_refs||[])].map(key));
    for(const [i,r] of f.rows.entries()){
      if((!strict&&(!text(r?.a)||!text(r.op)||['b','qual','aspect'].some(k=>r[k]!=null&&typeof r[k]!=='string')||
        (Object.hasOwn(symbols,r.op)&&!['up','down'].includes(r.op)&&!text(r.b))||
        ((r.a==='?'||r.b==='?')&&f.type!=='question')))||
        !Array.isArray(r.refs)||!r.refs.length||r.refs.some(pair=>!allowed.has(key(pair))))
        throw Error(card.id+': invalid statement or reference in row '+(i+1));
    }
    owners.set(card.id,new Set([...allowed,...(card.detail_semantic_refs||[]).map(key)]));
  }
  for(const l of raw.links||[]){
    if(l.kind==='containment')continue;
    const v=l.v2;
    if(!['Process','Supports','Challenges','Explains','Motivates','Reference'].includes(v?.type)||
       !text(v.reason)||!text(v.role)||(['input','output','next'].includes(v.role)!==(v.type==='Process'))||
       (v.role==='answer'&&v.type!=='Reference'))throw Error(l.id+': invalid scientific link');
    for(const side of ['source','target'])if((l[side+'_semantic_refs']||[]).some(r=>!owners.get(l[side])?.has(key(r))))
      throw Error(l.id+': invalid '+side+' statement');
  }
}
