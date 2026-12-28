// Guard (2026-12-28): the page's refresh once called itself forever (a careless text replace) and froze the user's PC. Fails if any
// "const name=()=>{ name(" one-liner calls itself, or if a script block doesn't parse. Run: node tools/check_page.mjs
import fs from 'fs'; const h=fs.readFileSync(new URL('../index.html',import.meta.url),'utf8'); let bad=0;
for(const m of h.matchAll(/<script(?![^>]*src)[^>]*>([\s\S]*?)<\/script>/g)){ try{ new Function(m[1]); }catch(e){ bad++; console.log('SYNTAX',e.message); }
  for(const f of m[1].matchAll(/(?:const|let)\s+(\w+)=\([^)]*\)=>\{\s*\1\(/g)){ bad++; console.log('CALLS ITSELF:',f[0]); } }
console.log(bad?`${bad} problem(s)`:'page ok'); process.exit(bad?1:0);
