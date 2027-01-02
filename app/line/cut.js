// removes named top-level functions and consts: node cut.js file.js name name ...
const fs=require('fs');let acorn;for(const p of[__dirname+'/node_modules/acorn','/tmp/ac/node_modules/acorn','acorn'])try{acorn=require(p);break}catch(e){}
const s=fs.readFileSync(process.argv[2],'utf8'),want=new Set(process.argv.slice(3)),hit=new Set(),cut=[];
for(const n of acorn.parse(s,{ecmaVersion:'latest',sourceType:'script'}).body){
 if(n.type==='FunctionDeclaration'&&want.has(n.id.name)){cut.push([n.start,n.end]);hit.add(n.id.name)}
 if(n.type==='VariableDeclaration'){const k=n.declarations.filter(d=>want.has(d.id.name));if(!k.length)continue;k.forEach(d=>hit.add(d.id.name));
  const keep=n.declarations.filter(d=>!want.has(d.id.name));cut.push([n.start,n.end,keep.length?n.kind+' '+keep.map(d=>s.slice(d.start,d.end)).join(',')+';':''])}}
const miss=[...want].filter(x=>!hit.has(x));if(miss.length){console.error('not found: '+miss);process.exit(1)}
let o=s;for(const[a,b,r]of cut.sort((x,y)=>y[0]-x[0]))o=o.slice(0,a)+(r||'')+o.slice(b);console.error('removed '+hit.size+' old pieces');process.stdout.write(o);
