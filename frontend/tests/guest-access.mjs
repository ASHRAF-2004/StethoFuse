// Guest access on the compiled site with a stand-in API: both roles, a failed sign-out, a refused start and Arabic.
import {chromium} from 'playwright-core';import AxeBuilder from '@axe-core/playwright';import assert from 'node:assert/strict';
const base=process.argv[2];
const people={'guest.staff':{role:'healthcare_staff',uid:'guest:s',handle:'guest.staff'},'guest.analyst':{role:'audio_analyst',uid:'guest:a',handle:'guest.analyst'}};
const browser=await chromium.launch();
try{
 const context=await browser.newContext({viewport:{width:1440,height:1000},reducedMotion:'reduce'}),page=await context.newPage(),errors=[],ended=[];
 page.on('pageerror',error=>errors.push(String(error)));
 let full=true,failEnd=true;
 await context.route('**/api/**',route=>{
  const request=route.request(),path=new URL(request.url()).pathname.slice(4),token=request.headers().authorization?.slice(7),json=(value,status=200)=>route.fulfill({status,contentType:'application/json',body:JSON.stringify(value)});
  if(path==='/guest')return full?json({detail:{code:'guest_limit'}},429):json({expires_at:0,accounts:{healthcare_staff:{uid:'guest:s',token:'guest.staff'},audio_analyst:{uid:'guest:a',token:'guest.analyst'}}},201);
  if(path==='/guest/end'){ended.push(token);return failEnd?json({},503):route.fulfill({status:204});}
  const person=people[token];if(!person)return json({detail:{code:'invalid_token'}},401);
  if(path.startsWith('/auth/'))return json({mode:'live',user:{id:person.uid,uid:person.uid,email:'guest@guest.invalid',display_name:'Guest',role:person.role,status:'active',email_verified:true,handle:person.handle},capabilities:{recordings:true,sharing:true,reviews:true,admin:false,ensemble:false},guest:{expires_at:Date.now()/1000+3600,partner_handle:'other',max_recordings:3}});
  return json({items:[],preferences:{},unread:0});
 });
 await page.goto(base+'/login');await page.getByRole('button',{name:'Try as a guest'}).click();
 await page.getByText('All guest places are in use.').waitFor();
 full=false;await page.getByRole('button',{name:'Try as a guest'}).click();
 await page.getByText('Guest access: you are healthcare staff').waitFor();
 assert.deepEqual((await new AxeBuilder({page}).include('.sf-guest-banner').analyze()).violations,[]);
 await page.reload();await page.getByText('Guest access: you are healthcare staff').waitFor();
 await page.getByRole('button',{name:'Switch to audio analyst'}).click();await page.getByText('Guest access: you are the audio analyst').waitFor();
 const signOut=page.locator('.sf-signout');
 await signOut.click();await page.getByText('Sign-out could not be completed.').waitFor();
 assert(await page.getByText('Guest access: you are the audio analyst').isVisible(),'A failed deletion must not look like a completed sign-out');
 await page.setViewportSize({width:390,height:844});assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'The banner must fit a phone');
 await page.setViewportSize({width:1440,height:1000});await page.locator('.studio-language').first().click();await page.getByText('دخول الضيف').first().waitFor();
 failEnd=false;await signOut.click();await page.waitForURL(/\/login$/);
 assert.deepEqual(ended,['guest.analyst','guest.analyst']);assert.equal(await page.evaluate(()=>sessionStorage.getItem('stethofuse-guest')),null);
 assert.deepEqual(errors,[]);
 console.log('PASS guest access: full, start, reload, switch role, failed and completed sign-out, phone width and Arabic.');
}finally{await browser.close();}
