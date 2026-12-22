import {QueryClient,isCancelledError} from '@tanstack/query-core';

export class ApiError extends Error {
  constructor(public status: number, public code: string, message: string) { super(message); }
}
type TokenSource = (force?: boolean) => Promise<string>;
type FeedbackPage = {limit:number;offset?:number};
const messages: Record<string, string> = {
  email_verification_required: 'Verify your email before opening the workspace.',
  guest_recording_limit: 'A guest can save 3 recordings. Create an account to save more.',
  account_disabled: 'This account is restricted. Contact the project owner.',
  forbidden: 'You do not have permission for this action or resource.',
  account_missing: 'Your application account has not been synchronized. Retry sign-in.',
  ensemble_unavailable: 'Ensemble processing is not connected yet. No job or result was created.',
  separation_unavailable: 'Separation is temporarily unavailable. Your original recording is saved.',
  analysis_unavailable: 'Acoustic analysis is temporarily unavailable. Your saved sounds are unchanged.',
  benchmark_unavailable: 'Benchmark execution is not available in this runtime.',
  last_admin: 'The last active administrator cannot be disabled or demoted.',
  upload_too_large: 'Choose a WAV file no larger than 25 MiB.',
  recent_sign_in_required: 'Sign out and sign in again before deleting your account.',
  processing_in_progress: 'Wait for your current processing job to finish, then retry account deletion.',
  deletion_pending: 'Account access is closed. Data removal needs an operator storage retry.',
  invalid_avatar: 'Choose a static PNG, JPEG or WebP image and crop it again.',
  avatar_too_large: 'The cropped profile picture is too large. Try a smaller image.',
  invalid_handle: 'Start with a letter. Use 3–20 letters, numbers, dots or underscores, without consecutive or ending separators.',
  reserved_handle: 'That handle is reserved. Try another name.',
  handle_unavailable: 'That handle is already in use. Try another name.',
  handle_change_used: 'Your one self-service handle change has already been used.',
  identity_unavailable: 'Your handle or public reference could not be saved. Please retry.',
  recipient_unavailable: 'No available person matches that confirmed handle. Check the spelling and find the person again.',
  sharing_lookup_limited: 'Too many lookups. Please wait before finding another person.',
  invalid_grant: 'That permission or expiry could not be accepted. Check the sharing options.',
};
export function createApiClient(token: TokenSource, onSessionExpired: () => void, transport: typeof fetch = fetch) {
  // Each client belongs to one live auth scope. Never persisted or CDN cached.
  const queries=new QueryClient({defaultOptions:{queries:{gcTime:typeof window==='undefined'?Infinity:60000,staleTime:0,retry:false,networkMode:'always'}}});
  let scope=0,lifetime=new AbortController();
  const clearCache=()=>{scope++;lifetime.abort();lifetime=new AbortController();queries.clear();};
  const invalidate=()=>queries.clear();
  const aborted=()=>new DOMException('The request no longer belongs to this account.','AbortError');
  async function waitForCaller<T>(promise:Promise<T>,signal?:AbortSignal|null):Promise<T>{
    if(!signal)return promise;if(signal.aborted)throw aborted();
    return new Promise<T>((resolve,reject)=>{const cancel=()=>{signal.removeEventListener('abort',cancel);reject(aborted());};signal.addEventListener('abort',cancel,{once:true});void promise.then(value=>{signal.removeEventListener('abort',cancel);resolve(value);},error=>{signal.removeEventListener('abort',cancel);reject(error);});});
  }
  async function request(path: string, init: RequestInit = {}, page?:FeedbackPage,reportLocale?:'en'|'ar'): Promise<Response> {
    const version=scope,signal=AbortSignal.any([lifetime.signal,...(init.signal?[init.signal]:[])]);
    if(signal.aborted)throw aborted();
    // Callers supply API-relative paths, never response URLs, absolute URLs or query tokens.
    if (!/^\/[a-z][a-z0-9/_-]*$/i.test(path) || path.includes('//') || path.includes('..')) throw new Error('Invalid API path.');
    // Pagination is typed numeric data, never a caller-supplied URL/query/token.
    let suffix='';
    if(page){
      if(!(path==='/reviews/history'||/^\/recordings\/[a-z0-9_-]+\/reviews$/i.test(path))||!Number.isSafeInteger(page.limit)||page.limit<1||page.limit>20||!Number.isSafeInteger(page.offset??0)||(page.offset??0)<0)throw new Error('Invalid feedback page.');
      suffix=`?limit=${page.limit}&offset=${page.offset??0}`;
    }
    if(reportLocale!==undefined){
      if(page||!/^\/results\/[a-z0-9_-]+\/report$/i.test(path)||!['en','ar'].includes(reportLocale)||(init.method||'GET')!=='GET')throw new Error('Invalid report request.');
      suffix=`?locale=${reportLocale}`;
    }
    for (let attempt = 0; attempt < 2; attempt++) {
      let bearer: string;
      try { bearer = await token(attempt === 1); } catch (error) { if (error instanceof DOMException && error.name === 'AbortError') throw error; onSessionExpired(); throw new ApiError(401, 'session_expired', 'Your session has expired. Sign in again.'); }
      if(version!==scope||signal.aborted)throw aborted();
      const headers = new Headers(init.headers);
      headers.set('Authorization', `Bearer ${bearer}`);
      headers.set('Accept', reportLocale?'text/html':'application/json');
      if (typeof init.body === 'string') headers.set('Content-Type', 'application/json');
      let response: Response;
      try {
        response = await transport(`/api${path}${suffix}`, {...init, signal, headers, credentials: 'omit', cache: 'no-store', redirect: 'error', referrerPolicy: 'no-referrer'});
      } catch (error) {
        if (error instanceof DOMException && error.name === 'AbortError') throw error;
        throw new ApiError(0, 'network_unavailable', 'The application service could not be reached. Check your connection and retry.');
      }
      if(version!==scope||signal.aborted)throw aborted();
      if (response.status === 401 && attempt === 0) continue;
      if (response.status === 401) onSessionExpired();
      if (!response.ok) {
        if([401,403,404].includes(response.status))queries.removeQueries({predicate:query=>query.state.fetchStatus==='idle'});
        const body = await response.json().catch(() => null);
        const code = typeof body?.detail?.code === 'string' ? body.detail.code : 'request_failed';
        const fallback = response.status === 401 ? 'Your session has expired. Sign in again.' : response.status === 403 ? 'You do not have permission for this action or resource.' : response.status === 404 ? 'This resource is unavailable or you no longer have access.' : response.status === 422 ? 'The supplied values could not be accepted. Check the fields and retry.' : response.status === 503 ? 'This service is not configured or is temporarily unavailable. No demo data will be substituted.' : 'The request could not be completed. Please retry.';
        throw new ApiError(response.status, code, messages[code] || fallback);
      }
      if(!['GET','HEAD'].includes((init.method||'GET').toUpperCase()))invalidate();
      return response;
    }
    throw new ApiError(401, 'session_expired', 'Sign in again.');
  }
  return {
    async checkMedia(id: string, signal?: AbortSignal): Promise<void> {
      // Recheck current resource authority without downloading private audio again.
      await request(`/media/${id}`, {method: 'HEAD', signal});
    },
    clearCache,
    async report(id:string,locale:'en'|'ar',signal?:AbortSignal):Promise<Blob>{
      if(locale!=='en'&&locale!=='ar')throw new Error('Invalid report language.');
      const version=scope;
      const response=await request(`/results/${encodeURIComponent(id)}/report`,{signal},undefined,locale);
      if(!response.headers.get('content-type')?.startsWith('text/html'))throw new Error('The report response could not be verified.');
      const blob=await response.blob();
      if(version!==scope||signal?.aborted)throw aborted();
      return blob;
    },
    async json<T>(path: string, init?: RequestInit, page?:FeedbackPage): Promise<T> {
      if(init?.signal?.aborted)throw aborted();
      const read=async(signal?:AbortSignal)=>{const response=await request(path,{...init,signal:signal||init?.signal},page);return response.status===204?undefined as T:response.json() as Promise<T>;};
      // Permission/session/admin/media checks always reach the server. Volatile
      // resource metadata is deduplicated in flight, then revalidated on reuse.
      if((init?.method||'GET').toUpperCase()!=='GET'||init?.headers||init?.body||/^\/(auth|admin|media|notifications)(\/|$)/.test(path))return read();
      const version=scope,queryKey=[path,page||null] as const;
      try{
        const value=await waitForCaller(queries.fetchQuery<T>({queryKey,queryFn:({signal})=>read(signal),staleTime:path==='/preferences'?30000:0}),init?.signal);
        if(version!==scope)throw aborted();
        const old=queries.getQueryCache().getAll().filter(q=>q.state.fetchStatus==='idle').sort((a,b)=>a.state.dataUpdatedAt-b.state.dataUpdatedAt);
        for(const query of old.slice(0,Math.max(0,old.length-64)))queries.removeQueries({queryKey:query.queryKey,exact:true});
        return value;
      }catch(error){if(version!==scope||isCancelledError(error))throw aborted();if(error instanceof ApiError&&[401,403,404].includes(error.status))queries.removeQueries({queryKey,exact:true});throw error;}
    },
    async media(id: string, signal?: AbortSignal): Promise<Blob> {
      const response = await request(`/media/${id}`, {signal});
      const type = response.headers.get('Content-Type')?.split(';')[0] || '';
      if (!['audio/wav', 'audio/x-wav', 'audio/wave', 'audio/mpeg', 'audio/ogg', 'image/png', 'image/webp', 'image/jpeg'].includes(type)) throw new Error('Unsupported protected media type.');
      return response.blob();
    },
  };
}
export type ApiClient = ReturnType<typeof createApiClient>;
