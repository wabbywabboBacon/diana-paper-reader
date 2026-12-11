import {Handle,Position} from '@xyflow/react';

// Either end of a scientific arrow can face any direction on the reading map.
export default function ConnectionHandles(){
 return ['source','target'].flatMap(type=>Object.entries({left:Position.Left,right:Position.Right,top:Position.Top,bottom:Position.Bottom}).map(([side,position])=><Handle key={`${type}-${side}`} id={`${type}-${side}`} type={type} position={position}/>));
}
