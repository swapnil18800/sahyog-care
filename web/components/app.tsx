'use client';
import Link from 'next/link';
import {useEffect,useState,type FormEvent,type ReactNode} from 'react';
import {usePathname} from 'next/navigation';
import {Activity,ArrowRight,CalendarDays,FileText,Heart,LayoutDashboard,LockKeyhole,LogOut,Search,ShieldCheck,Stethoscope,Upload,Users,ClipboardList} from 'lucide-react';
import {supabase} from '@/lib/supabase-browser';
import {api,post,humanError} from '@/lib/api';
import {Button,Input,Badge,Card,Message,Heading,Empty,CitationLink} from './ui';
import type {Me} from '@/lib/contracts';
import Home from './domains/home';
import SignIn from './domains/signin';
import Doctors from './domains/doctors';
import Records from './domains/records';
import Clinician from './domains/clinician';
import Symptoms from './domains/symptoms';
import Audit from './domains/audit';
const routes=[{href:'/',label:'Overview',icon:LayoutDashboard},{href:'/doctors',label:'Book a doctor',icon:Stethoscope},{href:'/records',label:'My records',icon:FileText},{href:'/symptoms',label:'Describe symptoms',icon:Heart},{href:'/clinician',label:'Clinician workspace',icon:ClipboardList}];
export default function CareApp(){
 const path=usePathname();const [me,setMe]=useState<Me|null>(null),[authReady,setAuthReady]=useState(false),[error,setError]=useState('');
 useEffect(()=>{let active=true;const refresh=async()=>{try{const session=await supabase()?.auth.getSession();if(session?.data.session){const m=await api<Me>('/me');if(active)setMe(m);}else if(active)setMe(null);}catch(e){if(active)setError(humanError(e));}finally{if(active)setAuthReady(true);}};void refresh();const sub=supabase()?.auth.onAuthStateChange(()=>{setTimeout(()=>void refresh(),0);});return()=>{active=false;sub?.data.subscription.unsubscribe();};},[]);
 return <div className="shell"><a href="#content" className="skip">Skip to content</a><aside className="sidebar"><Link href="/" className="brand"><span className="brand-mark"><Activity size={23}/></span><span>sahyog<span className="brand-care">care</span></span></Link><p className="nav-caption">YOUR CARE, CONNECTED</p><nav aria-label="Main navigation">{routes.map(r=><Link aria-current={path===r.href?'page':undefined} key={r.href} href={r.href} className={`nav-link ${path===r.href?'active':''}`}><r.icon size={20}/><span>{r.label}</span></Link>)}</nav><div className="sidebar-note"><ShieldCheck size={24}/><h3>Your care, connected</h3><p>Appointments, records and consultation notes in one place.</p><Badge tone="green">Local workspace</Badge></div><div className="sidebar-foot"><span className="avatar small">SC</span><div>Sahyog Care<span>Patient & clinician workspace</span></div></div></aside><div className="workspace"><header className="topbar"><div><span className="desktop-label">{path==='/clinician'?'Clinician area':'Patient area'}</span><Badge>Local workspace</Badge></div><div className="account">{me?<><span className="account-name">{me.role.replace('_',' ')}<small>Signed in</small></span><Button variant="ghost" aria-label="Sign out" onClick={async()=>{await supabase()?.auth.signOut();setMe(null);}}><LogOut size={18}/></Button></>:<div><Link className="button ghost" href="/sign-in">Sign in</Link><Link className="button secondary" href="/sign-up">Create account</Link></div>}</div></header><main id="content">{error&&<Message error>{error}</Message>}{!authReady?<Message>Checking session…</Message>:path==='/sign-in'?<SignIn/>:path==='/sign-up'?<SignIn signUp/>:path==='/doctors'?<Doctors me={me}/>:path==='/records'?<Records me={me}/>:path==='/clinician'?<Clinician me={me}/>:path==='/symptoms'?<Symptoms me={me}/>:path==='/audit'?<Audit me={me}/>:<Home me={me}/>}</main><footer>Sahyog Care <span>Appointment times shown in IST · Asia/Kolkata</span></footer></div></div>;
}
