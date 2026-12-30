// Invented cake measurements for layout and navigation tests only.
const nodes = {}, topics = {}, prerequisites = {}, reverse = {}, ranks = {}, edges = [];
export const tree = {nodes, edges, axes:{topics, prerequisites, reverse, ranks}};

function add(id, name, inputs = [], tag = 'Quantity') {
  nodes[id] = {name, definition:name + ' in the fictional bake.', tag, aliases:[]};
  prerequisites[id] = inputs;
  reverse[id] = {prerequisite:[], related:[]};
  ranks[id] = 1 + Math.max(0, ...inputs.map(key => ranks[key]));
  for (const input of inputs) link(id, input, 'prerequisite');
  return id;
}
function link(source, target, type) {
  edges.push({source, target, type});
  reverse[target][type].push(source);
}

// Each mean has eight leaves and seven internal nodes. Comparing individual
// samples with their mean forces lines across several columns.
for (let i = 1; i <= 20; ++i) {
  const children = [];
  function mean(first, last) {
    if (first === last) return add('sample'+i+'_'+first, 'Height '+i+'.'+first);
    const mid = (first + last - 1)/2;
    const inputs = [mean(first, mid), mean(mid + 1, last)];
    const id = first === 1 && last === 8 ? 'batch'+i : 'mean'+i+'_'+first+'_'+last;
    children.push({children:inputs});
    return add(id, 'Mean '+i+' ('+first+' to '+last+')', inputs);
  }
  const batch = mean(1, 8);
  children.push({children:[batch,
    add('first'+i, 'First deviation '+i, [batch,'sample'+i+'_1']),
    add('last'+i, 'Last deviation '+i, [batch,'sample'+i+'_8'])]});
  topics['Batch '+i] = {children};
}

topics.Comparison = {children:[
  add('difference', 'Height difference', ['batch1','batch2']),
  add('tolerance', 'Tolerance'),
  add('minimum', 'Minimum check', ['difference','tolerance'], 'Method'),
  add('maximum', 'Maximum check', ['difference','tolerance'], 'Method'),
  add('combined', 'Combined check', ['minimum','maximum'], 'Method'),
  add('oven', 'Oven', [], 'Concept'),
  add('flour', 'Flour', [], 'Concept')
]};
link('difference', 'sample2_1', 'related');
link('difference', 'oven', 'related');
link('flour', 'difference', 'related');
Object.assign(nodes.difference, {original:true,
  operation:{action:'Subtract the second mean from the first.', inputs:prerequisites.difference}});
export const reading = {entries:{difference:{
  explanation:'Compare mean heights of the first two batches.',
  example:'6 cm minus 5 cm gives 1 cm.', example_kind:'illustration',
  why:'Estimate how much the batches differ.'
}}};
