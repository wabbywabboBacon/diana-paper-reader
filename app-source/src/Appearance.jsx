import React, {useLayoutEffect, useRef, useState} from 'react';
import {applyTheme, metrics, presets, ranges, readTheme, saveTheme, validateTheme} from './theme.js';
import './appearance.css';

const palettes = [
  ['Paper and text', {canvas:'Canvas', surface:'Card', ink:'Text', muted:'Secondary text', accent:'Links', rule:'Borders', wash:'Selection', warning:'Attention'}],
  ['Blocks', {'block-1':'First', 'block-2':'Second', 'block-3':'Third', 'block-4':'Fourth'}],
  ['Connections', {'edge-process':'Process', 'edge-supports':'Supports', 'edge-challenges':'Challenges', 'edge-explains':'Explains', 'edge-motivates':'Motivates', 'edge-neutral':'Mixed'}]
];

function downloadTheme(theme) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([JSON.stringify(validateTheme(theme), null, 2)+'\n'], {type:'application/json'}));
  a.download = (theme.name.toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'') || 'diana')+'.theme.json';
  a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),1000);
}

export default function Appearance({onMetricsChange,cardWidth=330,onWidthChange}) {
  const [width,setWidth]=useState(cardWidth);
  const [theme, setTheme] = useState(readTheme);
  const [open, setOpen] = useState(false);
  const [message, setMessage] = useState('');
  const dialog = useRef(null);
  const file = useRef(null);
  const before = useRef(theme);
  const [temporary,setTemporary] = useState(false);
  useLayoutEffect(()=>applyTheme(theme),[theme]);
  useLayoutEffect(()=>{
    if(open) dialog.current.showModal();
    else dialog.current.close();
  },[open]);
  const change = patch => {
    setMessage('');
    setTheme({...theme, ...patch, name:presets.some(p=>p.name===theme.name) ? 'Custom' : theme.name});
  };
  const importTheme = async event => {
    const input = event.target;
    const selected = input.files?.[0];
    input.value = '';
    if(!selected) return;
    try {
      if(selected.size>65536) throw new Error('Choose a theme file smaller than 64 KB.');
      const parsed = validateTheme(JSON.parse(await selected.text()));
      if (dialog.current?.open) { setTheme(parsed); setMessage(''); }
    } catch(e) {
      setMessage(e instanceof SyntaxError ? 'This file is not valid JSON.' : e.message);
    }
  };
  const apply = () => {
    setTemporary(!saveTheme(theme));
    // Only committed typography changes should rearrange the user's map.
    if(width!==cardWidth)onWidthChange?.(width);
    else if(metrics(theme)!==metrics(before.current)) onMetricsChange?.();
    setOpen(false);
  };
  const cancel = () => {setTheme(before.current); setOpen(false);};
  const slider = (label,key,unit) => <label className="appearance-slider">{label}
    <input aria-label={label} type="range" value={theme[key]} min={ranges[key][0]} max={ranges[key][1]}
      onChange={e=>change({[key]:e.target.valueAsNumber})}/>
    <output>{theme[key]}{unit}</output>
  </label>;

  return <>
    <button className="appearance-trigger" aria-haspopup="dialog" onClick={()=>{
      before.current=theme;setWidth(cardWidth);setMessage('');setOpen(true);
    }}><svg width="16" height="16" viewBox="0 0 20 20" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.6">
      <circle cx="10" cy="10" r="7.5"/><path fill="currentColor" stroke="none" d="M10 2.5a7.5 7.5 0 0 0 0 15Z"/>
    </svg>Appearance</button>
    <dialog className="appearance-panel" aria-labelledby="appearance-title" ref={dialog}
      onCancel={e=>{e.preventDefault(); cancel();}}>
      {open && <>
        <div className="appearance-top"><h2 id="appearance-title">Appearance</h2>
          <button onClick={cancel} aria-label="Cancel appearance changes">×</button></div>
        <div className="appearance-scroll">
          <div className="appearance-options">
            {presets.map(p=><button key={p.name} aria-pressed={JSON.stringify(p)===JSON.stringify(theme)}
              onClick={()=>{setTheme(p);setMessage('');}}>
              <span className="appearance-sample" aria-hidden="true" style={{background:p.colors.canvas,color:p.colors.ink}}>
                <span style={{background:p.colors.surface,borderColor:p.colors.rule}}>Aa</span>
              </span>{p.name}
            </button>)}
          </div>
          <div className="appearance-fields">
            <label>Typeface<select aria-label="Typeface" value={theme.typeface} onChange={e=>change({typeface:e.target.value})}>
              <option value="serif">Georgia</option><option value="sans">Sans serif</option><option value="book">Palatino</option>
            </select></label>
            {slider('Text size','textSize','px')}{slider('Spacing','spacing','%')}
            {onWidthChange&&<label className="appearance-slider">Card width
              <input aria-label="Card width" type="range" min="280" max="640" step="10" value={width}
                onChange={e=>setWidth(e.target.valueAsNumber)}/><output>{width}px</output>
            </label>}
          </div>
          <details><summary>Card shape</summary>
            {slider('Corners','radius','px')}{slider('Shadow','shadow','%')}</details>
          {palettes.map(([title,items])=><details key={title}><summary>{title}</summary>
            <div className="appearance-swatches">{Object.entries(items).map(([key,label])=>
              <label key={key}><input type="color" value={theme.colors[key]} aria-label={label+' color'}
                onChange={e=>change({colors:{...theme.colors,[key]:e.target.value}})}/>{label}</label>
            )}</div>
          </details>)}
          <div className="appearance-files">
            <button onClick={()=>file.current.click()}>Import theme</button>
            <input hidden type="file" accept="application/json,.json" aria-label="Choose theme file" ref={file} onChange={importTheme}/>
            <button onClick={()=>downloadTheme(theme)}>Export theme</button>
          </div>
          <p>{temporary ? 'Storage unavailable. This theme lasts until you close the reader. Export it to keep a copy.' :
            'These settings follow you across papers in this reader. Export a theme to use it in another copy.'}</p>
        </div>
        {message&&<p className="appearance-error" role="alert">{message}</p>}
        <div className="appearance-bottom">
          <button onClick={()=>{setTheme(presets[0]);setMessage('');}}>Reset</button>
          <button onClick={cancel}>Cancel</button>
          <button className="appearance-apply" onClick={apply}>Apply</button>
        </div>
      </>}
    </dialog>
  </>;
}
