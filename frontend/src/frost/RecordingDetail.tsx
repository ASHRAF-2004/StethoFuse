import {lt} from '../studio/locale';
import {tx} from '../studio/locale';
import {useRef,useState,type ReactNode} from 'react';
import {Link,Navigate} from 'react-router-dom';
import {ArrowLeft,LockSimple,ShareNetwork,SpinnerGap} from '@phosphor-icons/react';
import {useLive} from '../data/live';
import type {LiveJob,LiveRecording,LiveResult} from '../data/liveTypes';
import {AudioWorkspace} from './AudioWorkspace';
import {Button,CopyId,GlassPanel,Notice,StatusChip} from './primitives';
import {dateLabel,errorMessage,useLibrary,useResource} from './data';
import {Progress,RequestState} from './WorkspaceViews';
import {TechnicalDetails} from './TechnicalDetails';
import {OwnerReviewFeedback} from './OwnerReviewFeedback';
import {AcousticAnalysis} from './AcousticAnalysis';
import {PatientBoard} from './PatientBoard';
import {useLocale} from '../studio/locale';
export function RecordingDetail({id,ownerTools}:{id:string;ownerTools?:(record:LiveRecording)=>ReactNode}){
  const {api,session}=useLive(),record=useResource<LiveRecording>(`/recordings/${id}`),library=useLibrary();
  const {locale}=useLocale();
  const [error,setError]=useState(''),[busy,setBusy]=useState(false),[requesting,setRequesting]=useState(false),[submitted,setSubmitted]=useState<LiveJob|null>(null),[editTitle,setEditTitle]=useState('');
  const tools=useRef<HTMLDetailsElement>(null);
  const listed=library.items.find(i=>i.recording.id===id);
  const jobData=useResource<LiveJob>(submitted?`/jobs/${submitted.id}`:listed?.job?`/jobs/${listed.job.id}`:null,j=>['queued','processing'].includes(j.status));
  const job=jobData.error?undefined:jobData.value||submitted||listed?.job;
  const resultData=useResource<LiveResult>(job?.result_id?`/results/${job.result_id}`:listed?.result?`/results/${listed.result.id}`:null);
  const result=resultData.error?undefined:resultData.value||listed?.result;
  const status=result||job?.status==='succeeded'?"ready":job?.status==='failed'?"failed":job?"processing":library.collection&&record.value?.is_owner?"recorded":null;
  const resources=record.value?[...record.value.resources.filter(r=>['original_audio','heart_audio','lung_audio'].includes(r.kind)),...(result?.resources||[])].filter((r,i,array)=>array.findIndex(v=>v.id===r.id)===i):[];
  const active=job?.status==='queued'||job?.status==='processing';
  const current=session?.capabilities.separator_version,earlier=!!(record.value?.is_owner&&session?.capabilities.separation&&current&&job?.status==='succeeded'&&job.model_version&&job.model_version!==current);
  async function separate(){if(requesting||active)return;setRequesting(true);setError('');try{const value=await api.json<LiveJob>(`/recordings/${id}/jobs`,{method:'POST',body:'{}'});setSubmitted(value);library.reload();}catch(failure){setError(errorMessage(failure));}finally{setRequesting(false);}}
  function refresh(){record.reload();library.reload();jobData.reload();resultData.reload();window.dispatchEvent(new Event('sf-recheck-media'));}
  function openSharing(){if(tools.current){tools.current.open=true;tools.current.scrollIntoView({block:'center'});(tools.current.querySelector<HTMLElement>('.sf-sharing input')||tools.current.querySelector<HTMLElement>('summary'))?.focus({preventScroll:true});}}
  return <><Link to="/app/library" className="sf-text-link"><ArrowLeft size={16}/>{tx("Library")}</Link><header className="sf-page-heading sf-detail-heading"><div><h1>{record.value?.title||'Recording'}</h1>{record.value&&<div className="sf-detail-meta">{status&&<StatusChip status={status}/>}<span>{lt(dateLabel(record.value.created_at))}</span>{record.value.public_id&&<CopyId value={record.value.public_id}/>}<span><LockSimple size={14}/>{lt(record.value.is_owner?tx("Private · Owner"):tx("Explicit shared access"))}</span></div>}</div><div className="sf-heading-actions"><Button variant="secondary" onClick={refresh}>{tx("Refresh access")}</Button>{record.value?.is_owner&&(status==='ready'?<Button variant="secondary" onClick={openSharing}><ShareNetwork size={19}/>{tx("Share")}</Button>:<Button disabled={busy||requesting||active||status==='failed'||!session?.capabilities.separation} onClick={()=>void separate()}>{requesting||active?<><SpinnerGap className="sf-working-spinner" size={18}/>{lt(requesting?tx("Starting…"):job?.status==='queued'?tx("Queued…"):job?.stage==='analysis'?(locale==='ar'?"جارٍ التحليل…":"Analyzing…"):tx("Separating…"))}</>:(session?.capabilities.analysis?(locale==="ar"?"فصل وتحليل":"Separate & analyze"):tx("Separate"))}</Button>)}</div></header>
  <RequestState {...record}/>{error&&<Notice danger>{lt(error)}</Notice>}
  {record.value&&<>
    {requesting?<Progress status="requesting" title={record.value.title}/>:job&&job.status!=='succeeded'&&<Progress status={job.status} stage={job.stage} title={record.value.title}/>}
    {job?.status==='failed'&&<Notice danger>{tx("Separation did not complete. Your original is unchanged. Contact the project owner with the processing identifier in Technical details. This model/version does not support creating a new retry job.")}</Notice>}
    {earlier&&<Notice><p>{tx("An earlier separation model made these tracks. Separate again to use the current model. Your original and these tracks stay saved.")}</p><Button variant="secondary" disabled={requesting} onClick={()=>void separate()}>{tx("Separate again")}</Button></Notice>}
    {record.value.is_owner&&!session?.capabilities.separation&&<Notice>{tx("Separation is temporarily unavailable. Your original is saved.")}</Notice>}
    {library.error&&<Notice danger>{tx("Processing status unavailable. ")}{lt(library.error)}</Notice>}
    {jobData.error&&<Notice danger>{lt(jobData.error)}</Notice>}{resultData.error&&<Notice danger>{lt(resultData.error)}</Notice>}
    <PatientBoard recordingId={id}/>
    {result&&session?.capabilities.analysis&&<AcousticAnalysis key={result.id} resultId={result.id} isOwner={record.value.is_owner} resources={resources}/>}
    <AudioWorkspace workspaceId={result?.id} key={`${id}:${session!.user.uid}:${resources.map(r=>r.id).join(':')}`} resources={resources} provider={api} filenames={{original:record.value.original_filename||'original.wav',heart:'heart.wav',lung:'lung.wav'}}/>
    <TechnicalDetails record={record.value} result={result} job={job}/>
    {record.value.is_owner&&<OwnerReviewFeedback key={`${id}:${session!.user.uid}`} id={id} onRequest={openSharing}/>}
    {record.value.is_owner&&<details ref={tools} className="sf-owner-tools"><summary>{tx("Recording title & sharing")}</summary><GlassPanel><form onSubmit={async e=>{e.preventDefault();setBusy(true);setError('');try{await api.json(`/recordings/${id}`,{method:'PATCH',body:JSON.stringify({title:editTitle.trim()})});record.reload();library.reload();}catch(failure){setError(errorMessage(failure));}finally{setBusy(false);}}}><label className="sf-field"><span>{tx("Recording title")}</span><input required maxLength={200} value={editTitle} placeholder={record.value.title} onChange={e=>setEditTitle(e.target.value)}/></label><Button type="submit" variant="secondary" disabled={busy||!editTitle.trim()}>{tx("Save title")}</Button></form></GlassPanel>{lt(ownerTools?.(record.value))}</details>}
  </>}
  </>;
}
export function ResultDetail({id,embedded=false}:{id:string;embedded?:boolean}){
  const {api,session}=useLive(),data=useResource<LiveResult>(`/results/${id}`);
  const Heading=embedded?"h2":"h1";
  return <><header className="sf-page-heading sf-detail-heading"><div><Heading>{tx("Separation result")}</Heading><p>{lt(data.value?dateLabel(data.value.created_at):tx("Shared results are authorized independently."))}</p>{data.value?.public_id&&<CopyId value={data.value.public_id}/>}</div><Button variant="secondary" onClick={()=>{data.reload();window.dispatchEvent(new Event('sf-recheck-media'));}}>{tx("Refresh access")}</Button></header><RequestState {...data}/>{data.value&&<>{session?.capabilities.analysis&&<AcousticAnalysis resultId={id} isOwner={data.value.is_owner} resources={data.value.resources}/>}<AudioWorkspace workspaceId={id} key={`${id}:${data.value.resources.map(r=>r.id).join(':')}`} resources={data.value.resources} provider={api}/><TechnicalDetails result={data.value}/></>}</>;
}
export function MediaDetail({id,kind,embedded=false}:{id:string;kind?:string;embedded?:boolean}){
  const {api}=useLive(),data=useResource<{items:LiveRecording[]}>(kind?null:'/recordings');
  const resource=kind?{id,kind,media_type:'audio/wav',url:null}:data.value?.items.flatMap(r=>r.resources).find(r=>r.id===id);
  const Heading=embedded?"h2":"h1";
  return <><header className="sf-page-heading"><div><Heading>{tx("Shared audio")}</Heading><p>{tx("Only this exact shared resource is opened.")}</p></div></header>{!kind&&<RequestState {...data}/>}{resource?<AudioWorkspace key={id} provider={api} resources={[resource]}/>:!data.loading&&!data.error?<Notice>{tx("This audio is not included in your current access.")}</Notice>:null}<details className="sf-technical"><summary>{tx("Technical details")}</summary><CopyId value={id}/></details></>;
}
export function LegacyJob({id}:{id:string}){const data=useResource<LiveJob>(`/jobs/${id}`);return data.value?<Navigate replace to={`/app/recordings/${data.value.recording_id}`}/>:<RequestState {...data}/>;}
