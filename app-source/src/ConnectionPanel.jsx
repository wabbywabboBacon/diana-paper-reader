import React from 'react';
import {endpointPreview,isAnswer,linkStyle} from './scientific-links.js';
import './scientific-links.css';

const types={
  Process:'Input, output or next step',
  Supports:'Evidence for a claim',
  Challenges:'Evidence against a claim',
  Explains:'A proposed explanation',
  Motivates:'Reason for an investigation',
  Reference:'Related material, including answers'
};
export function LinkKey({showAll,onToggle,answers,inspect}){
  return <section className="link-key">
    <h2>Connections</h2>
    {Object.entries(types).map(([type,description])=><p key={type}>
      <i style={{background:linkStyle({members:[{v2:{type}}]}).color}}/>{type} · {description}
    </p>)}
    <p>When two cards share a scientific link and a reference, select the scientific line to see both. A neutral line can carry several scientific relationships.</p>
    {!!answers.length&&<>
      <label><input type="checkbox" checked={showAll} onChange={onToggle}/> Show all answer lines in view</label>
      <details><summary>Questions and answers ({answers.length})</summary>
        {answers.map(({link,title})=><button key={link.id} onClick={()=>inspect({members:[link],relation:'Answer'})}>{title}</button>)}
      </details>
    </>}
  </section>;
}
export function ConnectionPanel({record,model,visible,onReveal,onSource}){
  if(record.containment)return <section><h2>Belongs to</h2><p>This branch groups related cards.</p></section>;
  const endpoint=(link,which)=>{
    const id=link[which],card=model.cards.get(id);
    return <div className="link-endpoint">
      {endpointPreview(card,link[which+'_semantic_refs'])}
      {!visible.includes(id)&&<button onClick={()=>onReveal(id)}>Reveal card</button>}
    </div>;
  };
  const heading=linkStyle(record).label;
  return <section className="link-inspector"><h2>{heading}</h2>
    {record.members.map(link=>{
      const label=isAnswer(link)?'Answer':link.v2?.type||link.relation;
      const reason=link.v2?.reason||link.basis;
      return <article key={link.id}>
        {endpoint(link,'source')}
        <strong style={{color:linkStyle({members:[link]}).color}}>{link.direction==='directed'?'↓':'↕'} {label}{label==='Process'&&link.v2.role?' · '+link.v2.role:''}</strong>
        {endpoint(link,'target')}
        {reason&&<p>{reason}</p>}
        <details><summary>Evidence</summary>
          {link.basis&&link.basis!==reason&&<p>{link.basis}</p>}
          <p>{link.claim_ids?.join(', ')}</p>
          {link.source_refs?.map(id=><button key={id} onClick={()=>onSource({title:link.relation,source_refs:[id]})}>{id}</button>)}
        </details>
      </article>;
    })}
  </section>;
}
