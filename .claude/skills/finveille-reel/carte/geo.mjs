import fs from 'fs'; import {geoNaturalEarth1, geoPath} from 'd3-geo';
const g=JSON.parse(fs.readFileSync('dl/ne.geojson'));
g.features=g.features.filter(f=>f.properties.CONTINENT!=='Antarctica');
const pr=geoNaturalEarth1().fitSize([1040,560],g); const p=geoPath(pr);
const out=g.features.map(f=>({a:f.properties.ADM0_A3,c:f.properties.CONTINENT,s:f.properties.SUBREGION,d:p(f).replace(/(\.\d)\d+/g,'$1')}));
const A={france:[2.5,46.5],europe:[18,50],usa:[-99,39],namerica:[-100,45],americas:[-80,15],latam:[-60,-15],japan:[138,36],china:[104,34],asia:[105,25],nasia:[120,38],rapac:[125,-5],sapmena:[60,15],mideast:[48,25],other:[25,0],india:[78,22]};
const anc={}; for(const k in A) anc[k]=pr(A[k]).map(v=>Math.round(v));
fs.writeFileSync('geo.json',JSON.stringify({countries:out,anchors:anc}));
console.log(out.length, JSON.stringify(anc), [...new Set(out.map(o=>o.s))].join('|'));
