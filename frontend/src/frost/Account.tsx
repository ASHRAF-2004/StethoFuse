import {lt} from '../studio/locale';
import {tx} from '../studio/locale';
import {useEffect,useRef,useState,type FormEvent} from 'react';
import {useLocation,useNavigate,useSearchParams} from 'react-router-dom';
import {Bell,CheckCircle,Database,GearSix,LockSimple,Moon,Palette,ShieldCheck,SpeakerHigh,Sun,UserCircle} from '@phosphor-icons/react';
import {UnsavedGuard} from '../components/ui';
import {useLive} from '../data/live';
import {useApp} from '../data/store';
import {liveRoleLabel,type LivePreferences} from '../data/liveTypes';
import {authErrorMessage,liveAuth} from '../auth/firebase';
import {Button,CopyId,GlassPanel,Modal,Notice,ProfileIdentity,SectionHeading} from './primitives';
import {useFrostPreferences} from './preferences';
import {canonicalHandle,handleProblem} from './identity';
import {errorMessage} from './data';
import type {Theme} from './contracts';
import {AvatarCrop,readAvatar} from './AvatarCrop';
import {AccountData} from './AccountData';
import {NotificationSettings} from './Notifications';

type Section = 'profile'|'appearance'|'audio'|'notifications'|'privacy'|'security';
const sections = [
  {id:'profile',label:"Profile",Icon:UserCircle}, {id:'appearance',label:"Appearance",Icon:Palette},
  {id:'audio',label:"Audio",Icon:SpeakerHigh}, {id:'notifications',label:"Notifications",Icon:Bell},
  {id:'privacy',label:"Privacy & data",Icon:Database}, {id:'security',label:"Security",Icon:LockSimple},
] as const;
const aliases:Record<string,Section> = {general:'profile',recording:'audio',data:'privacy'};

export default function Account() {
  const {session}=useLive(),user=session!.user;
  const [params]=useSearchParams(),location=useLocation(),navigate=useNavigate();
  const requested=params.get('section')||'profile';
  const section:Section=location.pathname==='/app/profile'?"profile":aliases[requested]||
    (sections.some(item=>item.id===requested)?requested as Section:"profile");
  return <>
    <header className="sf-page-heading"><div><h1>{tx("Make it yours.")}</h1><p>{tx("Your identity, your workspace, your preferences.")}</p></div><span className="sf-settings-private"><ShieldCheck size={17}/>{tx("Personal settings")}</span></header>
    <div className="sf-settings-layout">
      <nav className="sf-settings-nav" aria-label={tx("Settings sections")}>{sections.map(({id,label,Icon})=><button key={id} type="button" aria-pressed={section===id} onClick={()=>navigate(id==='profile'?'/app/profile':`/app/settings?section=${id}`)}><Icon size={20}/>{lt(label)}</button>)}<p><ShieldCheck size={17}/><span>{tx("Your recordings stay private. A handle or public ID never gives someone access.")}</span></p></nav>
      <GlassPanel className="sf-settings-content" label={sections.find(item=>item.id===section)!.label}>
        <AccountSection key={`${user.id}:${section}`} section={section}/>
      </GlassPanel>
    </div>
  </>;
}

function AccountSection({section}:{section:Section}) {
  switch(section) {
    case 'profile': return <Profile/>;
    case 'appearance': return <Appearance/>;
    case 'audio': return <AudioSettings/>;
    case 'security': return <Security/>;
    case 'notifications': return <NotificationSettings/>;
    case 'privacy': return <AccountData/>;
  }
}

function Profile() {
  const {session,api,refreshAccount,avatar}=useLive(),user=session!.user;
  const [crop,setCrop]=useState<ImageBitmap|null>(null),[photoError,setPhotoError]=useState('');
  const photoActive=useRef(true);
  useEffect(()=>{photoActive.current=true;return()=>{photoActive.current=false;};},[]);
  const [name,setName]=useState(user.display_name),[handle,setHandle]=useState(user.handle||'');
  const [busy,setBusy]=useState(false),[error,setError]=useState(''),[saved,setSaved]=useState(false),[confirm,setConfirm]=useState(false);
  const request=useRef<AbortController|null>(null);
  useEffect(()=>{setName(user.display_name);setHandle(user.handle||'');},[user.display_name,user.handle]);
  useEffect(()=>()=>request.current?.abort(),[api]);
  const available=!!user.handle&&user.handle_change_count!==undefined;
  const used=(user.handle_change_count||0)>=1;
  const normalized=canonicalHandle(handle),handleChanged=available&&normalized!==user.handle;
  const problem=available?handleProblem(handle):'';
  const dirty=name.trim()!==user.display_name||handleChanged;
  const valid=!!name.trim()&&!problem&&!busy&&dirty;
  async function save() {
    setConfirm(false);setBusy(true);setError('');setSaved(false);
    const controller=new AbortController();request.current?.abort();request.current=controller;
    try {
      await api.json('/auth/me',{method:'PATCH',signal:controller.signal,body:JSON.stringify({display_name:name.trim(),...(handleChanged?{handle:normalized}:{})})});
      if(!controller.signal.aborted){await refreshAccount();setSaved(true);}
    } catch(failure) {if(!controller.signal.aborted)setError(errorMessage(failure));}
    finally {if(!controller.signal.aborted)setBusy(false);}
  }
  function submit(event:FormEvent) {event.preventDefault();if(!valid)return;handleChanged?setConfirm(true):void save();}
  return <>
    <SectionHeading title={tx("Your profile")} description={tx("A familiar name, a handle of your own.")}/>
    <div className="sf-profile-summary"><ProfileIdentity name={user.display_name||'Your account'} handle={user.handle} photo={avatar?'data:image/png;base64,'+avatar.base64:undefined}/><span className="sf-account-role">{lt(liveRoleLabel(user.role))}</span></div>
    {session!.capabilities.profile_avatar&&<div className="sf-avatar-actions"><label className="sf-button sf-button--secondary">{tx("Choose photo")}<input className="sf-photo-input" type="file" aria-label={tx("Choose profile photo")} accept="image/png,image/jpeg,image/webp" onChange={async event=>{const file=event.target.files?.[0];event.target.value='';if(!file)return;setPhotoError('');try{const image=await readAvatar(file);if(photoActive.current)setCrop(image);else image.close();}catch(failure){if(photoActive.current)setPhotoError(failure instanceof Error?failure.message:tx("The image could not be opened."));}}}/></label>{avatar&&<Button variant="ghost" disabled={busy} onClick={async()=>{setBusy(true);setPhotoError('');try{await api.json('/auth/me/avatar',{method:'DELETE'});await refreshAccount();}catch(failure){setPhotoError(errorMessage(failure));}finally{setBusy(false);}}}>{tx("Remove photo")}</Button>}<small>{tx("PNG, JPEG or WebP · up to 2 MiB")}</small></div>}
    {photoError&&<Notice danger>{lt(photoError)}</Notice>}
    {crop&&<AvatarCrop image={crop} onClose={()=>setCrop(null)} onSave={async blob=>{await api.json('/auth/me/avatar',{method:'PUT',headers:{'Content-Type':'image/png'},body:blob});if(photoActive.current)await refreshAccount();}}/>}
    <form onSubmit={submit}>
      <div className="sf-profile-fields">
        <label className="sf-field"><span>{tx("Display name")}</span><input required aria-label={tx("Display name")} maxLength={200} autoComplete="name" value={name} disabled={busy} onChange={event=>{setName(event.target.value);setSaved(false);}}/><small>{tx("Your display name can be edited whenever you need.")}</small></label>
        <label className="sf-field"><span>{tx("Handle")}</span><div className="sf-handle-input"><span aria-hidden="true">@</span><input aria-label={tx("Handle")} value={handle} maxLength={20} autoComplete="off" spellCheck={false} readOnly={used||!available} disabled={busy} aria-describedby="handle-guidance handle-problem" aria-invalid={!!problem} onChange={event=>{setHandle(event.target.value);setSaved(false);}}/></div><small id="handle-guidance">{lt(!available?tx("Handles are not available on this server yet. Your display name can still be edited."):used?tx("Your one self-service handle change has been used. Your display name remains editable."):tx("One self-service change is available. 3–20 characters, starting with a letter."))}</small><small id="handle-problem" className="sf-field-error" role={problem?"alert":undefined}>{lt(problem)}</small></label>
      </div>
      {error&&<Notice danger>{lt(error)}</Notice>}{saved&&<p className="sf-account-saved" role="status"><CheckCircle size={17}/>{tx("Profile saved.")}</p>}
      <div className="sf-profile-save"><div>{user.public_id&&<CopyId value={user.public_id}/>}<span className="sf-profile-reference-note">{user.public_id?tx("Your permanent account reference"):tx("Public reference not available on this server")}</span></div><Button type="submit" disabled={!valid}>{lt(busy?tx("Saving…"):tx("Save changes"))}</Button></div>
    </form>
    <details className="sf-technical sf-account-details"><summary>{tx("Account details")}</summary><dl>{!session!.guest&&<><dt>{tx("Email")}</dt><dd>{user.email}</dd></>}<dt>{tx("Account status")}</dt><dd>{lt(user.status)}</dd><dt>{tx("Internal account reference")}</dt><dd><CopyId value={user.id}/></dd>{user.handle_changed_at&&<><dt>{tx("Handle changed")}</dt><dd>{lt(new Date(user.handle_changed_at*1000).toLocaleString())}</dd></>}</dl><p>{user.handle?tx("To receive shared audio, give the recording owner your @handle. This internal reference is only for technical support."):tx("This server has not enabled handles yet. Your existing account and permissions are unchanged.")}</p></details>
    <UnsavedGuard when={dirty&&!busy} includeSearch/>
    {confirm&&<Modal title={tx("Make this handle yours?")} onClose={()=>setConfirm(false)}><p>{tx("Your handle will change to ")}<strong>@{normalized}</strong>{tx(". This uses your one self-service change. Your account reference, recordings and access permissions stay unchanged.")}</p><div className="sf-dialog-actions"><Button variant="secondary" onClick={()=>setConfirm(false)}>{tx("Keep editing")}</Button><Button onClick={()=>void save()}>{tx("Confirm handle change")}</Button></div></Modal>}
  </>;
}

function Appearance() {
  const {theme,setTheme}=useFrostPreferences(),{preferences,savePreferences}=useLive();
  const [busy,setBusy]=useState(false),[error,setError]=useState('');
  const appearance=preferences.appearance||{};
  const options:{id:Theme;title:string;note:string}[]=[{id:'system',title:tx("System"),note:'Follow your device'},{id:'frost',title:tx("Light"),note:'Sunlit trees and a clear workspace'},{id:'midnight',title:tx("Dark"),note:'Moonlit trees and a calm workspace'}];
  async function save(value:LivePreferences) {setBusy(true);setError('');try{await savePreferences(value);}catch(failure){setError(errorMessage(failure));}finally{setBusy(false);}}
  return <><SectionHeading title={tx("Appearance")} description={tx("Choose how StethoFuse looks on this device.")}/><div className="sf-theme-options" role="group" aria-label={tx("Appearance theme")}>{options.map(option=><button key={option.id} type="button" className={`sf-theme-option sf-theme-option--${option.id}`} aria-pressed={theme===option.id} onClick={()=>setTheme(option.id)}><span className="sf-theme-mini" aria-hidden="true"><i/><span><b/><b/><b/></span></span><span className="sf-theme-option-label">{option.id==='midnight'?<Moon size={17}/>:option.id==='frost'?<Sun size={17}/>:<GearSix size={17}/>}<strong>{option.title}</strong>{theme===option.id&&<CheckCircle size={18} weight="fill"/>}</span><small>{lt(option.note)}</small></button>)}</div><div className="sf-account-toggles">{(['reducedMotion','highContrast'] as const).map(key=><label key={key} className="sf-setting-row"><span><strong>{lt({reducedMotion:'Reduced motion',snow:'Winter snow',highContrast:'Higher contrast'}[key])}</strong><small>{lt(key==='reducedMotion'?tx("Minimize decorative movement."):tx("Use the existing accessibility preference."))}</small></span><input type="checkbox" disabled={busy} checked={appearance[key]===true} onChange={event=>void save({appearance:{...appearance,[key]:event.target.checked}})}/></label>)}</div>{error&&<Notice danger>{lt(error)}</Notice>}</>;
}

function AudioSettings() {
  const {gain,setGain}=useFrostPreferences();
  return <><div className="sf-audio-setting"><div><SpeakerHigh size={22}/><div><h2>{tx("Playback, your way.")}</h2><p>{tx("Playback volume up to 200%. Saved files stay unchanged.")}</p></div></div><label className="sf-gain" data-boosted={gain>100}><span>{tx("Preferred playback gain")}<strong>{lt(gain)}% {lt(gain>100?tx("· Boost"):'')}</strong></span><div className="sf-gain-track"><input type="range" aria-label={tx("Preferred playback gain")} aria-valuetext={`${gain} percent${gain>100?tx(", boost enabled"):''}`} min={0} max={200} step={5} value={gain} onChange={event=>setGain(Number(event.target.value))}/><div className="sf-gain-scale" aria-hidden="true"><span>0%</span><span>100%</span><span>200%</span></div></div></label></div><Notice>{tx("Record from your microphone or upload a PCM WAV. Playback settings change what you hear, never your saved audio.")}</Notice></>;
}

function Security() {
  const {session,logout}=useLive(),{notify}=useApp();
  const [busy,setBusy]=useState(false),[error,setError]=useState('');
  if(session!.guest)return <><SectionHeading title={tx("Account security")} description={tx("Guest access has no email or password.")}/><Notice>{tx("Sign out to delete both guest accounts, your recordings, results and feedback.")}</Notice></>;
  return <><SectionHeading title={tx("Account security")} description={tx("Your existing sign-in and private-resource permissions stay in place.")}/><p className="sf-account-copy">{tx("Firebase manages sign-in. Handles and public reference IDs are presentation metadata, not credentials.")}</p><div className="sf-setting-row"><div><h3>{tx("Password recovery")}</h3><p>{tx("Use the existing provider recovery request for ")}{session!.user.email}.</p></div><Button variant="secondary" disabled={busy} onClick={async()=>{setBusy(true);setError('');try{await liveAuth.requestReset(session!.user.email);notify(tx("Firebase accepted the recovery request. Check your inbox if eligible."));}catch(failure){setError(authErrorMessage(failure));}finally{setBusy(false);}}}>{tx("Request password reset")}</Button></div><div className="sf-setting-row"><div><h3>{tx("This browser session")}</h3><p>{tx("Sign out without removing recordings or results.")}</p></div><Button variant="ghost" onClick={()=>void logout()}>{tx("Sign out")}</Button></div>{error&&<Notice danger>{lt(error)}</Notice>}<Notice>{tx("Username login, provider linking and other-device session management require separate security work. They are not simulated here.")}</Notice></>;
}
