import ELK from 'elkjs/lib/elk.bundled.js';
const elk=new ELK();
self.onmessage=async({data})=>{
  try {self.postMessage({id:data.id,graph:await elk.layout(data.graph)});}
  catch(error){self.postMessage({id:data.id,error:error.message});}
};
