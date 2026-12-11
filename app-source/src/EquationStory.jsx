import React,{useEffect,useRef} from 'react';
import EquationMath from './EquationMath.jsx';

// The original notation and source access remain available beside display math.
export default function EquationStory({story,stepId,showGround,showSource}){
 const selected=useRef(null),container=useRef(null);
 useEffect(()=>{
  if(story?.steps.findIndex(s=>s.id===stepId)>0)selected.current?.scrollIntoView({block:'nearest'});
  else container.current?.closest('aside')?.scrollTo({top:0});
 },[story,stepId]);
 if(!story)return <p>Equation explanation unavailable.</p>;
 return <div ref={container} className="equation-story" data-equation-story={story.id}>
  <small className="equation-kicker">Equation explanation</small>
  <h2>{story.title}</h2><p className="equation-purpose">{story.purpose}</p>
  {story.steps.map((step,i)=><section key={step.id} ref={step.id===stepId?selected:null}
    className={'equation-step'+(step.id===stepId?' selected-equation':'')} data-equation-step={step.id}>
   <h3>{story.steps.length>1?`Step ${i+1}`:'How it works'}</h3>
   <p>{step.inputs}</p><p>{step.operation}</p><p className="equation-outcome">{step.output_meaning}</p>
   {step.example&&<p><strong>Example (illustration): </strong>{step.example}</p>}
   <EquationMath step={step}/>
   {step.display_math&&<details className="equation-original"><summary>Original source notation</summary><pre className="source-equation">{step.expression}</pre></details>}
   {!!step.symbols.length&&<dl className="equation-symbols">{step.symbols.map((s,j)=><React.Fragment key={j}>
    <dt>{s.symbol}</dt><dd>{s.ground_id?<button className="term" onClick={()=>showGround(s.ground_id)}>{s.meaning}</button>:s.meaning}</dd>
   </React.Fragment>)}</dl>}
   <button onClick={()=>showSource?.({title:story.title,source_refs:[step.source_ref]})}>Source equation</button>
  </section>)}
 </div>;
}

export function EquationButtons({refs=[],data}){
 const unique=[...new Map(refs.map(ref=>[JSON.stringify([ref.story_id,ref.step_id]),ref])).values()];
 return unique.map(ref=>{
  const story=data.model.equationStories?.get(ref.story_id);
  if(!story)return null;
  const step=story.steps.find(s=>s.id===ref.step_id);
  if(!step)return null;
  return <React.Fragment key={JSON.stringify([ref.story_id,ref.step_id])}>
   {step.display_math?.placement==='inline'&&<EquationMath step={step} inline/>}
   <button className="equation-button nodrag nopan"
   data-equation-ref={`${ref.story_id}/${ref.step_id}`} title={story.title}
   aria-label={`Equation: ${story.title}${story.steps.length>1?` — step ${story.steps.indexOf(step)+1}`:''}`}
   onClick={e=>{e.stopPropagation();data.onEquation(ref)}}>Equation</button></React.Fragment>;
 });
}
