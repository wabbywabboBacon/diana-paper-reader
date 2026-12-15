// Only explicit frame addresses can turn a group into a navigable reference.
// Weak keys keep this cache tied to the loaded paper and prepared local card.
const remoteCache=new WeakMap(),localCache=new WeakMap();
const key=ref=>JSON.stringify(ref);

function indexCard(index,card,includePaths){
  function add(refs,path){
    for(const ref of refs||[]){
      const id=key(ref);
      if(!index.has(id))index.set(id,new Map());
      const targets=index.get(id);
      // The same frame may already be visible on the front. Prefer that location.
      if(!targets.has(card.id))targets.set(card.id,path);
    }
  }
  for(const row of card.v2?.rows||[])add(row.refs,[]);
  function visit(group,path){
    const panels=includePaths?['details',...path]:[];
    for(const kind of ['rows','shared_settings']){
      (group[kind]||[]).forEach((row,i)=>{
        if(row.v2||row.semantic_payload?.frame?.v2)add(row.semantic_refs,panels);
        (row.reading_groups||[]).forEach((child,j)=>{
          const suffix=kind==='rows'?'/':'/settings/';
          visit(child,[...path,path.at(-1)+suffix+(row.id||i)+'/'+(child.id||j)]);
        });
      });
    }
    for(const child of group.children||[])visit(child,[...path,path.at(-1)+'/'+child.id]);
  }
  for(const group of card.details||[])visit(group,[group.id||group.label]);
}

export function operandTargets(model,card,refs){
  if(!refs?.length)return null;
  if(!localCache.has(card)){
    const index=new Map();indexCard(index,card,true);localCache.set(card,index);
  }
  if(!remoteCache.has(model)){
    const index=new Map();
    for(const candidate of model.cards?.values()||[])indexCard(index,candidate,false);
    remoteCache.set(model,index);
  }
  const panels=new Set(),local=[],remote=new Map();
  for(const ref of refs){
    const id=key(ref),path=localCache.get(card).get(id)?.get(card.id);
    if(path){
      local.push(ref);path.forEach(p=>panels.add(p));continue;
    }
    const owners=[...(remoteCache.get(model).get(id)?.keys()||[])].filter(k=>k!==card.id);
    if(!owners.length)return null; // a partial match could misrepresent the expression
    for(const target of owners){
      if(!remote.has(target))remote.set(target,[]);
      remote.get(target).push(ref);
    }
  }
  return {panels:[...panels],local,remote:[...remote].map(([target,refs])=>({target,refs}))};
}

// A third layer receives its own compact name. Retain the exact row, including
// any deeper nested operands, so Details can expand it without reparsing prose.
export function deepOperands(front){
  const found=[];
  function visit(row,depth,terms){
    for(const side of ['a','b']){
      const value=row[side];
      if(!value?.expr)continue;
      if(depth===2)found.push({value,terms});
      else visit(value.expr,depth+1,terms);
    }
  }
  for(const row of front?.rows||[])visit(row,0,row.terms||front.terms);
  return found;
}
