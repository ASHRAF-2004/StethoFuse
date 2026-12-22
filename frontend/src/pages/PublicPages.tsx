import {lt} from '../studio/locale';
import {useEffect, useRef, useState, type FormEvent, type ReactNode} from 'react';
import {Link, Navigate, useLocation, useNavigate, useSearchParams} from 'react-router-dom';
import {ArrowLeft, ArrowRight, CheckCircle, Eye, EyeSlash, GoogleLogo, EnvelopeSimple, LockKey, ShieldCheck, Waveform, UploadSimple, Headphones, ArrowClockwise, Moon, Sun} from '@phosphor-icons/react';
import {Badge, Button, Field, InlineLink, Notice} from '../components/ui';
import Owl from '../components/Owl';
import {WinterArt} from '../components/WinterArt';
import {ReferenceArt} from '../components/ReferenceArt';
import {AuthScenery, AuthGoogleMark} from '../components/AuthScenery';
import {brand, DEMO_ENABLED} from '../brand';
import {useApp, roleLabel} from '../data/store';
import {authAdapter} from '../data/adapters';
import LiveAuthPages,{isLiveAuthPath} from './LiveAuthPages';
import {OwlEyeMaterial} from '../frost/OwlEyeMaterial';
import ForestPointer from '../components/ForestPointer';
import {firebaseConfigurationError} from '../config/runtime';
import {BrandMark} from '../components/BrandMark';
import {usePublicTheme} from '../frost/publicTheme';
import {usePageMotion} from '../components/usePageMotion';
import {LanguageSwitch,tx,useLocale} from '../studio/locale';
import {StudioThemeSwitch} from '../studio/StudioLanding';
import {SiteCredit} from '../components/SiteCredit';
import SupportForm from '../studio/SupportForm';
import '../frost/tokens.css';
import './public-pages.css';

const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const delay = () => new Promise(resolve => setTimeout(resolve, 450));
const passwordAdvice = 'Use at least 12 characters, including a letter and a number. Do not use a real password in this demo.';

// Only application paths are eligible. Secrets and arbitrary query parameters are never propagated.
export function safeReturn(value: string | null, fallback = '/app/dashboard') {
  if (!value || !value.startsWith('/app/') || /[\\\u0000-\u0020]/.test(value)) return fallback;
  try {
    const url = new URL(value, window.location.origin);
    const decoded = decodeURIComponent(url.pathname);
    if (url.origin !== window.location.origin || !decoded.startsWith('/app/') || /[\\\u0000-\u0020]|\/\//.test(decoded)) return fallback;
    return url.pathname;
  } catch { return fallback; }
}

function Logo() {
  return <Link to="/" className="brand-logo" aria-label={lt(`${brand.name} home`)}><span className="brand-mark" aria-hidden="true"><BrandMark width="40" height="40"/></span><span className="brand-wordmark">{lt(brand.name)}</span></Link>;
}
function PublicNav({theme,onThemeChange}:{theme?:'frost'|'midnight';onThemeChange?:()=>void}={}) {
  return <header className="public-nav"><Logo/><nav className="public-nav-links" aria-label={tx("Public navigation")}><a href="/#how">{tx('How it works')}</a><LanguageSwitch/><StudioThemeSwitch/><Button to="/login" variant="secondary">{tx('Sign in')}</Button>{onThemeChange&&<button type="button" className="home-theme-toggle" aria-label={lt(theme==='midnight'?tx("Switch to light mode"):tx("Switch to dark mode"))} onClick={onThemeChange}>{theme==='midnight'?<Sun size={20}/>:<Moon size={20}/>}</button>}</nav></header>;
}
function Footer() {
  return <footer className="public-footer"><SiteCredit/><nav aria-label={tx("Footer")}><Link to="/privacy">{tx("Privacy")}</Link><Link to="/terms">{tx("Terms")}</Link><a href="/help">{tx("Help")}</a><Link to="/support">{tx("Support")}</Link></nav></footer>;
}
export function AuthLayout({children}: {children: ReactNode}) {
  useLocale();
  const {pathname}=useLocation();const root=useRef<HTMLDivElement>(null);usePageMotion(root,pathname);const {resolved,setTheme}=usePublicTheme();
  return <div ref={root} className={`auth-page reference-auth ${pathname==='/login'?"reference-login":''}`}>
   <a className="skip-link" href="#main">{tx('Skip to content')}</a>
   <header className="auth-brand"><Logo/><div className="auth-header-actions"><Link className="auth-home-link" to="/"><ArrowLeft size={16}/>{tx('Back to home')}</Link><LanguageSwitch/><button type="button" className="auth-theme-switch" aria-label={tx(resolved==='midnight'?'Switch to light mode':'Switch to dark mode')} onClick={()=>setTheme(resolved==='midnight'?"frost":"midnight")}>{resolved==='midnight'?<Sun size={19}/>:<Moon size={19}/>}</button></div></header>
   <div className="auth-form-wrap"><main className="auth-form" id="main" tabIndex={-1} data-entrance>{lt(children)}<div className="auth-trust"><ShieldCheck size={16}/><span>{tx('Your recordings stay private by default.')}</span></div></main></div>
   <footer className="auth-foot"><SiteCredit/><nav aria-label={tx("Account page footer")}><Link to="/privacy">{tx("Privacy")}</Link><Link to="/terms">{tx("Terms")}</Link><a href="/help">{tx("Help")}</a><Link to="/support">{tx("Support")}</Link></nav></footer>
  </div>;
}
export function AuthTitle({title, description, icon}: {title: string; description: string; icon?: ReactNode}) {
  return <>{icon && <div className="auth-state-icon" aria-hidden="true">{lt(icon)}</div>}<h1>{lt(title)}</h1><p className="muted">{lt(description)}</p></>;
}
function DemoNotice({children}: {children?: ReactNode}) {
  return <p className="auth-demo-note">{DEMO_ENABLED ? <><strong>Development demonstration.</strong> {lt(children || 'Use fictional details only. Live authentication is not connected.')}</> : <><strong>Authentication is not configured.</strong> No credentials will be sent. Please contact the project owner.</>}</p>;
}
function StatePicker({options, value, onChange}: {options: {id: string; label: string}[]; value: string; onChange: (value: string) => void}) {
  if (!DEMO_ENABLED) return null;
  return <details className="auth-state-picker"><summary>Development: preview page states</summary><Field label="Demo state"><select value={value} onChange={e => onChange(e.target.value)}>{options.map(o => <option value={o.id} key={o.id}>{lt(o.label)}</option>)}</select></Field><small>This changes the preview only. It does not verify a user or contact a provider.</small></details>;
}
function usePageState(fallback: string, choices: string[]) {
  const [params, setParams] = useSearchParams();
  const queryState = params.get('state');
  const value = DEMO_ENABLED && queryState && choices.includes(queryState) ? queryState : fallback;
  const update = (next: string) => {
    // Never copy oobCode, tokens or provider callback parameters into demo navigation.
    const clean = new URLSearchParams();
    if (DEMO_ENABLED) clean.set('state', next);
    const target = safeReturn(params.get('returnTo'), '');
    if (target) clean.set('returnTo', target);
    setParams(clean, {replace: true});
  };
  return [value, update] as const;
}
export function PasswordInput({id, label, value, onChange, error, autoComplete = 'new-password', hint}: {id: string; label: string; value: string; onChange: (value: string) => void; error?: string; autoComplete?: string; hint?: string}) {
  const [visible, setVisible] = useState(false);
  return <Field label={label} error={error}><div className="password-field auth-input-icon"><LockKey size={18} aria-hidden="true"/><input id={id} name={id} aria-label={lt(label)} type={visible ? "text" : "password"} autoComplete={autoComplete} placeholder={lt(autoComplete === 'current-password' ? tx("Your password") : undefined)} value={value} onChange={e => onChange(e.target.value)} aria-invalid={!!error} aria-describedby={hint ? `${id}-hint` : undefined} required/><button className="icon-button" type="button" aria-label={lt(`${visible ? tx("Hide") : tx("Show")} ${label.toLowerCase()}`)} aria-pressed={visible} onClick={() => setVisible(v => !v)}>{visible ? <EyeSlash size={19}/> : <Eye size={19}/>}</button></div>{hint && <small id={`${id}-hint`}>{lt(hint)}</small>}</Field>;
}
function GoogleButton() {
  const navigate = useNavigate();
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  async function begin() {
    if (DEMO_ENABLED) { navigate('/auth/callback?state=completing'); return; }
    setBusy(true);
    try { await authAdapter.signInWithGoogle(); } catch { setError('Google sign-in is not connected. No Google account was accessed.'); } finally { setBusy(false); }
  }
  return <><Button variant="secondary" onClick={begin} disabled={busy}><AuthGoogleMark/>{lt(busy ? 'Connecting…' : 'Continue with Google')}</Button>{error && <Notice tone="danger"><p>{lt(error)}</p></Notice>}</>;
}

function DemoPersonas() {
  const {state, loginPersona} = useApp();
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const [error, setError] = useState('');
  if (!DEMO_ENABLED) return null;
  return <details className="demo-entry" id="demo-personas" open={window.location.hash === '#demo-personas'}><summary>Explore with a fictional demo account <ArrowRight size={15}/></summary><p>No password needed. This development-only selector is not real sign-in and is not available in a normal production build.</p><div className="persona-list">{state.users.filter(u => ['USR-1001', 'USR-1002', 'USR-2001', 'USR-3001'].includes(u.id)).map((u, i) => <button className="persona-option" key={u.id} onClick={() => {
    try {
      loginPersona(u.id);
      navigate(u.status === 'disabled' ? '/account-disabled' : u.status === 'pending' ? '/verify-email' : safeReturn(params.get('returnTo'), u.role === 'admin' ? '/app/admin' : '/app/dashboard'));
    } catch (e) { setError(e instanceof Error ? e.message : 'Demo account unavailable.'); }
  }}><span className="avatar" aria-hidden="true">{lt(u.name.split(' ').map(n => n[0]).join(''))}</span><span><strong>{lt(u.name)}</strong><small>{lt(i < 2 ? `Staff ${i === 0 ? 'A' : 'B'} · ` : '')}{lt(roleLabel(u.role))}</small></span><Badge>Demo</Badge></button>)}</div>{error && <Notice tone="danger"><p>{lt(error)}</p></Notice>}</details>;
}

function Login() {
  const [view, setView] = usePageState('ready', ['ready', 'submitting', 'failure', 'offline']);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState('');
  const [remember, setRemember] = useState(false);
  const form = useRef<HTMLFormElement>(null);
  async function submit(e: FormEvent) {
    e.preventDefault();
    const next = {email: emailPattern.test(email.trim()) ? '' : 'Enter a valid email address.', password: password ? '' : 'Enter your password.'};
    setErrors(next);
    if (Object.values(next).some(Boolean)) { requestAnimationFrame(() => form.current?.querySelector<HTMLInputElement>('[aria-invalid="true"]')?.focus()); return; }
    setBusy(true); setFailure('');
    try {
      await delay();
      await authAdapter.signIn(email.trim(), password);
    } catch {
      setFailure(DEMO_ENABLED ? 'Live sign-in is not connected. Your credentials were not sent or stored. Use the fictional demo accounts below to explore.' : 'Sign-in is unavailable because the identity provider has not been configured. Please contact the project owner.');
    } finally { setPassword(''); setBusy(false); }
  }
  return <AuthLayout><AuthTitle title="Welcome back." description="Sign in to your own recording workspace."/><DemoNotice/>{view === 'failure' && <Notice tone="danger"><p>Demo: the supplied credentials could not be verified. Try again or use password recovery.</p></Notice>}{view === 'offline' && <Notice tone="warning"><p>You appear to be offline. Reconnect before signing in.</p></Notice>}<form ref={form} onSubmit={submit} noValidate aria-busy={busy || view === 'submitting'}>
    <Field label="Email address" error={errors.email}><div className="auth-input-icon"><EnvelopeSimple size={18} aria-hidden="true"/><input name="email" type="email" autoComplete="username" placeholder="you@domain.com" value={email} onChange={e => setEmail(e.target.value)} aria-invalid={!!errors.email} required/></div></Field>
    <PasswordInput id="password" label="Password" value={password} onChange={setPassword} error={errors.password} autoComplete="current-password"/>
    <div className="auth-links"><label className="remember-option"><input type="checkbox" checked={remember} onChange={e => setRemember(e.target.checked)} aria-describedby={remember ? 'persistence-unavailable' : undefined}/>Keep me signed in</label><Link to="/forgot-password">Forgot password?</Link></div>
    {remember && <p className="persistence-note" id="persistence-unavailable">Session persistence requires connected authentication. This preview does not save credentials or create a session.</p>}
    {failure && <Notice tone="danger"><p>{lt(failure)}</p></Notice>}<Button type="submit" disabled={busy || view === 'submitting' || view === 'offline'}>{lt(busy || view === 'submitting' ? 'Signing in…' : 'Sign in')}<ArrowRight size={17}/></Button>
  </form><div className="form-divider">or</div><GoogleButton/><p className="auth-meta">New here? <Link to="/register">Create an account</Link></p><DemoPersonas/><StatePicker value={view} onChange={setView} options={[{id:'ready',label:'Ready'},{id:'submitting',label:'Submitting'},{id:'failure',label:'Sign-in failure'},{id:'offline',label:'Offline'}]}/></AuthLayout>;
}

function Register() {
  const [view, setView] = usePageState('ready', ['ready', 'submitting', 'failure', 'success']);
  const [name, setName] = useState(''); const [email, setEmail] = useState(''); const [password, setPassword] = useState(''); const [confirmation, setConfirmation] = useState(''); const [accepted, setAccepted] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({}); const [busy, setBusy] = useState(false); const [failure, setFailure] = useState(''); const form = useRef<HTMLFormElement>(null);
  async function submit(e: FormEvent) {
    e.preventDefault();
    const next = {name: name.trim().length >= 2 ? '' : 'Enter your name.', email: emailPattern.test(email.trim()) ? '' : 'Enter a valid email address.', password: password.length >= 12 && /[A-Za-z]/.test(password) && /[0-9]/.test(password) ? '' : 'Use at least 12 characters with a letter and a number.', confirmation: confirmation === password && confirmation ? '' : 'Passwords must match.', terms: accepted ? '' : 'Acknowledge the terms of use and privacy notice.'};
    setErrors(next); if (Object.values(next).some(Boolean)) { requestAnimationFrame(() => form.current?.querySelector<HTMLInputElement>('[aria-invalid="true"]')?.focus()); return; }
    setBusy(true); setFailure('');
    try { await delay(); if (DEMO_ENABLED) setView('success'); else await authAdapter.register(name.trim(), email.trim(), password); }
    catch { setFailure('Account creation is not available until authentication is connected. Nothing was sent or stored.'); }
    finally { setPassword(''); setConfirmation(''); setBusy(false); }
  }
  return <AuthLayout><AuthTitle title={lt(view === 'success' ? 'A place to begin.' : 'Create your workspace.')} description={view === 'success' ? 'Your registration form is ready for the future identity-provider connection.' : 'Keep your recordings, processing runs and reviews together.'}/><DemoNotice/>{view === 'success' ? <><Notice title="Demo registration preview"><p>The form passed validation. No real account was created, no password was stored and no email was sent.</p></Notice><Button to="/verify-email">Preview email verification <ArrowRight size={17}/></Button><p className="auth-meta"><Link to="/login#demo-personas">Continue with an existing fictional account</Link></p></> : <><form ref={form} noValidate onSubmit={submit} aria-busy={busy || view === 'submitting'}>
    <Field label="Full name" error={errors.name}><input name="name" autoComplete="name" value={name} onChange={e => setName(e.target.value)} aria-invalid={!!errors.name} required/></Field>
    <Field label="Email address" error={errors.email}><input name="email" type="email" autoComplete="email" value={email} onChange={e => setEmail(e.target.value)} aria-invalid={!!errors.email} required/></Field>
    <PasswordInput id="new-password" label="Password" value={password} onChange={setPassword} error={errors.password} hint={passwordAdvice}/>
    <PasswordInput id="confirm-password" label="Confirm password" value={confirmation} onChange={setConfirmation} error={errors.confirmation}/>
    <label className="auth-consent"><input type="checkbox" checked={accepted} onChange={e => setAccepted(e.target.checked)} aria-invalid={!!errors.terms}/><span>I have read the <Link to="/terms">terms of use</Link> and <Link to="/privacy">privacy notice</Link>.</span></label>{errors.terms && <p className="field-error" role="alert">{lt(errors.terms)}</p>}
    <p className="auth-account-scope">New accounts start in a personal Healthcare Staff workspace. This application role does not verify professional credentials.</p>
    {(failure || view === 'failure') && <Notice tone="danger"><p>{lt(failure || 'Demo: account creation could not be completed. Please retry. No account was created.')}</p></Notice>}
    <Button type="submit" disabled={busy || view === 'submitting'}>{lt(busy || view === 'submitting' ? 'Preparing account…' : 'Create account')}<ArrowRight size={17}/></Button>
  </form><div className="form-divider">or</div><GoogleButton/></>}<p className="auth-meta">Already have an account? <Link to="/login">Sign in</Link></p><StatePicker value={view} onChange={setView} options={[{id:'ready',label:'Ready'},{id:'submitting',label:'Submitting'},{id:'failure',label:'Registration failure'},{id:'success',label:'Validation success preview'}]}/></AuthLayout>;
}

function useCooldown(initial = 0) {
  const [remaining, setRemaining] = useState(initial);
  useEffect(() => { if (remaining <= 0) return; const timer = setTimeout(() => setRemaining(s => Math.max(0, s - 1)), 1000); return () => clearTimeout(timer); }, [remaining]);
  return [remaining, setRemaining] as const;
}
function ForgotPassword() {
  const [view, setView] = usePageState('ready', ['ready', 'success', 'throttled', 'failure']);
  const [email, setEmail] = useState(''); const [error, setError] = useState(''); const [busy, setBusy] = useState(false); const [remaining, setRemaining] = useCooldown();
  useEffect(() => { if (view === 'throttled') setRemaining(30); }, [view, setRemaining]);
  async function submit(e: FormEvent) {
    e.preventDefault(); setError(''); if (!emailPattern.test(email.trim())) { setError('Enter a valid email address.'); return; } setBusy(true);
    try { await delay(); if (DEMO_ENABLED) { setView('success'); setRemaining(30); } else await authAdapter.sendPasswordReset(email.trim()); }
    catch { setError('Recovery is unavailable until the identity provider is connected. No email was sent.'); }
    finally { setBusy(false); }
  }
  return <AuthLayout><AuthTitle title={lt(view === 'success' ? 'Check your inbox.' : 'A fresh start.')} description={view === 'success' ? 'If the address belongs to an eligible account, the connected service would send recovery instructions.' : 'Enter your email to request a password reset.'} icon={<EnvelopeSimple size={30} weight="light"/>}/><DemoNotice>Demo: no email was sent. We do not reveal whether an account exists.</DemoNotice>{view === 'success' ? <><Notice title="Request acknowledgment preview"><p>This is a demonstration of the recovery flow, not confirmation of email delivery. No account lookup was performed.</p></Notice><Button variant="secondary" disabled={remaining > 0} onClick={() => {setView('ready'); setError('');}}>{lt(remaining > 0 ? `Try again in ${remaining}s` : 'Request another link')}</Button>{DEMO_ENABLED && <p className="auth-meta"><Link to="/reset-password?state=valid">Preview a valid reset form</Link></p>}</> : <form noValidate onSubmit={submit} aria-busy={busy}><Field label="Email address" error={error}><input type="email" name="email" autoComplete="email" value={email} onChange={e => setEmail(e.target.value)} aria-invalid={!!error} required/></Field>{view === 'throttled' && <Notice tone="warning"><p>{lt(remaining > 0 ? `Too many requests. Please wait ${remaining} seconds before retrying.` : 'You can try again now.')}</p></Notice>}{view === 'failure' && <Notice tone="danger"><p>Demo: the recovery provider could not be reached. Please try again.</p></Notice>}<Button type="submit" disabled={busy || (view === 'throttled' && remaining > 0)}>{lt(busy ? 'Requesting…' : 'Request reset link')}<ArrowRight size={17}/></Button></form>}<p className="auth-meta"><Link to="/login">Back to sign in</Link></p><StatePicker value={view} onChange={setView} options={[{id:'ready',label:'Ready'},{id:'success',label:'Generic acknowledgment'},{id:'throttled',label:'Rate limited'},{id:'failure',label:'Provider failure'}]}/></AuthLayout>;
}

function ResetPassword() {
  const [view, setView] = usePageState(DEMO_ENABLED ? 'valid' : 'invalid', ['valid', 'ready', 'expired', 'invalid', 'used', 'success', 'failure']);
  const [password, setPassword] = useState(''); const [confirmation, setConfirmation] = useState(''); const [errors, setErrors] = useState<Record<string, string>>({}); const [busy, setBusy] = useState(false);
  const badLink = ['expired', 'invalid', 'used'].includes(view);
  const title = {expired:'This link has expired.', invalid:'This link cannot be used.', used:'This link was already used.', success:'Your next sign-in is ready.'}[view] || 'Choose a new password.';
  async function submit(e: FormEvent) {
    e.preventDefault();
    const next = {password: password.length >= 12 && /[A-Za-z]/.test(password) && /[0-9]/.test(password) ? '' : 'Use at least 12 characters with a letter and a number.', confirmation: password === confirmation && confirmation ? '' : 'Passwords must match.'};
    setErrors(next); if (Object.values(next).some(Boolean)) return; setBusy(true); await delay(); setPassword(''); setConfirmation(''); setBusy(false); if (DEMO_ENABLED) setView('success');
  }
  return <AuthLayout><AuthTitle title={lt(title)} description={badLink ? 'Request a new recovery link to continue. Your existing account has not been changed.' : view === 'success' ? 'The password-reset success state is ready for review.' : 'Use a unique password you have not used elsewhere.'} icon={view === 'success' ? <CheckCircle size={31} weight="light"/> : <LockKey size={30} weight="light"/>}/><DemoNotice>Demo: no email was sent and no real password is changed. Do not enter a real password.</DemoNotice>{badLink ? <><Notice tone="warning"><p>{lt(view === 'expired' ? 'Reset links are time-limited. This example has expired.' : view === 'used' ? 'Recovery links are single-use. Request another if you still need help.' : 'The recovery link is missing, invalid or cannot be verified because authentication is not connected.')}</p></Notice><Button to="/forgot-password">Request a new link</Button></> : view === 'success' ? <><Notice title="Demo: password reset preview complete"><p>Your input was validated and discarded. No password was sent, saved or changed. The real provider will confirm success when connected.</p></Notice><Button to="/login">Return to sign in <ArrowRight size={17}/></Button></> : <form noValidate onSubmit={submit} aria-busy={busy}>{view === 'failure' && <Notice tone="danger"><p>The update could not be completed. The existing password remains unchanged. Please retry.</p></Notice>}<PasswordInput id="new-password" label="New password" value={password} onChange={setPassword} error={errors.password} hint={passwordAdvice}/><PasswordInput id="confirm-password" label="Confirm new password" value={confirmation} onChange={setConfirmation} error={errors.confirmation}/><Button type="submit" disabled={busy || !DEMO_ENABLED}>{lt(busy ? 'Validating…' : 'Reset password')}<ArrowRight size={17}/></Button></form>}{view !== 'success' && <p className="auth-meta"><Link to="/login">Back to sign in</Link></p>}<StatePicker value={view} onChange={setView} options={[{id:'valid',label:'Valid-link preview'},{id:'expired',label:'Expired link'},{id:'invalid',label:'Invalid link'},{id:'used',label:'Already-used link'},{id:'failure',label:'Update failed'},{id:'success',label:'Success preview'}]}/></AuthLayout>;
}

function VerifyEmail() {
  const [view, setView] = usePageState('pending', ['pending', 'success', 'verified', 'expired', 'invalid', 'failure', 'throttled']);
  const [remaining, setRemaining] = useCooldown(); const [sent, setSent] = useState(false); const [busy, setBusy] = useState(false); const [error, setError] = useState('');
  const verified = view === 'verified' || view === 'success';
  useEffect(() => {setSent(false); if (view === 'throttled') setRemaining(30);}, [view, setRemaining]);
  async function resend() {setError(''); if (!DEMO_ENABLED) {setError('Verification delivery is not connected. No email was sent.'); return;} setBusy(true); await delay(); setBusy(false); setSent(true); setRemaining(30);}
  return <AuthLayout><AuthTitle title={lt(verified ? 'Email verification preview.' : ['expired', 'invalid'].includes(view) ? 'Let’s try a new link.' : 'One more small step.')} description={verified ? 'This shows the verified state without modifying a real identity.' : 'Use the verification link from your identity provider before entering your workspace.'} icon={verified ? <CheckCircle size={31} weight="light"/> : <EnvelopeSimple size={31} weight="light"/>}/><DemoNotice>Demo: no email was sent. Verification is simulated and does not change account access.</DemoNotice>{verified ? <><Notice title="Demo verified state"><p>No live email address has been verified. In the connected application, Firebase verification is checked before backend workspace access.</p></Notice><Button to="/login">Continue to sign in</Button></> : <><Notice tone={['expired','invalid','failure'].includes(view) ? 'warning' : 'info'} title={lt(['expired','invalid'].includes(view) ? 'Verification link unavailable' : 'Check the right inbox')}><p>{lt(view === 'expired' ? 'This example link has expired. Request a new one from the connected identity provider.' : view === 'invalid' ? 'This example link is invalid or incomplete. Request a fresh verification email.' : view === 'failure' ? 'The provider could not verify the email. Please try again.' : 'In the live flow, check your inbox and spam folder. Return here after opening the verification link.')}</p></Notice>{sent && <p className="auth-success-message" role="status">Demo resend requested. No email was sent.</p>}{error && <Notice tone="danger"><p>{lt(error)}</p></Notice>}<Button onClick={resend} disabled={busy || remaining > 0}>{lt(busy ? 'Preparing…' : remaining > 0 ? `Resend available in ${remaining}s` : 'Resend verification email')}</Button><p className="auth-meta"><Link to="/register">Use a different email</Link><span aria-hidden="true"> · </span><Link to="/login">Back to sign in</Link></p></>}<StatePicker value={view} onChange={setView} options={[{id:'pending',label:'Check inbox'},{id:'verified',label:'Verified preview'},{id:'expired',label:'Expired link'},{id:'invalid',label:'Invalid link'},{id:'failure',label:'Provider failure'},{id:'throttled',label:'Resend cooldown'}]}/></AuthLayout>;
}

function GoogleCallback() {
  const [view, setView] = usePageState(DEMO_ENABLED ? 'completing' : 'error', ['completing', 'cancelled', 'error', 'link-conflict']);
  const {search} = useLocation();
  useEffect(() => {if (view !== 'completing') return; const timer = setTimeout(() => setView('error'), 1600); return () => clearTimeout(timer);}, [view, search]);
  const titles = {completing:'Completing sign-in…', cancelled:'Sign-in was cancelled.', error:'Google is not connected.', 'link-conflict':'Keep your identities linked safely.'};
  const unavailableMessage = DEMO_ENABLED ? 'No authentication took place. Use a fictional demo account to explore, or ask the project owner to configure Firebase Authentication.' : 'No authentication took place. Ask the project owner to configure Firebase Authentication before trying to sign in.';
  return <AuthLayout><AuthTitle title={lt(titles[view as keyof typeof titles])} description={view === 'completing' ? 'Checking the sign-in integration. Please keep this page open.' : view === 'cancelled' ? 'No new session was created. You can choose another sign-in method.' : view === 'link-conflict' ? 'An existing account needs provider-approved linking before this Google identity can be used.' : 'This build does not have a configured Google identity-provider connection.'} icon={<GoogleLogo size={31} weight="light"/>}/><DemoNotice>No Google account was contacted or linked. This screen never creates a successful session.</DemoNotice>{view === 'completing' ? <div className="auth-callback-pending" role="status"><span/><span/><p>Checking connection availability</p></div> : <><Notice tone={view === 'cancelled' ? 'info' : 'warning'}><p>{lt(view === 'link-conflict' ? 'Sign in using the original method, then use the identity provider’s verified linking flow. Matching email strings alone are not permission to merge accounts.' : view === 'cancelled' ? 'You remain signed out of this attempted connection.' : unavailableMessage)}</p></Notice><Button to="/login">Back to sign in</Button>{DEMO_ENABLED && <p className="auth-meta"><Link to="/login#demo-personas">Open development demo accounts</Link></p>}</>}<StatePicker value={view} onChange={setView} options={[{id:'completing',label:'Completing (then unavailable)'},{id:'cancelled',label:'User cancelled'},{id:'error',label:'Provider unavailable'},{id:'link-conflict',label:'Identity-linking conflict'}]}/></AuthLayout>;
}

function AuthAction() {
  const [params] = useSearchParams();
  // Action codes are deliberately neither read nor logged in this unconfigured frontend.
  const mode = params.get('mode');
  const target = mode === 'resetPassword' ? '/reset-password' : mode === 'verifyEmail' ? '/verify-email' : null;
  const demoState = DEMO_ENABLED && ['expired', 'invalid', 'used', 'success'].includes(params.get('state') || '') ? params.get('state')! : 'invalid';
  return <AuthLayout><AuthTitle title="An account action needs checking." description="Recovery and verification links must be validated by the configured identity provider." icon={<ShieldCheck size={31} weight="light"/>}/><DemoNotice>No action code is displayed, saved or submitted by this preview.</DemoNotice><Notice tone="warning"><p>{lt(target ? 'This link cannot be verified while authentication is disconnected. You can inspect the matching account-action screen below.' : 'The action is missing or is not supported by this frontend. Request a fresh link using the appropriate recovery page.')}</p></Notice>{target && <Button to={`${target}?state=${demoState}`}>Open {lt(mode === 'resetPassword' ? 'password recovery' : 'verification')} screen</Button>}<div className="auth-link-stack"><InlineLink to="/forgot-password">Request password recovery</InlineLink><InlineLink to="/verify-email">Email verification help</InlineLink><InlineLink to="/login">Back to sign in</InlineLink></div></AuthLayout>;
}

function AccountState({session = false}: {session?: boolean}) {
  const {logout} = useApp(); const navigate = useNavigate(); const [params] = useSearchParams();
  return <AuthLayout><AuthTitle title={lt(session ? 'Let’s reconnect.' : 'This account is restricted.')} description={session ? 'Your session has expired. Reauthenticate before continuing in your workspace.' : 'Workspace access is disabled or restricted. This does not delete your account’s recordings.'} icon={<LockKey size={31} weight="light"/>}/><Notice tone="warning"><p>{lt(session ? 'Non-sensitive demo drafts remain in this browser. Signing in again will return you to your intended application page.' : 'Please contact the project owner through your existing contact channel. The sign-in page cannot reactivate an account or change its role.')}</p></Notice>{DEMO_ENABLED && <DemoNotice>This is a demonstration account state. No real session or server permissions are changed.</DemoNotice>}<Button onClick={() => {logout(); navigate(`/login?returnTo=${encodeURIComponent(safeReturn(params.get('returnTo')))}`);}}>{lt(session ? 'Sign in again' : 'Sign out and return to sign in')}<ArrowRight size={17}/></Button><p className="auth-meta"><a href="/help">Get help</a></p></AuthLayout>;
}

function Legal({terms = false}: {terms?: boolean}) {
  return <div className="public-page legal-page"><PublicNav/><main id="main" className="legal-content"><p className="eyebrow">{lt(terms ? tx("Updated 5 November 2026") : tx("Updated 22 December 2026"))}</p><h1>{lt(terms ? tx("Terms of use") : tx("Privacy notice"))}</h1><Notice title={tx("Research use only")}><p>{tx("StethoFuse is operated by Ashraf Ali Hussain Al-Saloul for research and education. Use non-identifying recordings you have permission to use. Do not submit patient identifiers, emergency requests or clinical records. Contact the owner through Support for questions about this service or your data.")}</p></Notice>{terms ? <>
    <h2>{tx("A research workspace")}</h2><p>{lt(brand.name)} {tx(" supports cardiopulmonary recording management, sound separation and audio review for research and education. It is not a diagnostic service, a certified medical device or a source of treatment recommendations.")}</p>
    <h2>{lt(DEMO_ENABLED?tx("Using the demonstration"):tx("Using StethoFuse"))}</h2><p>{lt(DEMO_ENABLED?tx("Use fictional account details and non-sensitive demonstration content. Do not enter patient identifiers or real passwords. Processing stages and outputs in demonstration mode are simulated and do not establish accuracy or comparative algorithm performance."):tx("Use only non-sensitive audio you are authorized to use. Do not enter patient identifiers. Configured authentication is handled by Firebase; private recording access is enforced by the application backend. Sound separation uses the deployed research model. Outputs require review and must not be used to diagnose or treat."))}</p>
    <h2>{tx("Your account and access")}</h2><p>{tx("In the live research workspace, identity is verified by the configured provider. Roles and recording access are controlled by the backend. A Healthcare Staff application role does not verify professional qualifications. You may only access recordings you own or have been explicitly permitted to review.")}</p>
    <h2>{tx("Audio and review content")}</h2><p>{tx("You are responsible for obtaining authorization to use any audio you upload. Review notes must remain non-diagnostic. Do not attempt to bypass access restrictions or use another person’s account. Separation outputs must be considered alongside their original recording and processing provenance.")}</p>
    <h2>{tx("Separation method credit")}</h2><p>{tx("Heart and lung separation uses PENN by Wang, Yang, Gao and colleagues (IEEE Journal of Biomedical and Health Informatics, 2026). StethoFuse is not affiliated with the authors.")} <a className="inline-link" href="https://github.com/HsiWu/PENN-for-chest-sound-separation" target="_blank" rel="noopener noreferrer">{tx("PENN source")}</a></p>
    <h2>{tx("Availability and changes")}</h2><p>{tx("This research service may be interrupted or changed. No service-level commitment, clinical guarantee or suitability for patient care is offered. Keep your own permitted copies of important research files. For access problems or questions about these terms, contact Support.")}</p>
    <h2>{tx("Questions or access problems")}</h2><p>{tx("Use the support page to contact the project owner. Do not send credentials, reset links or sensitive recordings.")} <Link className="inline-link" to="/support">{tx('Contact support')}</Link></p>
    {!terms&&<><h2>{tx('Support messages')}</h2><p>{tx('When you contact support, your name, reply email and message are sent through Cloudflare to the project owner’s email inbox. These details are used to answer your request. Please do not include passwords, patient information or private audio.')}</p></>}
  </> : <>
    <h2>{tx("What this build stores")}</h2><p>{lt(DEMO_ENABLED?tx("The local demonstration stores fictional accounts, recording metadata, preferences, notes and simulated processing history in your browser. The selected fictional persona is kept in session storage. This is not secure authentication."):tx("Account metadata, profile pictures, recordings, processing results, grants and reviews are stored by the application service. In-app notifications show recent saved processing, review and sharing activity; email notifications are not enabled. Firebase manages identity and browser-session persistence. This application does not manually store passwords, action codes or tokens. SDK-managed session data remains accessible to same-origin JavaScript, so session persistence does not eliminate XSS risk."))}</p>
    <h2>{lt(DEMO_ENABLED?tx("What this build does not send"):tx("Connected operations and limitations"))}</h2><p>{lt(DEMO_ENABLED?tx("The demonstration does not send authentication emails, upload your audio or execute separation models. Password inputs are temporary form state and are discarded after the preview action. Passwords, reset codes, provider tokens and private audio must not be stored in local storage."):tx("Sign-in and email actions use the configured Firebase provider. Authorized file uploads and account operations use the same-origin API. Private media is loaded into temporary in-memory browser URLs and released when the page is left or the account signs out. Separation runs through the deployed research model; no synthetic outputs are substituted. Missing configuration fails closed."))}</p>
    <h2>{tx("Recording access")}</h2><p>{tx("Each live account owns its recordings and processing history. Sharing and review assignments grant explicit, revocable access. Administrator privileges do not automatically include access to private audio, passwords, reset links or account impersonation.")}</p>
    <h2>{tx("Connected services")}</h2><p>{tx("Firebase Authentication processes sign-in and account-recovery requests. Cloudflare provides the public HTTPS edge and support-email delivery. Application records and private audio are stored on the project owner’s infrastructure. These services process the information needed to provide their functions; this notice does not promise a particular data-residency region.")}</p>
    <h2>{lt(DEMO_ENABLED?tx("Your demonstration data"):tx("Managing your data"))}</h2><p>{lt(DEMO_ENABLED?tx("Signed-in demo users can inspect Data and storage settings and request simulated export or deletion actions. Browser data can also be cleared through browser settings. Demo deletion does not claim to delete live server data. Do not place real health information in this build."):tx("Privacy & data settings provide a metadata export; audio is downloaded separately from each recording. After a recent sign-in and explicit confirmation, Delete account permanently removes owned recordings, results and profile data from the live application and closes shared access. Minimal security records and saved contributions to other owners remain. Encrypted recovery copies follow the existing backup policy; a restore must preserve confirmed deletion records. Revocation and deletion cannot recall copies already downloaded by someone else. Do not place patient information in this research build."))}</p>
    {!DEMO_ENABLED&&<><h2>{tx("Guest access")}</h2><p>{tx("Guest access creates two temporary accounts without asking for a name, email or password. The recordings, results, notes and accounts are deleted from the live application when you sign out, or after three hours. A minimal security record without your content remains. A guest can share only between these two accounts. Do not upload patient recordings.")}</p></>}
    <h2>{tx("Retention and research limits")}</h2><p>{tx("Saved research files remain until you delete them or close your account; no automatic expiry period is promised. Minimal security records and contributions to other owners may remain. Encrypted backups are separate from the live service and must preserve confirmed deletions during recovery. Contact Support with access, correction or deletion questions. This service makes no claim of GDPR, HIPAA or other regulatory certification.")}</p>
  </>}<div className="toolbar"><Button to="/" variant="secondary"><ArrowLeft size={17}/> {tx(" Back to home")}</Button><InlineLink to={terms ? '/privacy' : '/terms'}>{lt(terms ? tx("Read privacy notice") : tx("Read terms of use"))}</InlineLink></div></main><Footer/></div>;
}

const utilityContent: Record<string, {code: string; title: string; text: string}> = {
  '/403': {code: '403', title: "This space is private.", text: 'Your account does not have permission to open this page or recording. Ask its owner for explicit access, or return to your own workspace.'},
  '/404': {code: '404', title: "A little off the path.", text: 'We could not find that page. The link may be incomplete, or the content may have moved.'},
  '/500': {code: '500', title: "Something interrupted us.", text: 'The requested page could not be completed. Reload to try again. Your saved recordings are unchanged.'},
  '/offline': {code: 'Offline', title: "Waiting for a connection.", text: 'Reconnect to continue with connected services. Keep this tab open to preserve any unsaved form details.'},
  '/maintenance': {code: 'A brief pause', title: "The workspace is resting.", text: 'The service is temporarily unavailable. Please try again later. No completion time has been confirmed.'},
};
function Utility({path}: {path: string}) {
  const {user} = useApp(); const [message, setMessage] = useState(''); const content = utilityContent[path] || utilityContent['/404'];
  return <div className="public-page utility-page"><PublicNav/><main id="main" className="utility-screen"><div className="utility-inner"><div className={`utility-code ${path === '/offline' || path === '/maintenance' ? "utility-code-text" : ''}`}>{lt(content.code)}</div><h1>{tx(content.title)}</h1><p>{lt(content.text)}</p><div className="toolbar">{['/offline','/500','/maintenance'].includes(path) && <Button onClick={() => window.location.reload()}><ArrowClockwise size={17}/> {tx(" Try again")}</Button>}<Button to={user ? '/app/dashboard' : '/'} variant="secondary">{lt(user ? tx("My workspace") : tx("Back to home"))} <ArrowRight size={17}/></Button>{path === '/403' && <Button to="/login" variant="ghost">{tx("Switch account")}</Button>}</div>{message && <p role="status" className="utility-feedback">{lt(message)}</p>}<a className="inline-link" href="/help">{tx("Get help ")}<ArrowRight size={16}/></a></div></main><Footer/></div>;
}

export default function PublicPages() {
  useLocale();
  const {pathname} = useLocation();
  const page = !DEMO_ENABLED&&isLiveAuthPath(pathname) ? <LiveAuthPages key={pathname} path={pathname}/> : (() => {
    switch (pathname.replace(/\/$/, '') || '/') {
      case '/': return <Navigate to="/" replace/>;
      case '/login': return <Login/>;
      case '/register': return <Register/>;
      case '/forgot-password': return <ForgotPassword/>;
      case '/reset-password': return <ResetPassword/>;
      case '/verify-email': return <VerifyEmail/>;
      case '/auth/action': return <AuthAction/>;
      case '/auth/callback': return <GoogleCallback/>;
      case '/account-disabled': return <AccountState/>;
      case '/session-expired': return <AccountState session/>;
      case '/privacy': return <Legal/>;
      case '/terms': return <Legal terms/>;
      case '/help': return <PublicHelp/>;
      case '/support': return <div className="public-page support-page"><PublicNav/><main className="legal-content support-content" id="main"><SupportForm/></main><Footer/></div>;
      default: return <Utility path={pathname}/>;
    }
  })();
  return page;
}

function PublicHelp(){return <div className="public-page"><PublicNav/><main className="legal-content" id="main"><h1>{tx('Help with your workspace')}</h1><p>{tx('Start with a recording you have permission to use. StethoFuse is for research and education, not diagnosis.')}</p><h2>{tx('Recording and uploading')}</h2><p>{tx('Use a PCM WAV file up to 25 MiB. For browser recording, allow microphone access, record, then stop and preview before saving. If microphone access is blocked, change the permission in your browser address bar or upload a file instead.')}</p><h2>{tx('Signing in')}</h2><p>{tx('Sign in with email and password or Google, then verify your email before opening the workspace. If an email does not arrive, check spam and request another from the verification screen. Use password recovery if needed.')}</p><h2>{tx('Sharing and reviews')}</h2><p>{tx('Use an exact account handle to share a specific original or result. A review assignment does not unlock every audio component. Permissions can be revoked; previously downloaded copies cannot be recalled.')}</p><div className="toolbar"><Button to="/login">{tx('Sign in')}</Button><Button to="/forgot-password" variant="secondary">{tx('Reset password')}</Button></div><h2>{tx('Need more help?')}</h2><p>{tx('Send a message directly from the support page. You do not need to open an email app.')}</p><Button to="/support">{tx('Contact support')}<ArrowRight size={17}/></Button></main><Footer/></div>;}
