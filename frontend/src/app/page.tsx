'use client'
import {useState,useRef,useEffect} from 'react'
import Markdown from 'react-markdown'
import rehypeHighlight from 'rehype-highlight'
import {Layers,ArrowUp,ArrowRight,GitBranch,FileCode2,PanelLeft,Plus,RefreshCw,BookOpen,FolderGit2,LoaderCircle,Code2,MessageSquare,Square,ChevronRight,Cpu,Search,ExternalLink,Copy,Check,Folder,History,PanelRight,X,Trash2,Zap,Hammer} from 'lucide-react'

type Project={repository:string,paths:string[],branch:string,total_chunks:number,total_repo_files:number,description:string|null,language:string|null,commit:string,collection:string,partial:boolean,license?:string|null}
type Source={path:string,url:string,start_line:number,end_line:number,content:string,symbol?:string}
type Profile="balanced"|"fast"|"detailed"
type Metrics={load_s:number|null,prompt_s:number|null,decode_s:number|null,tokens_per_second:number|null,output_tokens:number|null,retrieval_s:number|null}
const profileNames={balanced:"Balanced · 3B",fast:"Fast · 1.5B",detailed:"Detailed · 3B"}
type Focus={path:string,line?:number}
type Turn={guide?:boolean,metrics?:Metrics,question:string,answer:string,sources:Source[],mode:string,first?:string,time?:string,note?:string}
type Chat={id:string,project:Project,turns:Turn[]}
type Event={guide?:boolean,metrics?:Metrics,stage?:string,completed?:number,total?:number,project?:Project,error?:string,sources?:Source[],mode?:string,text?:string,done?:boolean,limited?:boolean}
const remote=process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/,'')
const cloud=!!remote
const api=(remote||'http://127.0.0.1:8000')+'/api/repository/'
const suggestions=['What’s in this repository?','Where is the entry point?','How does the core code work?']
const icons=[BookOpen,Code2,GitBranch]
const STORAGE=cloud?'repomind-cloud-v1':'repomind-v2-workspaces'

async function readEvents(url:string,body:object|undefined,signal:AbortSignal,onEvent:(e:Event)=>void){
 const res=await fetch(url,{method:'POST',headers:body?{'Content-Type':'application/json'}:undefined,body:body?JSON.stringify(body):undefined,signal})
 if(!res.ok||!res.body){const err=await res.json().catch(()=>null);throw Error(typeof err?.detail==='string'?err.detail:'The server is unavailable. Retry shortly.')}
 const reader=res.body.pipeThrough(new TextDecoderStream()).getReader()
 let buffer=''
 try{
  while(true){
   const {value,done}=await reader.read()
   if(done)break
   buffer+=value
   const rows=buffer.split('\n')
   buffer=rows.pop()||''
   for(const line of rows){if(line.trim()){const event:Event=JSON.parse(line);if(event.error)throw Error(event.error);onEvent(event)}}
  }
  if(buffer.trim()){const event:Event=JSON.parse(buffer);if(event.error)throw Error(event.error);onEvent(event)}
 }finally{try{await reader.cancel()}catch{}reader.releaseLock()}
}

// Reconstruct the source text from the highlighted HAST without copying markup.
function nodeText(node:any):string {
 if(!node)return ''
 return node.type==='text'?(node.value||''):(node.children||[]).map(nodeText).join('')
}
function CodeBlock({text,language,children}:{text:string,language:string,children:React.ReactNode}){
 const [state,setState]=useState('')
 async function copy(){try{await navigator.clipboard.writeText(text);setState('Copied')}catch{setState('Select to copy')}}
 useEffect(()=>{if(state){const timeout=setTimeout(()=>setState(''),1800);return()=>clearTimeout(timeout)}},[state])
 return <div className="code-block"><div className="code-toolbar"><span>{language||'code'}</span><button type="button" onClick={copy} aria-label="Copy code block">{state==='Copied'?<Check/>:<Copy/>}{state||'Copy code'}</button></div><pre>{children}</pre></div>
}
function RichText({text}:{text:string}){
 return <Markdown skipHtml rehypePlugins={[rehypeHighlight]} components={{
  img:()=>null,a:({href,children})=><a href={href} target="_blank" rel="noreferrer">{children}</a>,
  pre:({node,children})=>{
   const cls=node?.children.find((child:any)=>child.tagName==='code') as any
   const lang=(cls?.properties?.className||[]).find?.((v:any)=>typeof v==='string'&&v.startsWith('language-'))?.slice(9)||'code'
   return <CodeBlock text={nodeText(node)} language={lang}>{children}</CodeBlock>
  }
 }}>{text}</Markdown>
}
function normalizeRepo(raw:string):string {
 const value=raw.trim()
 let path=value
 if(/^https?:\/\//i.test(value)){
  try{const parsed=new URL(value);if(parsed.hostname.toLowerCase()!=='github.com'||parsed.username||parsed.password||parsed.port)return '';path=parsed.pathname.replace(/^\//,'')}catch{return ''}
 }
 path=path.replace(/\/$/,'').replace(/\.git$/i,'')
 return /^[\w-]+\/[\w.-]+$/.test(path)&&!['.','..'].includes(path.split('/')[1])?path:''
}
function snippet(s:Source){
 const ext=s.path.split('.').pop()?.toLowerCase()
 const langs:Record<string,string>={py:'python',js:'javascript',jsx:'javascript',ts:'typescript',tsx:'typescript',rs:'rust',go:'go',java:'java',html:'xml',css:'css',md:'markdown',json:'json',toml:'ini',sh:'bash',sql:'sql',rb:'ruby',php:'php',cs:'csharp',cpp:'cpp'}
 const fence='\x60'.repeat(Math.max(3,...(s.content.match(/`+/g)||[]).map(v=>v.length+1)))
 return fence+(langs[ext||'']||'plaintext')+'\n'+s.content+'\n'+fence
}

export default function Page(){
 const [url,setUrl]=useState('')
 const [chats,setChats]=useState<Chat[]>([])
 const [active,setActive]=useState<string|null>(null)
 const [ready,setReady]=useState(false)
 const [question,setQuestion]=useState('')
 const [busy,setBusy]=useState('')
 const [profile,setProfile]=useState<Profile>('balanced')
 const [guide,setGuide]=useState(false)
 const [targetStack,setTargetStack]=useState('')
 const [focus,setFocus]=useState<Focus|undefined>()
 const [warmNotice,setWarmNotice]=useState('')
 const [stage,setStage]=useState('')
 const [progress,setProgress]=useState(0)
 const [error,setError]=useState('')
 const [side,setSide]=useState(false)
 const [explorer,setExplorer]=useState(false)
 const [filter,setFilter]=useState('')
 const [copied,setCopied]=useState(-1)
 const abort=useRef<AbortController|null>(null)
 const feed=useRef<HTMLDivElement>(null)
 const input=useRef<HTMLInputElement>(null)
 const follow=useRef(true)
 const chat=chats.find(c=>c.id===active)
 const project=chat?.project
 const turns=chat?.turns||[]
 useEffect(()=>{try{const saved=JSON.parse(localStorage.getItem(STORAGE)||'null');if(saved?.chats){setChats(saved.chats);setActive(saved.active||null);if(['balanced','fast','detailed'].includes(saved.profile))setProfile(saved.profile)}}catch{}setReady(true)},[])
 useEffect(()=>{if(ready&&!busy){try{localStorage.setItem(STORAGE,JSON.stringify({chats,active,profile}))}catch{setError('Browser storage is full. This conversation may not be saved.')}}},[ready,busy,chats,active,profile])
 useEffect(()=>{if(feed.current&&follow.current)feed.current.scrollTop=feed.current.scrollHeight},[turns,active,stage])
 function activate(id:string|null){setActive(id);setError('');setFilter('');setQuestion('');setCopied(-1);setSide(false);setGuide(false);setWarmNotice('');setFocus(undefined);follow.current=true}
 function makeChat(p:Project){const c={id:crypto.randomUUID(),project:p,turns:[]};setChats(old=>[c,...old]);activate(c.id);return c}
 function reset(){activate(null);setUrl('');setExplorer(false)}
 async function ask(q:string,target:Chat|undefined=chat,automatic=false){
  if(!q.trim()||!target||(!automatic&&busy))return
  if(/^https?:\/\//i.test(q.trim())&&normalizeRepo(q)){setError('Use Connect repository to index a GitHub URL, then ask about its code.');return}
  const start=performance.now(), elapsed=()=>((performance.now()-start)/1000).toFixed(1)+'s'
  const prior=target.turns
  const useGuide=!automatic&&guide
  const selectedFocus=automatic?undefined:focus
  const turn:Turn={question:q.trim(),answer:'',sources:[],mode:'Searching code',guide:useGuide}
  const update=()=>setChats(old=>old.map(c=>c.id===target.id?{...c,turns:[...prior,{...turn}]}:c))
  follow.current=true;setQuestion('');setFocus(undefined);setBusy('ask');setStage('Searching code…');setError('');update()
  const ctrl=new AbortController();abort.current=ctrl
  try{
   const history=prior.filter(t=>t.time).slice(-2).map(t=>({question:t.question.slice(0,700),answer:t.answer.slice(0,4000)}))
   await readEvents(api+target.project.repository+'/stream',{question:turn.question,history,commit:target.project.commit,profile,task:automatic?"explain":useGuide?"guide":"auto",target_stack:automatic?"":targetStack,focus:selectedFocus},ctrl.signal,item=>{
    if(item.stage)setStage(item.stage)
    if(item.sources){turn.sources=item.sources;turn.mode=item.mode||'Qwen';turn.guide=!!item.guide;setStage('Generating answer…')}
    if(item.text){turn.first??=elapsed();turn.answer+=item.text}
    if(item.done){turn.time=elapsed();turn.metrics=item.metrics;if(item.limited)turn.note='Answer limit reached. Switch to Detailed or ask a follow-up.'}
    update()
   })
   if(!turn.time)throw Error('Response interrupted. Try again.')
  }catch(e){turn.note=ctrl.signal.aborted?'Stopped':String(e);turn.mode='Incomplete'}
  finally{update();setBusy('');setStage('');abort.current=null}
 }
 async function index(refresh=false){
  if(busy)return
  setError('')
  const name=normalizeRepo(refresh?project?.repository||'':url)
  if(cloud&&!['psf/requests','expressjs/express'].includes(name.toLowerCase())){setError('Choose Requests or Express for the public demo.');return}
  if(!name){setError('Enter a public GitHub repository URL or owner/repository.');return}
  setBusy('index');setProgress(0);setStage('Connecting to GitHub…')
  const ctrl=new AbortController();abort.current=ctrl
  let indexed:Project|undefined
  try{
   await readEvents(api+name+'/index-stream'+(refresh?'?refresh=true':''),undefined,ctrl.signal,e=>{
    if(e.stage)setStage(e.stage)
    if(e.total&&e.completed!=null)setProgress(Math.round(e.completed/e.total*100))
    if(e.project)indexed=e.project
   })
   if(!indexed)throw Error('Indexing interrupted.')
   const c=makeChat(indexed);setUrl('');setExplorer(window.innerWidth>1000);setProgress(0)
   // Automatically generate an actual grounded overview.
   void ask('Give me a concise overview of this repository, its purpose and core structure.',c,true)
  }catch(e){setError(e instanceof TypeError?(cloud?'The demo server may be waking up. Try again shortly.':'Start the backend on port 8000.'):String(e));setBusy('');setStage('');abort.current=null}
 }
 async function preload(){
  if(busy)return
  setBusy('warm');setWarmNotice('');setError('');setStage('Loading local model…')
  try{
   const response=await fetch('http://127.0.0.1:8000/api/model/warmup',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({profile:guide?'detailed':profile})})
   const data=await response.json()
   if(!response.ok)throw Error(typeof data.detail==='string'?data.detail:'Model unavailable. Check Ollama.')
   setWarmNotice(data.load_s!=null?'Preloaded · '+data.load_s.toFixed(1)+'s':'Preloaded')
  }catch(e){setError(e instanceof TypeError?'Check the backend and Ollama.':String(e))}
  finally{setBusy('');setStage('')}
 }
 const modeSelect=cloud?null:<select aria-label="Response mode" value={guide?"detailed":profile} disabled={!!busy||guide} onChange={e=>{setProfile(e.target.value as Profile);setWarmNotice('')}}>
  <option value="balanced">Balanced · 3B</option><option value="fast">Fast · 1.5B</option><option value="detailed">Detailed · 3B</option>
 </select>
 const warmButton=cloud?null:<button className="warm" type="button" disabled={!!busy} onClick={preload} title="Preload the chosen local model"><Zap/>{busy==='warm'?'Warming…':warmNotice||'Warm model'}</button>
 function useSource(source:Source){
  setGuide(true);setWarmNotice('');setFocus({path:source.path,line:source.start_line})
  setQuestion((`How can I use ${source.symbol||source.path} in my own project? Give implementation steps.`).slice(0,700))
  input.current?.focus()
 }
 function buildFromAnswer(turn:Turn){
  setGuide(true);setWarmNotice('');setFocus(undefined)
  setQuestion((`How can I use the feature discussed here in my own project? ${turn.question}`).slice(0,700))
  input.current?.focus()
 }
 function deleteChat(id:string){setChats(old=>old.filter(c=>c.id!==id));if(active===id)reset()}
 async function copy(text:string,i:number){try{await navigator.clipboard.writeText(text);setCopied(i)}catch{setError('Clipboard unavailable. Select the answer to copy it.')}}
 const fileGroups=project?.paths.filter(p=>p.toLowerCase().includes(filter.toLowerCase())).reduce<Record<string,string[]>>((acc,p)=>{const d=p.includes('/')?p.slice(0,p.lastIndexOf('/')):'Root';(acc[d]??=[]).push(p);return acc},Object.create(null))||{}
 return <main className={(project?'':'landing ')+(side?'show-left ':'')+(explorer?'show-right':'')}>
 <button className="shade" aria-label="Close panels" onClick={()=>{setSide(false);setExplorer(false)}}/>
 <aside className="left">
  <div className="brand"><i><Layers/></i><div>RepoMind<span>Codebase intelligence</span></div></div>
  <button className="new" disabled={!!busy} onClick={reset}><Plus/> Connect repository</button>
  {project&&<button className="secondary" disabled={!!busy} onClick={()=>makeChat(project)}><MessageSquare/> New chat</button>}
  <div className="side-label"><History/> Conversations</div>
  <div className="history">
   {chats.length===0&&<p>No conversations yet.</p>}
   {chats.map(c=><div key={c.id} className={'history-row '+(active===c.id?'selected':'')}>
    <button disabled={!!busy} onClick={()=>{activate(c.id);setExplorer(window.innerWidth>1000)}} title={c.turns.at(-1)?.question||c.project.repository}><MessageSquare/><span>{c.turns.length>1?c.turns[1].question:c.project.repository}<small>{c.project.repository}</small></span></button>
    <button disabled={!!busy} aria-label="Delete conversation" onClick={()=>deleteChat(c.id)}><Trash2/></button>
   </div>)}
  </div>
  <div className="model row"><span className="status-dot"/><Cpu/><div>{cloud?'Groq':'Qwen 2.5 Coder'}<small>{cloud?'Cloud demo':(guide?'Guide · 3B':profileNames[profile])+' · Local'}</small></div></div>
 </aside>
 <section className="workspace">
  <header>{!project&&<div className="wordmark"><Layers/>RepoMind</div>}
   <button className="icon" aria-label="Toggle conversations" onClick={()=>setSide(!side)}>{project?<PanelLeft/>:<History/>}</button>
   {project?<><span className="crumb">{project.repository}</span><ChevronRight/><span>Chat</span>
   <span className="indexed"><span className="status-dot"/>Indexed</span><button className="icon" aria-label="Toggle files" onClick={()=>setExplorer(!explorer)}><PanelRight/></button></>:<a className="glass" href="/demo.html">Guided demo <ArrowRight/></a>}
  </header>
  {!project?<><div className="connect">
   <h1>Ask your <em>codebase.</em></h1>
   <p id="repo-hint">{url.trim()&&!normalizeRepo(url)?"Use a GitHub URL or owner/repository.":cloud?'Choose Requests or Express below to explore the source.':'Paste a public GitHub link. Get answers with line references.'}</p>
   <form onSubmit={e=>{e.preventDefault();index()}}><Code2/><input aria-label="GitHub repository" spellCheck={false} aria-describedby="repo-hint" autoCapitalize="none" autoCorrect="off" autoComplete="off" inputMode="url" placeholder="https://github.com/owner/repo" disabled={!!busy} value={url} onChange={e=>{setUrl(e.target.value);setError("")}}/><button disabled={!!busy||!normalizeRepo(url)}>{busy?<><LoaderCircle className="spin"/>{busy==='warm'?'Warming':'Indexing'}</>:<>Connect<ArrowRight/></>}</button></form>
   {!busy?<div className="examples"><span>Try</span>{(cloud?['psf/requests','expressjs/express']:['fastapi/fastapi','psf/requests']).map(repo=><button key={repo} onClick={()=>{setUrl('https://github.com/'+repo);setError('')}}>{repo}</button>)}</div>:<div role="status" className="index-status"><div>{stage}{progress>0?' · '+progress+'%':''}</div><progress max={100} {...(progress>0?{value:progress}:{})}/></div>}
  </div><div className="dock"><div className="connect-note"><Cpu/> {cloud?'Cloud demo · Prompts and source excerpts go to Groq and Cohere. Use public data only.':'Runs locally with Ollama'}</div><div className="connect-controls">{modeSelect}{warmButton}</div>
  </div></>:<>
   <div ref={feed} className="feed" onScroll={e=>{const f=e.currentTarget;follow.current=f.scrollHeight-f.scrollTop-f.clientHeight<90}}>
    {!turns.length?<div className="welcome">
     <div className="hero"><Layers/></div><h1>Ask about {project.repository.split('/')[1]}</h1><p>{project.description||'Explore the indexed source code.'}</p>
     {suggestions.map((s,i)=>{const Icon=icons[i];return <button disabled={!!busy} key={s} onClick={()=>ask(s)}><Icon/>{s}<ArrowRight/></button>})}
    </div>:turns.map((t,i)=><article key={i}>
     <div className="user">{t.question}</div>
     <div className="by row"><i><Layers/></i><b>RepoMind</b><span>{t.mode}</span></div>
     <div className="prose">{t.answer?<RichText text={t.answer}/>:!t.note&&<div className="thinking"><LoaderCircle className="spin"/>{stage||'Preparing answer…'}</div>}</div>
     {t.note&&<p className="note" role="alert">{t.note}</p>}
     {t.guide&&<div className="guide-note"><Hammer/> Review generated examples before running. <a href={'https://github.com/'+project.repository+'/tree/'+project.commit} target="_blank" rel="noreferrer">Check repository license{project.license&&project.license!=='NOASSERTION'?' ('+project.license+')':''}.</a></div>}
     {t.sources.length>0&&<div className="source-box"><div className="source-label"><BookOpen/> Sources · {t.sources.length}</div>{t.sources.map((s,j)=><details key={j}>
      <summary><span className="source-id">{j+1}</span><span className="source-name">{s.path}<small>L{s.start_line}–{s.end_line}{s.symbol?' · '+s.symbol:''}</small></span><ChevronRight/></summary>
      <div className="source-code"><RichText text={snippet(s)}/><div className="source-actions"><a href={s.url} target="_blank" rel="noreferrer">View lines on GitHub <ExternalLink/></a><button type="button" disabled={!!busy} onClick={()=>useSource(s)}><Hammer/> Use in project</button></div></div>
     </details>)}</div>}
     {t.time&&<div className="timing row"><button className="icon" aria-label="Copy answer" onClick={()=>copy(t.answer,i)}>{copied===i?<Check/>:<Copy/>}</button>First text {t.first} · Total {t.time}<button className="build-action" disabled={!!busy} onClick={()=>buildFromAnswer(t)}><Hammer/> Build with this</button></div>}
     {t.metrics&&<details className="metrics"><summary>Performance {t.metrics.tokens_per_second!=null?`· ${t.metrics.tokens_per_second.toFixed(1)} tok/s`:''}</summary><div>{[['Search',t.metrics.retrieval_s],['Model load',t.metrics.load_s],['Prompt',t.metrics.prompt_s],['Generation',t.metrics.decode_s]].map(([label,seconds])=>typeof seconds==='number'&&<span key={String(label)}>{label}: {seconds.toFixed(2)}s</span>)}{t.metrics.output_tokens!=null&&<span>{t.metrics.output_tokens} tokens</span>}</div></details>}
    </article>)}
   </div>
   <footer><div className="composer">
   {guide&&<div className="guide-settings"><span><Hammer/> Implementation guide · {cloud?'Groq':'Qwen 3B'}</span><input aria-label="Target stack" maxLength={160} value={targetStack} onChange={e=>setTargetStack(e.target.value)} placeholder="Your stack (e.g. Next.js + FastAPI)" disabled={!!busy}/></div>}
   {focus&&<div className="focus-chip"><FileCode2/><span>{focus.path}{focus.line?' · L'+focus.line:''}</span><button aria-label="Clear selected source" type="button" onClick={()=>setFocus(undefined)}><X/></button></div>}
   <form onSubmit={e=>{e.preventDefault();ask(question)}}><input ref={input} maxLength={700} aria-label="Question" placeholder={guide?"What do you want to implement?":"Ask anything about this codebase…"} value={question} onChange={e=>setQuestion(e.target.value)}/>
   {busy==='ask'?<button type="button" aria-label="Stop answer" title="Stop answer" onClick={()=>abort.current?.abort()}><Square/></button>:<button aria-label="Send" disabled={!!busy||!question.trim()}><ArrowUp/></button>}</form><div className="composer-meta"><span className="mode-controls"><button className={'guide-toggle '+(guide?'on':'')} type="button" aria-pressed={guide} disabled={!!busy} title="Get step-by-step integration guidance and copyable usage examples" onClick={()=>{setGuide(!guide);setWarmNotice('');if(guide)setFocus(undefined)}}><Hammer/> Build guide</button>{modeSelect}{warmButton}</span><span className="retrieval-label">Hybrid retrieval</span></div></div>
   <div className="hint">{(busy==='index'||busy==='warm')?stage+(progress?' · '+progress+'%':''):project.partial?'Answers cover the indexed source files. Some repository files are excluded.':'Check source references for important answers.'}</div></footer>
  </>}
  {error&&<div className="error" role="alert">{error}<button aria-label="Dismiss" onClick={()=>setError('')}><X/></button></div>}
 </section>
 {project&&<aside className="right">
  <div className="right-title"><b>Repository</b><button className="icon" aria-label="Close files" onClick={()=>setExplorer(false)}><X/></button></div>
  <div className="repo-info"><a target="_blank" rel="noreferrer" href={'https://github.com/'+project.repository}><FolderGit2/><strong>{project.repository}</strong><ExternalLink/></a><p>{project.description||'Public GitHub repository'}</p><a className="license-link" href={'https://github.com/'+project.repository+'/tree/'+project.commit} target="_blank" rel="noreferrer">License: {project.license&&project.license!=='NOASSERTION'?project.license:'Check on GitHub'}</a><div className="row meta"><GitBranch/>{project.branch}<span>{project.commit?.slice(0,7)}</span></div><div className="stats"><div><b>{project.paths.length}</b><small>Indexed files</small></div><div><b>{project.total_chunks}</b><small>Chunks</small></div></div></div>
  <div className="files"><span>File explorer</span><button hidden={cloud} style={cloud?{display:"none"}:{}} className="icon" disabled={!!busy} onClick={()=>index(true)} aria-label="Refresh from GitHub" title="Refresh from GitHub"><RefreshCw className={busy==='index'?'spin':''}/></button></div>
  <label className="filter"><Search/><input value={filter} onChange={e=>setFilter(e.target.value)} aria-label="Find file" placeholder="Find file"/></label>
  <nav>{Object.entries(fileGroups).sort(([a],[b])=>a==='Root'?-1:b==='Root'?1:a.localeCompare(b)).map(([dir,paths])=><details key={dir} open><summary><Folder/><span>{dir}</span></summary>{paths.map(p=><div className="file" key={p}><button disabled={!!busy} title={'Ask about '+p} onClick={()=>{setQuestion('Explain '+p);input.current?.focus();if(window.innerWidth<=1000)setExplorer(false)}}><FileCode2/><span>{p.split('/').pop()}</span></button><a title="Open file on GitHub" href={'https://github.com/'+project.repository+'/blob/'+project.commit+'/'+p.split('/').map(encodeURIComponent).join('/')} target="_blank" rel="noreferrer"><ExternalLink/></a></div>)}</details>)}</nav>
  <div className="repo-foot">{project.total_repo_files} files in repository · {project.language||'Mixed languages'}</div>
 </aside>}
 </main>
}
