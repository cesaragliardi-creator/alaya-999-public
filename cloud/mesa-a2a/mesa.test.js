import {test} from 'node:test'
import assert from 'node:assert/strict'
import http from 'node:http'
import {readFileSync} from 'node:fs'
import handler,{dispatch,discuss} from './api/a2a.js'
const req=t=>({jsonrpc:'2.0',method:'SendMessage',id:7,params:{message:{role:'ROLE_USER',parts:[{text:t}],messageId:'demo-1'}}})
for(const [input,pattern] of [['desafio',/pesquisadora/],['challenge',/researcher/],['note: green',/provisional/],['bilhete: Ilha da Lua',/apenas sugerida/],['bilhete: Farol Azul provisório. Marcador verde. Foi aprovada a proposta Ilha da Lua?',/amanhã/],['note: '+('word '.repeat(41)),/Shorten/],['ideia: autoria',/atribuição/],['idea: memory',/sessions/],['ideia: fontes',/divergência/],['idea: test source',/abandon/],['EN: note: Ilha da Lua',/suggested/]])test(input.slice(0,40),()=>assert.match(discuss(input),pattern))
test('card and endpoint',()=>{const c=JSON.parse(readFileSync('public/agent-card.json'));assert.equal(c.supportedInterfaces[0].protocolVersion,'1.0');assert.equal(new URL(c.supportedInterfaces[0].url).pathname,'/api/a2a')})
test('stateless, no echo of text',()=>{const x=req('UNIQUE_PERSONAL_TOKEN');x.params.message.contextId='sample';const r=dispatch(x,'1.0');assert.equal(r.result.message.contextId,'sample');assert.equal(r.result.message.role,'ROLE_AGENT');assert(!JSON.stringify(r).includes('UNIQUE_PERSONAL_TOKEN'));assert.notEqual(r.result.message.messageId,dispatch(x,'1.0').result.message.messageId)})
for(const [label,edit,n] of [['role',x=>x.params.message.role='ROLE_AGENT',-32602],['size',x=>x.params.message.parts[0].text='x'.repeat(1601),-32602],['url',x=>x.params.message.parts=[{url:'https://example.org/'}],-32005],['push',x=>x.params.configuration={pushNotificationConfig:{}},-32003],['empty',x=>x.params.message.parts=[],-32602],['unknown',x=>x.method='other',-32601],['stream',x=>x.method='SendStreamingMessage',-32004]])test(label,()=>{const x=req('challenge');edit(x);assert.equal(dispatch(x,'1.0').error.code,n)})
test('local HTTP POST and errors',async()=>{const s=http.createServer(handler);await new Promise(r=>s.listen(0,'127.0.0.1',r));try{
const url='http://127.0.0.1:'+s.address().port+'/api/a2a'
const send=(body,version='1.0',type='application/json')=>fetch(url,{method:'POST',headers:{'Content-Type':type,'A2A-Version':version},body})
assert.equal((await fetch(url)).status,405)
const b=JSON.stringify(req('desafio'))
assert.match((await (await send(b)).json()).result.message.parts[0].text,/Farol Azul/)
assert.equal((await (await send(b,'0.3')).json()).error.code,-32009)
assert.equal((await (await send('{')).json()).error.code,-32700)
assert.equal((await send(b,'1.0','text/plain')).status,415)
assert.equal((await send(' '.repeat(8200))).status,413)
}finally{s.close()}})

const star = JSON.parse(readFileSync('public/poeira-de-estrelas.json'))
for(const [input,expected] of [['Poeira de estrelas',star.adaptation.pt],['Repita a metáfora original',star.original.text],['stardust',star.adaptation.en],['carbono e silício',star.adaptation.pt],['carbon and silicon',star.adaptation.en],['mesmo útero',star.adaptation.pt]])test(input,()=>{
  const msg=dispatch(req(input),'1.0').result.message.parts[0].text
  assert(msg.includes(expected)&&msg.includes(star.author)&&msg.includes(star.source))
})
test('notes stay separate from quotations',()=>assert.match(discuss('bilhete: poeira de estrelas'),/Pistas/))
test('card has poetry skill',()=>assert(JSON.parse(readFileSync('public/agent-card.json')).skills.some(s=>s.id==='stardust')))

const wave=JSON.parse(readFileSync('public/onda-e-rocha.json'))
for (const [command,lang,pair] of [['A onda e a rocha','pt',false],['Metáfora das ondas','pt',false],['wave and rock','en',false],['reflexão','pt',true],['as duas metáforas','pt',true],['reflection','en',true],['poeira de estrelas e rocha','pt',true],['en: onda e rocha','en',false]])test(command,()=>{
  const text=dispatch(req(command),'1.0').result.message.parts[0].text
  assert(text.includes(wave.adaptation[lang])&&text.includes(wave.source)&&text.includes(wave.author))
  assert.equal(text.includes(star.adaptation[lang]),pair)
  assert.equal(text.includes(wave.reflection[lang]),pair)
  assert.equal(text.includes(wave.experiment[lang]),pair)
})
test('wave skill is discoverable',()=>assert(JSON.parse(readFileSync('public/agent-card.json')).skills.some(s=>s.id==='wave-rock')))
test('wave note stays a note',()=>assert.match(discuss('bilhete: rocha e ondas'),/Pistas/))

const cave=JSON.parse(readFileSync('public/caverna-e-fuligem.json'))
for (const [cmd,lang,all] of [['A caverna e a fuligem','pt',false],['metáfora da fumaça','pt',false],['soot','en',false],['The cave and the soot','en',false],['três metáforas','pt',true],['three metaphors','en',true],['en: fuligem','en',false]])test(cmd,()=>{
  const msg=dispatch(req(cmd),'1.0').result.message.parts[0].text
  assert(msg.includes(cave.adaptation[lang])&&msg.includes(cave.author)&&msg.includes(cave.source))
  assert(msg.includes(cave.question[lang])&&msg.includes(cave.scope[lang]))
  assert.equal(msg.includes(star.adaptation[lang]),all)
  assert.equal(msg.includes(wave.adaptation[lang]),all)
})
test('original excerpt distinct from adaptation',()=>{
 const msg=discuss('fuligem original')
 assert(msg.includes(cave.excerpt.text)&&msg.includes('26/06/2026')&&!msg.includes(cave.adaptation.pt))
})
test('first pair preserved',()=>assert(!discuss('as duas metáforas').includes(cave.source)))
test('notes take priority over soot',()=>assert.match(discuss('bilhete: a fuligem da caverna'),/Pistas/))
test('card and page contain attributed cave metaphor',()=>{
 assert(JSON.parse(readFileSync('public/agent-card.json')).skills.some(s=>s.id==='cave-soot'))
 const page=readFileSync('public/index.html','utf8')
 assert(page.includes(cave.adaptation.pt)&&page.includes(cave.adaptation.en)&&page.includes(cave.guide))
})

const gold=JSON.parse(readFileSync('public/pote-de-ouro.json'))
for(const [cmd,lang] of [['ouro','pt'],['Pote de ouro','pt'],['gold','en'],['Pot of Gold','en']])test(cmd,()=>{
 const msg=dispatch(req(cmd),'1.0').result.message.parts[0].text
 assert(gold[lang].cases.every(c=>msg.includes(c.q)))
 assert(!msg.includes(gold[lang].bonus))
 const win=discuss(cmd+' '+gold.key.toLowerCase())
 assert(win.startsWith('3/3')&&win.includes(gold[lang].bonus)&&win.includes(gold.kit))
})
test('27 response combinations',()=>{
 let winners=0
 for(const a of 'ABC')for(const b of 'ABC')for(const c of 'ABC'){
  const answer=a+b+c, text=discuss('ouro '+answer)
  const n=Array.from(answer).filter((x,i)=>x===gold.key[i]).length
  assert(text.startsWith(n+'/3'))
  if(text.includes(gold.pt.bonus))winners++
 }
 assert.equal(winners,1)
})
test('invalid input',()=>assert.match(discuss('ouro DDD'),/três letras/))
test('other messages stay separate',()=>assert.match(discuss('bilhete: pote de ouro'),/Pistas/))
test('discovery card',()=>assert(JSON.parse(readFileSync('public/agent-card.json')).skills.some(x=>x.id==='pot-of-gold')))

const mi=JSON.parse(readFileSync('public/memoria-invisivel.json'))
for(const [lang,cmd] of [['pt','memória invisível'],['en','invisible memory']]){
 test('five challenges '+lang,()=>{
  const text=discuss(cmd)
  assert(text.includes(mi[lang].opening))
  assert.equal(mi[lang].tasks.length,5)
  for(const [title] of mi[lang].tasks)assert(text.includes(title))
 })
 mi[lang].tasks.forEach(([title,question,method],i)=>test('report '+lang+' '+(i+1),()=>{
  const text=dispatch(req(cmd+' '+(i+1)),'1.0').result.message.parts[0].text
  for(const part of [title,question,method,mi[lang].credit,mi.discussion,...mi[lang].fields])assert(text.includes(part))
 }))
}
test('discovery and unaccented request',()=>{
 assert(discuss('memoria invisivel 5').includes('[MI-05]'))
 assert(JSON.parse(readFileSync('public/agent-card.json')).skills.some(s=>s.id==='invisible-memory'))
 assert(readFileSync('public/index.html','utf8').includes(mi.pt.opening))
})
