/** A visitor's two temporary accounts, kept only in this browser tab. The server owns the limits and the deletion. */
type GuestRole='healthcare_staff'|'audio_analyst';
interface GuestSession {role:GuestRole;accounts:Record<GuestRole,{uid:string;token:string}>}
const KEY='stethofuse-guest';
function read():GuestSession|null{try{return JSON.parse(sessionStorage.getItem(KEY)||'null');}catch{return null;}}
const save=(session:GuestSession)=>sessionStorage.setItem(KEY,JSON.stringify(session));
function post(path:string,token?:string){
  return fetch(`/api${path}`,{method:'POST',body:'{}',headers:{'Content-Type':'application/json',...(token?{Authorization:`Bearer ${token}`}:{})},credentials:'omit',cache:'no-store',redirect:'error',referrerPolicy:'no-referrer'});
}
export const guestAccess={
  /** The active role, in the same form as a signed-in Firebase user. */
  user(){
    const session=read();if(!session)return null;
    const {uid,token}=session.accounts[session.role];
    return {uid,emailVerified:true,displayName:null,getIdToken:async(_force?:boolean)=>token};
  },
  async start(){
    const response=await post('/guest').catch(()=>null);
    if(response?.status===429)throw new Error('All guest places are in use. Try again later or create an account.');
    if(!response?.ok)throw new Error('Guest access could not be started. Please retry.');
    save({role:'healthcare_staff',accounts:(await response.json()).accounts});
  },
  switchRole(){const session=read();if(session)save({...session,role:session.role==='audio_analyst'?'healthcare_staff':'audio_analyst'});},
  /** Deletes both accounts. A failure keeps the visitor signed in, so they can retry. */
  async end(){
    const token=await this.user()?.getIdToken();if(!token)return;
    const response=await post('/guest/end',token);
    if(!response.ok&&response.status!==401)throw new Error('Guest data could not be deleted.');
    this.forget();
  },
  forget(){sessionStorage.removeItem(KEY);},
};
