import {writeFileSync, existsSync,readFileSync} from 'node:fs';
import {createRequire} from 'node:module';
import {dirname, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';

const directory = dirname(fileURLToPath(import.meta.url));
const dependencyDirectory = process.env.DIANA_BUILD_DEPS || directory;
const require = createRequire(resolve(dependencyDirectory, 'package.json'));
const {build} = require('esbuild');
const common = {absWorkingDir:directory, nodePaths:[resolve(dependencyDirectory,'node_modules')],
  bundle:true, write:false, minify:true, jsx:'automatic', format:'iife',
  loader:{'.woff2':'dataurl','.woff':'dataurl','.ttf':'dataurl'},
  define:{'process.env.NODE_ENV':'"production"'}};
const generic = true;
const app = await build({...common, entryPoints:[generic?'src/generic.jsx':'src/main.jsx'], outfile:'app.js'});
let worker = '';
if (existsSync(resolve(directory,'src/elk-worker.js'))) {
  const result = await build({...common,entryPoints:['src/elk-worker.js']});
  worker = result.outputFiles[0].text;
}
const js = app.outputFiles.find(f=>f.path.endsWith('.js')).text;
const routingWorker=await build({...common,entryPoints:['src/routing-worker.js']});
const css = app.outputFiles.find(f=>f.path.endsWith('.css'))?.text ?? '';
const escape = s => s.replace(/<\/script/gi,'<\\/script');
const mathLicense=readFileSync(resolve(dirname(require.resolve('katex/package.json')),'LICENSE'),'utf8');
const html = `<!doctype html><!-- Bundled KaTeX license:\n${mathLicense.replaceAll('--','—')}\n--><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Diana · Paper map</title><style>${css}</style></head><body><div id="root"></div><script>window.__ELK_WORKER_SOURCE__=${escape(JSON.stringify(worker))};window.__ROUTING_WORKER_SOURCE__=${escape(JSON.stringify(routingWorker.outputFiles[0].text))};</script><script>${escape(js)}</script></body></html>`;
const outputOption=process.argv.indexOf('--output');
if(outputOption>=0&&(!process.argv[outputOption+1]||process.argv[outputOption+1].startsWith('--')))throw new Error('--output requires a file path');
const output = outputOption>=0 ? resolve(process.argv[outputOption+1]) : resolve(directory,'../reader/index.html');
(await import('node:fs')).mkdirSync(dirname(output), {recursive:true});
writeFileSync(output,html);
console.log(`Built offline index.html (${Buffer.byteLength(html)} bytes); no network dependencies.`);
