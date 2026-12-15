import React,{useRef,useState} from 'react';
import {expressionPartsV2} from './statements.js';
import './grammar-guide.css';

// Illustrative rows use the same operations and word order as paper cards.
const examples=[
  {type:'finding',condition:'After cooling',aspect:'Mean cake height',
   a:'Long mix',op:'lt',b:'Short mix',qual:'4.8 cm vs 6.0 cm · 20% lower',
   note:'The aspect tells you what to compare. The qualification gives the size of the difference.'},
  {type:'method',a:'oven positions',op:'randomize',qual:'Same baking time and temperature',
   note:'The action comes first. Only one thing is randomized, so there’s no B. The settings below tell you what stays fixed.'},
  {type:'question',condition:'One recipe',a:'Mixing time',op:'affects',b:'cake height',
   note:'The question mark belongs to the relation. The researchers are asking whether mixing time affects cake height.'}
];

function Field({name,children}){
  return <span className="guide-field"><span className="guide-name">{name}</span><span>{children}</span></span>;
}

function Example({row}){
  let operands=0;
  return <div className="guide-example">
    <div className="guide-heading">
      <Field name="Statement type"><b>{row.type}</b></Field>
      {row.condition&&<Field name="Shared condition">{row.condition}</Field>}
    </div>
    {row.aspect&&<Field name="Aspect">{row.aspect}</Field>}
    <div className="guide-expression">
      {expressionPartsV2(row,row.type).map(({kind,value,question},i)=>{
        const label=kind==='operand'?(operands++?'Operand B':'Operand A'):row.type==='method'?'Action':'Relation';
        return <Field key={i} name={label}>{kind==='relation'?<span className="guide-arrow">—{value}{question?'?':''}→</span>:value}</Field>;
      })}
    </div>
    {row.qual&&<Field name="Qualification">{row.qual}</Field>}
  </div>;
}

export default function GrammarGuide(){
  const dialog=useRef(null);
  const [index,select]=useState(0);
  const row=examples[index];
  return <>
    <button className="grammar-trigger" aria-haspopup="dialog" onClick={()=>dialog.current.showModal()}>Grammar</button>
    <dialog className="grammar-guide" ref={dialog} aria-labelledby="grammar-heading">
      <div className="guide-title">
        <h2 id="grammar-heading">How to read a card</h2>
        <button aria-label="Close grammar guide" onClick={()=>dialog.current.close()}>×</button>
      </div>
      <p>The top line applies to the whole card. Each statement below it can have its own aspect and qualification.</p>
      <div className="guide-options" role="group" aria-label="Cake study examples">
        {examples.map(({type},i)=><button key={type} aria-pressed={index===i} onClick={()=>select(i)}>{type[0].toUpperCase()+type.slice(1)}</button>)}
      </div>
      <div aria-live="polite">
        <Example row={row}/>
        <p>{row.note}</p>
      </div>
      <div className="guide-tip">Optional parts disappear. The remaining parts keep their roles.</div>
    </dialog>
  </>;
}
