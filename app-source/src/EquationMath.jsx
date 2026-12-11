import React,{useEffect,useRef,useState} from 'react';
import katex from 'katex';

// Typesetting is display-only. The compiler binds the reviewed markup to the
// exact source expression; KaTeX never replaces that authoritative expression.
export default function EquationMath({step,inline=false}){
 const display=step.display_math;
 const element=useRef(null),[overflow,setOverflow]=useState(false);
 useEffect(()=>{
  const node=element.current;if(!node)return;
  let active=true;
  const measure=()=>{if(active)setOverflow(node.scrollWidth>node.clientWidth+1)};
  const observer=new ResizeObserver(measure);observer.observe(node);measure();
  document.fonts?.ready.then(measure);
  return()=>{active=false;observer.disconnect()};
 },[display?.latex,inline]);
 if(!display)return inline?null:<pre className="source-equation" aria-label="Equation from the paper">{step.expression}</pre>;
 let html;
 try {
  html=katex.renderToString(display.latex,{displayMode:!inline,throwOnError:true,
   strict:'error',trust:false,output:'htmlAndMathml',maxExpand:1000,maxSize:20});
 } catch {
  return <span className={'equation-fallback'+(inline?' inline-equation':'')} role="note">
   <span className="source-math-text">{step.expression}</span>
   <small>Typesetting unavailable; showing source notation.</small>
  </span>;
 }
 return <><span ref={element} className={inline?'inline-equation':'display-equation'}
  tabIndex={overflow?0:undefined} aria-label={overflow?'Equation; scroll horizontally to read all terms':undefined}
  data-math-placement={inline?'inline':'detail'} dangerouslySetInnerHTML={{__html:html}}/>
  {overflow&&!inline&&<small className="equation-scroll-hint">Scroll horizontally to read the full equation.</small>}</>;
}
