import {test} from 'node:test';
import assert from 'node:assert/strict';
import {applyTheme,metrics,presets,validateTheme} from '../src/theme.js';

test('all built-in themes are independently portable data and expose every edge color',()=>{
  for(const preset of presets) {
    const imported=validateTheme(JSON.parse(JSON.stringify(preset)));
    assert.deepEqual(imported,preset);
    const css=new Map(), root={dataset:{},style:{setProperty:(k,v)=>css.set(k,v)}};
    applyTheme(imported,root);
    assert.equal(root.dataset.appearance,preset.mode);
    for(const type of ['neutral','process','supports','explains','motivates','challenges'])
      assert.match(css.get('--edge-'+type),/^#[a-f0-9]{6}$/i);
    assert.equal(css.get('--statement-size'),preset.textSize+'px');
    assert.equal(metrics(imported),metrics({...imported,radius:12,colors:{}}));
    assert.notEqual(metrics(imported),metrics({...imported,textSize:23}));
  }
});

test('theme data cannot load stylesheets or carry extra fields into the export',()=>{
  const base=presets[0];
  assert.deepEqual(validateTheme({...base,paper:{},colors:{...base.colors,extra:'ignored'}}),base);
  for(const bad of [null,{}, {...base,version:2}, {...base,name:''}, {...base,typeface:'__proto__'},
      {...base,spacing:400},{...base,textSize:'20px'}, {...base,typeface:['sans']}, {...base,colors:{}},
      {...base,colors:{...base.colors,ink:'url(https://example.invalid/)'}}])
    assert.throws(()=>validateTheme(bad));
});
