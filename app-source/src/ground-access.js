// Keep canonical paper definitions authoritative. Tree supplements are local
// to this reader instance and never enter the paper's scientific inventory.
export function prepareGroundAccess(raw, grounds) {
  const extra=raw.ground_tree;
  if(extra){
    const {tree,reading}=extra;
    const fail=message=>{throw new Error('Ground Tree: '+message)};
    if(tree?.format!=='diana.ground-tree/v1'||reading?.format!==tree.format||!tree.nodes||!reading.entries||!tree.axes?.topics)fail('invalid sidecar');
    for(const [id,g] of grounds){
      const node=tree.nodes[id];
      if(!node?.original||node.name!==g.name)fail('wrong paper for '+id);
    }
    const topics=new Set();
    function visit(item){
      if(typeof item==='string'){
        if(!Object.hasOwn(tree.nodes,item)||topics.has(item))fail('invalid topic member '+item);
        topics.add(item);
      }else if(Array.isArray(item?.children))item.children.forEach(visit);
      else fail('invalid topic structure');
    }
    Object.values(tree.axes.topics).forEach(visit);
    for(const [id,n] of Object.entries(tree.nodes)){
      if(n.id!==id||!topics.has(id)||!reading.entries[id]||!!n.original!==grounds.has(id))fail('missing or mismatched entry '+id);
      if(!Array.isArray(tree.axes.prerequisites[id])||tree.axes.prerequisites[id].some(k=>!Object.hasOwn(tree.nodes,k)))fail('unknown prerequisite of '+id);
      if(!n.original)grounds.set(id,{name:n.name,definition:n.definition,ground_id:id});
    }
  }
  if(!extra&&!raw.ground_aliases&&raw.diana_version!==2)return [];
  const dictionary=new Map();
  function register(text,id){
    if(!grounds.has(id)||typeof text!=='string'||!text.trim())throw new Error('Invalid Ground alias for '+id);
    const phrase=text.trim().toLowerCase();
    if(phrase.length<3)return;
    dictionary.set(phrase,dictionary.has(phrase)&&dictionary.get(phrase)!==id?null:id);
  }
  for(const [id,g] of grounds){
    // Supplemental vocabulary can be very general. Only promote supplemental
    // aliases explicitly selected for the paper into the paper's text.
    if(extra?.tree.nodes[id]?.original===false)continue;
    register(g.name,id);
    for(const text of extra?.tree.nodes[id]?.aliases||[])register(text,id);
  }
  for(const [id,aliases] of Object.entries(raw.ground_aliases||{})){
    if(!Array.isArray(aliases))throw new Error('Expected Ground alias list for '+id);
    for(const text of aliases)register(text,id);
  }
  return [...dictionary].filter(([,id])=>id).map(([text,ground_id])=>({text,ground_id})).sort((a,b)=>b.text.length-a.text.length);
}
