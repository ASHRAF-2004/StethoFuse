import {ArrowsLeftRight} from '@phosphor-icons/react';
import {useNavigate} from 'react-router-dom';
import {useLive} from '../data/live';
import {lt,localeTag,tx} from '../studio/locale';
import {Button} from './primitives';

export function GuestBanner(){
  const {session,switchGuestRole}=useLive(),navigate=useNavigate();
  if(!session?.guest)return null;
  const analyst=session.user.role==='audio_analyst';
  const until=new Date(session.guest.expires_at*1000).toLocaleTimeString(localeTag(),{hour:'2-digit',minute:'2-digit'});
  return <section className="sf-notice sf-guest-banner" aria-label={tx("Guest access")}><div><strong>{lt(analyst?tx("Guest access: you are the audio analyst"):tx("Guest access: you are healthcare staff"))}</strong>
    <p>{lt(analyst?tx("Open Shared & assigned to listen to what your staff account shared with you and give feedback."):tx("Upload a sound, separate it, then share it with your own analyst account and switch role."))}</p>
    <p>{tx("Everything is deleted when you sign out, or at the latest at")} {until}. {tx("Do not upload patient recordings.")}</p></div>
    <Button variant="secondary" onClick={()=>{navigate('/app/overview');void switchGuestRole();}}><ArrowsLeftRight size={18}/>{lt(analyst?tx("Switch to healthcare staff"):tx("Switch to audio analyst"))}</Button></section>;
}
