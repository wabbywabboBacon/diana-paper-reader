import {readFileSync} from 'node:fs';
import {prepareData,scopeFor} from './src/map-model.js';
try {
  if(!process.argv[2])throw new Error('Usage: node validate-reading.mjs FILE');
  const model=prepareData(JSON.parse(readFileSync(process.argv[2],'utf8')));
  for(const part of Object.keys(model.raw.roots))scopeFor(model,{mode:'section',section:part});
  for(const id of model.cards.keys())scopeFor(model,{mode:'focus',focusId:id});
  console.log(JSON.stringify({valid:true,cards:model.cards.size,links:model.raw.links.length,claims:model.raw.claims.length,grounds:model.grounds.size}));
}catch(error){console.error('Invalid reading file: '+error.message);process.exitCode=1;}
