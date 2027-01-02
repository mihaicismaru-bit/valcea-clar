// Desenele articolului zilnic „Vâlcea azi”: fila de calendar (în fiecare zi) și omul zilei (la ocazii).
// Totul e SVG desenat din cod. Datele vin din scripts/azi_video.py, în AZI; aici nu se calculează nimic despre zi.
const K='#1d1238',cl=(x,a=0,b=1)=>Math.max(a,Math.min(b,x)),L=(t,a,b)=>cl((t-a)/(b-a)),mix=(a,b,k)=>a+(b-a)*k,
ease=x=>x*x*(3-2*x),back=x=>{x=cl(x);const c=1.9;return 1+(c+1)*(x-1)**3+c*(x-1)**2},S=Math.sin,PI=Math.PI;
let sd=5;const R=()=>(sd=(sd*16807)%2147483647)/2147483647;
const COL=['#ffd23f','#ff5d8f','#4de3c1','#7cc6ff','#ff8c42'];
const conf=[...Array(90)].map((_,i)=>[(R()-.5)*1500,-500-R()*900,R()*6,COL[i%5],14+R()*16]);
const T=(x,y,z,s,f='#fff',o=K,w=22,ex='')=>`<text x="${x}" y="${y}" font-size="${z}" text-anchor="middle" fill="${f}" stroke="${o}" stroke-width="${w}" stroke-linejoin="round" paint-order="stroke" ${ex}>${s}</text>`;
const G=(x,y,s,r,c,sx=1,sy=1)=>`<g transform="translate(${x} ${y}) rotate(${r}) scale(${s*sx} ${s*sy})">${c}</g>`;
const eye=(x,y,r,px,py,bl)=>bl?`<path d="M${x-r} ${y}q${r} ${r*.7} ${2*r} 0" fill="none" stroke="${K}" stroke-width="${r*.35}" stroke-linecap="round"/>`:`<circle cx="${x}" cy="${y}" r="${r}" fill="#fff" stroke="${K}" stroke-width="${r*.22}"/><circle cx="${x+px*r*.35}" cy="${y+py*r*.35}" r="${r*.52}" fill="${K}"/><circle cx="${x+px*r*.35-r*.18}" cy="${y+py*r*.35-r*.2}" r="${r*.17}" fill="#fff"/>`;
const B=(f,w=9)=>`fill="${f}" stroke="${K}" stroke-width="${w}" stroke-linejoin="round"`,ln=(d,w=9,c=K)=>`<path d="${d}" fill="none" stroke="${c}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round"/>`;
function man(t,p){const {al,ar,mouth=0,px=0,py=0,bob=0,br=0,hold='',lit=0,sweat=0}=p,sk=lit?'#ffe0b0':'#ffcfa3',pj=p.pj||'#6fa8e8';let s='';
 s+=`<path d="M-62 -130V-20M62 -130V-20" stroke="${K}" stroke-width="92"/><path d="M-62 -130V-24M62 -130V-24" stroke="${p.leg||pj}" stroke-width="74"/><path d="M-128 0q-4 -50 58 -50q50 0 50 50zM128 0q4 -50 -58 -50q-50 0 -50 50z" ${B(p.shoe||'#ff8fb0',9)}/><circle cx="-78" cy="-50" r="17" fill="#fff"/><circle cx="78" cy="-50" r="17" fill="#fff"/>`;
 s+=`<g transform="translate(0 ${bob})"><path d="M-126 -400Q-186 -230 -158 -110Q0 -60 158 -110Q186 -230 126 -400Q0 -450 -126 -400Z" ${B(pj,10)}/>`;
 if(p.shirt)s+=p.shirt;else s+=ln('M-96 -404Q-130 -240 -108 -96M-48 -418Q-62 -240 -52 -86M48 -418Q62 -240 52 -86M96 -404Q130 -240 108 -96',9,'#d8e9ff')+[-340,-270,-200].map(y=>`<circle cx="0" cy="${y}" r="11" ${B('#fff',5)}/>`).join('');
 const arm=(d,[x,y,bx,by])=>{const q=`M${d*122} -360Q${bx} ${by} ${x} ${y}`;return ln(q,68)+ln(q,52,pj)+`<circle cx="${x}" cy="${y}" r="37" ${B(sk,8)}/>`+ln(`M${x-12} ${y-32}v22M${x+12} ${y-32}v22`,6)};
 s+=arm(-1,al)+hold+arm(1,ar);
 s+=`<g transform="translate(0 -410) rotate(${p.tilt||0})"><circle cx="-148" cy="-120" r="32" ${B(sk,9)}/><circle cx="148" cy="-120" r="32" ${B(sk,9)}/><path d="M-146 -130Q-146 -262 0 -262Q146 -262 146 -130Q150 8 0 12Q-150 8 -146 -130Z" ${B(sk,10)}/>`;
 s+=`<path d="M-140 -60Q-128 8 0 10Q128 8 140 -60Q90 -24 0 -30Q-90 -24 -140 -60Z" fill="#8a6a5a" opacity=".28"/><path d="M-152 -150Q-176 -210 -136 -226Q-150 -276 -96 -268Q-86 -316 -36 -286Q0 -330 34 -288Q84 -318 96 -268Q150 -276 136 -226Q176 -210 152 -150Q120 -214 60 -206Q0 -226 -60 -206Q-120 -214 -152 -150Z" ${B('#4a2c1a',9)}/>`;
 if(p.hat)s+=`<g transform="translate(70 -268) rotate(24)"><path d="M-58 4L0 -156L58 4Q0 24 -58 4Z" ${B('#ffd23f',8)}/>${ln('M-36 -44L40 -34M-20 -92L26 -84',13,'#ff5d8f')}<circle cx="0" cy="-158" r="22" ${B('#4de3c1',7)}/></g>`;
 const bl=(t+.9)%2.3<.1;s+=`<path d="M-88 -76q34 18 68 0M88 -76q-34 18 -68 0" fill="none" stroke="#c98d6c" stroke-width="9" stroke-linecap="round"/>`+eye(-54,-118,35,px,py,bl)+eye(54,-118,35,px,py,bl);
 s+=ln(`M-96 ${-172+br*16}L-22 ${-172-br*16}M96 ${-172+br*16}L22 ${-172-br*16}`,16)+`<ellipse cx="0" cy="-76" rx="26" ry="20" ${B('#ffb58a',8)}/>`;
 s+=mouth>.05?`<path d="M-44 -26Q0 -36 44 -26Q40 ${-18+34*mouth} 0 ${-16+36*mouth}Q-40 ${-18+34*mouth} -44 -26Z" fill="${K}"/>`:ln(p.sad?'M-34 -12q34 -18 68 0':'M-38 -22q38 26 76 0',10);
 s+=`<path d="M0 -50Q-30 -68 -78 -32Q-40 -18 0 -36Q40 -18 78 -32Q30 -68 0 -50Z" ${B('#4a2c1a',7)}/>`;
 if(sweat)s+=`<path d="M-118 ${-190+sweat*70}q-22 34 0 40q22 -6 0 -40z" ${B('#8fd8ff',6)}/>`;
 return s+'</g></g>'}
const TL=(x,y,z,s,f=K,ex='')=>T(x,y,z,s,f,'#fff',0,ex);
const TAU=2*PI,CX=document.createElement('canvas').getContext('2d');
const potr=(s,z,w,f)=>{CX.font=`${f.split(' ')[0]} ${z}px ${f.split(' ')[1]}`;return Math.min(z,z*w/CX.measureText(s).width)};
const U=(x,y,z,s,f,c='bm',a='middle',ex='')=>`<text class="${c}" x="${x}" y="${y}" font-size="${z}" text-anchor="${a}" fill="${f}" ${ex}>${s}</text>`;

const gr=n=>(n<0?'-'+(-n):n)+'°',are=d=>d.max!=null;
const FULG=(x,y,r,c)=>`<g transform="translate(${x} ${y})">`+[0,60,120].map(a=>`<path d="M${-r} 0H${r}" stroke="${c}" stroke-width="${r*.34}" stroke-linecap="round" transform="rotate(${a})"/>`).join('')+'</g>';
// pictograma vremii, centrată, lată de ~200
function ic(w,x,y,s,t=0,o={}){const c=o.c||'#fff',st=o.st?`stroke="${o.st}" stroke-width="${o.sw||8}" stroke-linejoin="round"`:'',sun=o.sun||'#ffb81c',rn=o.rn||'#5db7ff';let g='';
 if(w=='var'||w=='soare'){const q=w=='soare';g+=`<g transform="translate(${q?0:44} ${q?0:-40}) scale(${q?1.15:1})">`;for(let i=0;i<10;i++)g+=`<path d="M-7 -66L0 -94L7 -66Z" fill="${sun}" transform="rotate(${i*36+t*18})"/>`;g+=`<circle r="54" fill="${sun}" ${st}/></g>`}
 if(w=='ploaie'||w=='ninsoare'||w=='lapovita')for(let i=0;i<5;i++){const k=(t*(w=='ninsoare'?.6:1.3)+i*.37)%1,op=o.fix?1:Math.min(1,(1-k)*3),f=w=='ninsoare'||(w=='lapovita'&&i%2);
  g+=`<g opacity="${op}">`+(f?FULG(-58+i*30,70+k*50,13,rn):`<path d="M${-58+i*30} ${52+k*58}l-10 30" stroke="${rn}" stroke-width="11" stroke-linecap="round"/>`)+'</g>'}
 if(w=='ceata')for(let i=0;i<3;i++)g+=`<path d="M${-96+i*14} ${78+i*26}H${84-i*10}" stroke="${o.st||rn}" stroke-width="12" stroke-linecap="round" opacity=".7"/>`;
 if(w!='soare')g+=`<path transform="translate(${S(t*1.2)*5} 0)" d="M-62 50Q-112 50 -112 6Q-112 -36 -70 -38Q-56 -88 -6 -84Q36 -82 46 -40Q92 -44 98 4Q100 50 54 50Z" fill="${c}" ${st}/>`;
 return `<g transform="translate(${x} ${y}) scale(${s})">${g}</g>`}

// ---------- fila de calendar ----------
const horezu=(()=>{const c=[540,780];let s='';
 const ring=(r,f)=>s+=`<circle cx="540" cy="780" r="${r}" fill="${f}"/>`;
 const rot=(n,f)=>{for(let i=0;i<n;i++)s+=`<g transform="translate(540 780) rotate(${i*360/n})">${f(i)}</g>`};
 ring(1180,'#8e3320');rot(60,i=>`<path d="M-50 -1120q50 -70 100 0" fill="none" stroke="#f1e4c3" stroke-width="12"/>`);
 ring(1075,'#f1e4c3');rot(56,i=>`<circle cy="-1035" r="14" fill="${i%2?'#23603f':'#8e3320'}"/>`);
 ring(995,'#23603f');rot(40,i=>`<path d="M-78 -900Q-78 -985 0 -985Q78 -985 78 -900Z" fill="${i%2?'#f1e4c3':'#e3b04b'}" stroke="#16402f" stroke-width="7"/><path d="M-44 -900Q-44 -950 0 -950Q44 -950 44 -900Z" fill="#8e3320"/><circle cy="-912" r="12" fill="#f1e4c3"/>`);
 ring(898,'#f1e4c3');rot(44,i=>`<path d="M-62 -850q31 -52 62 0t62 0" fill="none" stroke="#1f4f8f" stroke-width="13"/>`);
 ring(800,'#8e3320');rot(36,i=>`<path d="M0 -770l34 58l-34 58l-34 -58z" fill="#e3b04b"/><circle cx="62" cy="-712" r="11" fill="#f1e4c3"/>`);
 ring(630,'#16402f');return s})();
const hz=(k,dy)=>`<rect width='1080' height='1920' fill='#16402f'/><g transform="translate(${540*(1-k)} ${780*(1-k)+dy}) scale(${k})">${horezu}</g>`;
const RED='#c9141e',INK='#17130f',VERDE='#1d7a46',W=880,H=1130,IP={c:'#aebac4',rn:'#1f6fc0',sun:'#f2a900'};
function fila(i,o={}){const d=AZI.zile[i],c=d.liber?RED:INK;let s=`<path d="M0 0H${W}V${H}H0Z" fill="#fdfcf8"/><rect width="${W}" height="64" fill="#a80f18"/>`;
 for(let x=40;x<W;x+=50)s+=`<rect x="${x-9}" y="26" width="18" height="12" rx="6" fill="#f6d9c4"/>`;
 s+=U(W/2,168,92,d.zi.toUpperCase(),c,'bm','middle','letter-spacing="4"')+U(W/2,226,44,d.luna+' '+d.an,INK,'o7');
 const nz=String(d.nr).length>1?(o.st?470:520):560,nx=o.st?(String(d.nr).length>1?350:370):W/2;
 s+=U(nx,nz==560?676:nz==520?662:640,nz,d.nr,c,'bm');
 const ln2=y=>`<path d="M60 ${y}H${W-60}" stroke="${INK}" stroke-width="3"/>`;s+=ln2(716)+`<path d="M60 724H${W-60}" stroke="${INK}" stroke-width="1.5"/>`+ln2(872);
 d.sfinti.forEach((l,q)=>s+=U(W/2,(d.sfinti.length>1?782:812)+q*56,potr(l,52,750,'700 OS'),l,c,'o7'));
 const cel=o.trei?[i,i+1,i+2].filter(j=>AZI.zile[j]&&are(AZI.zile[j])):[];
 if(cel.length>1)cel.forEach((j,q)=>{const w=760/cel.length,x=60+w*(q+.5),e=AZI.zile[j];if(q)s+=`<path d="M${x-w/2} 894V1088" stroke="${INK}" stroke-width="2" opacity=".35"/>`;
  s+=U(x,926,38,q==0?'azi':q==1?'mâine':e.zi,INK,'o7')+ic(e.vreme,x-66,990,.47,o.t||0,{...IP,fix:!o.t})+U(x+64,1008,72,gr(e.max),INK,'b7')+U(x,1090,potr(e.text,38,w-16,'400 OS'),e.text,INK,'os')});
 else if(are(d)&&i>0)s+=ic(d.vreme,200,985,.95,o.t||0,IP)+U(430,1018,128,gr(d.max),INK,'b7')+U(560,980,potr(d.text,46,265,'700 OS'),d.text,INK,'o7','start')+U(560,1036,46,'minima '+gr(d.min),INK,'os','start');
 if(o.st){const k=o.st,v=d.liber?VERDE:INK,l=o.sl||d.eticheta;s+=`<g transform="translate(${W-178} 330) rotate(-14) scale(${mix(2.6,1,ease(k))})" opacity="${cl(k*2)}"><rect x="-148" y="-66" width="296" height="132" rx="14" fill="#fdfcf8" fill-opacity=".86" stroke="${v}" stroke-width="9"/><rect x="-134" y="-52" width="268" height="104" rx="8" fill="none" stroke="${v}" stroke-width="3"/>`+U(0,20,potr(l,60,238,'900 BM'),l,v,'bm')+'</g>'}
 return s}
const teanc=(()=>{let s='';for(let i=4;i>0;i--)s+=`<path d="M${i*3} ${H-6+i*6}H${W-i*3}" stroke="#d9d3c3" stroke-width="6"/>`;return s})();
const rupt=()=>[.08,...AZI.zile.slice(2,AZI.tinta+1).map((_,i)=>3.8+i*.75)];
function calendar(still,t){const dx=100;let o;const umbra=y=>`<rect x="${dx-8}" y="${y}" width="${W+16}" height="${H+40}" fill="#000" opacity=".28" filter="blur(18px)"/>`;
 if(still)return hz(.56,50)+umbra(60)+`<g transform="translate(${dx} 44)">${teanc}${fila(1,{trei:1,st:1})}</g><rect y="1206" width="1080" height="144" fill="#a80f18"/>`
  +U(60,1270,potr(AZI.bara,46,960,'700 OS'),AZI.bara,'#fff','o7','start')+U(60,1324,38,'Vâlcea azi, pe valceaclar.ro','#f6d9c4','os','start');
 // fila de ieri se rupe, ștampila cade, apoi filele zboară până la ziua așteptată
 const y=330,tr=rupt(),D=.55,N=AZI.tinta;let cur=0;tr.forEach(q=>{if(t>q)cur++});
 o=hz(.66,120)+umbra(y+16);const ult=cur==N&&N>1,tc=tr[cur-1];
 const st=cur==1?L(t,1,1.18):cur>1?L(t,tc+(ult?.5:.12),tc+(ult?.68:.26)):0;
 const a1=cur==1?1.18:ult?tc+.68:99,sh=t>a1&&t<a1+.25?S(t*90)*6:0;
 o+=`<g transform="translate(${dx+sh} ${y})">${teanc}${fila(cur,{trei:cur==1,st,t:t+.01,sl:ult?AZI.stampila:0})}</g>`;
 if(cur){const k=(t-tc)/D;if(k<1){const e=k*k;o+=`<g transform="translate(${dx+e*520} ${y-e*260-k*60}) rotate(${e*38} ${W} 0) skewX(${-k*9})"><path d="M0 64H${W}V${H}H0Z" fill="#000" opacity=".18" transform="translate(-14 20)"/>${fila(cur-1,{trei:cur==2,st:cur>1?1:0})}</g>`}}
 const c=AZI.titluri[cur<2?0:cur-1];
 return o+`<rect width="1080" height="300" fill="#a80f18"/>`+U(540,160,potr(c[0],76,960,'900 BM'),c[0],'#fff','bm')+U(540,252,potr(c[1],76,960,'900 BM'),c[1],'#ffd98a','bm')
  +`<rect y="1530" width="1080" height="390" fill="#16402f"/>`+U(540,1606,50,'Vâlcea azi','#fff','bm')+U(540,1662,42,'în fiecare dimineață pe valceaclar.ro','#e9dcb9','os')}

// ---------- omul zilei ----------
const drops=[...Array(90)].map(()=>[R()*1200,R()*1500,.7+R()*.6]);
const mug=(x,y)=>`<g transform="translate(${x} ${y})"><path d="M36 -38q40 0 36 30q-4 26 -38 24" fill="none" stroke="${K}" stroke-width="22"/><path d="M36 -38q40 0 36 30q-4 26 -38 24" fill="none" stroke="#fff" stroke-width="9"/><path d="M-42 -60H42L34 44Q0 56 -34 44Z" ${B('#fff',9)}/><path d="M-40 -28q13 -18 26 0t26 0t26 0" fill="none" stroke="#a8401f" stroke-width="8"/><path d="M-37 4q12 -16 25 0t25 0t25 0" fill="none" stroke="#2f8f5b" stroke-width="8"/></g>`;
const steam=(x,y,t)=>[-18,16].map((d,i)=>`<path d="M${x+d} ${y}q${14*S(t*3+i)} -26 0 -50t0 -50" fill="none" stroke="#fff" stroke-width="11" stroke-linecap="round" opacity=".75"/>`).join('');
const umb=(x,y)=>`<g transform="translate(${x} ${y})"><path d="M0 120V-300" stroke="${K}" stroke-width="24" stroke-linecap="round"/><path d="M0 120V-300" stroke="#ffd23f" stroke-width="10"/><path d="M-310 -250Q-270 -490 0 -500Q270 -490 310 -250Q260 -300 206 -250Q154 -300 103 -250Q52 -300 0 -250Q-52 -300 -103 -250Q-154 -300 -206 -250Q-260 -300 -310 -250Z" ${B('#ff5d8f',11)}/><path d="M-103 -250Q-90 -420 0 -500Q90 -420 103 -250Q52 -300 0 -250Q-52 -300 -103 -250Z" ${B('#ffd23f',8)}/></g>`;
const brief=(x,y)=>`<g transform="translate(${x} ${y})"><path d="M-34 24V0Q-34 -14 0 -14Q34 -14 34 0V24" fill="none" stroke="${K}" stroke-width="16"/><rect x="-92" y="20" width="184" height="128" rx="18" ${B('#8f4b26',10)}/><path d="M-92 76H92" stroke="${K}" stroke-width="8"/><rect x="-16" y="62" width="32" height="30" rx="6" ${B('#ffd23f',6)}/></g>`;
const coat=`<path d="M-50 -416L0 -330L50 -416L72 -400L30 -250L0 -330L-30 -250L-72 -400Z" ${B('#f2b705',8)}/><path d="M0 -330V-92" stroke="${K}" stroke-width="7"/>`+[-260,-190,-130].map(y=>`<circle cx="24" cy="${y}" r="10" ${B('#fff',5)}/>`).join('');
const suit=`<path d="M-46 -418L0 -300L46 -418Z" ${B('#fff',7)}/><path d="M-12 -404H12L20 -270L0 -236L-20 -270Z" ${B('#e8283a',6)}/><path d="M-60 -420L0 -270L-34 -210M60 -420L0 -270L34 -210M0 -236V-92" fill="none" stroke="${K}" stroke-width="8" stroke-linejoin="round"/>`;
const sunb=(x,y,a,b,t,w=1080,h=1920)=>{let s=`<rect width="${w}" height="${h}" fill="${a}"/>`;for(let i=0;i<12;i++){const g=(i/12+t*.02)*TAU;s+=`<path d="M${x} ${y}L${x+2200*Math.cos(g)} ${y+2200*S(g)}L${x+2200*Math.cos(g+.26)} ${y+2200*S(g+.26)}Z" fill="${b}"/>`}return s};
const rain2=(t,w,h,n=46)=>{let s='';drops.slice(0,n).forEach(([x,y,v])=>{const X=x*w/1080,yy=(y*h/1500+t*1300*v)%h;s+=`<path d="M${X} ${yy}l-9 44" stroke="#dff2ff" stroke-width="7" stroke-linecap="round" opacity=".75"/>`});return s};
const off2=(w,h,fy)=>{let s=`<rect width="${w}" height="${h}" fill="#c9ced6"/>`;for(let x=0;x<w;x+=110)s+=`<path d="M${x} 0V${fy}" stroke="#b9bfc9" stroke-width="8"/>`;return s+`<rect y="${fy}" width="${w}" height="${h-fy}" fill="#7d8796"/><path d="M0 ${fy}H${w}" stroke="${K}" stroke-width="10"/>`};
const nins=(t,w,h,n=46)=>drops.slice(0,n).map(([x,y,v])=>FULG((x*w/1080+S(t*2+y)*18),(y*h/1500+t*260*v)%h,9+v*9,'#fff')).join('');
const OM={
 cafea:(t,x,y,s)=>G(x,y,s,0,man(t,{al:[-150,-150,-230,-200],ar:[176,-330,270,-180],hold:steam(176,-420,t),mouth:.45,br:0,px:.5,py:-.1,tilt:S(t*2)*3,bob:S(t*3)*3})+mug(186,-344)+`<circle cx="150" cy="-330" r="30" ${B('#ffcfa3',8)}/>`),
 umbrela:(t,x,y,s)=>G(x,y,s,0,man(t,{pj:'#f2b705',shirt:coat,leg:'#3b5bdb',shoe:'#e8283a',al:[-170,-170,-240,-230],ar:[200,-330,280,-210],hold:G(200,-330,.84,0,umb(0,0)),px:-.4,py:-.8,br:.7,sad:1,tilt:S(t*2)*2})),
 munca:(t,x,y,s)=>G(x,y,s,S(t*5)*2,man(t,{pj:'#3a4a63',shirt:suit,leg:'#3a4a63',shoe:'#7a4420',al:[-176,-170,-240,-230],ar:[176,-150,240,-220],hold:brief(176,-150),py:.5,br:1,sad:1,sweat:.5,bob:Math.abs(S(t*5))*8,tilt:-4})),
 zapada:(t,x,y,s)=>G(x,y,s,S(t*4)*2,man(t,{pj:'#f2b705',shirt:coat,leg:'#3b5bdb',shoe:'#e8283a',al:[-220,-520,-290,-320],ar:[220,-520,290,-320],mouth:.5,br:.2,py:-.7})),
 bucurie:(t,x,y,s)=>{const h=Math.abs(S(t*TAU));return G(x,y-h*50,s,S(t*TAU)*3,man(t,{al:[-225,-600,-290,-330],ar:[225,-600,290,-330],mouth:.6+.4*h,br:.3,py:-.2}))}};
const fund=(sc,t,w,h,x,y,fy)=>sc=='cafea'?sunb(x,y,'#ffc93c','#ffd86b',t,w,h):sc=='bucurie'?sunb(x,y,'#19a7a0','#35bdb2',t,w,h):sc=='munca'?off2(w,h,fy):
 `<rect width="${w}" height="${h}" fill="${sc=='zapada'?'#6fa3cf':'#4d7ea8'}"/>`+(fy<h?`<rect y="${fy}" width="${w}" height="${h-fy}" fill="${sc=='zapada'?'#eaf3fb':'#39617f'}"/>`:'');
const cade=(sc,t,w,h,n)=>sc=='umbrela'?rain2(t,w,h,n):sc=='zapada'?nins(t,w,h,n):'';
const CUL={rosu:['#e8283a','#fff'],galben:['#ffd23f',K],portocaliu:['#ff8c1a',K],alb:['#fff',K]};
const tag=(x,y,z,s,c,w0)=>{z=potr(s,z,w0-70,'800 B');const w=CX.measureText(s).width*z/parseFloat(CX.font.split(' ')[1])+70;return G(x,y,1,-3,`<rect x="${-w/2}" y="${-z*.72}" width="${w}" height="${z*1.3}" rx="${z*.36}" ${B(CUL[c][0],9)}/>`+TL(0,z*.33,z,s,CUL[c][1]))};
const Q=()=>AZI.om.map((_,i)=>i*2.3);
function om(still,t){let o='';const E=AZI.om;
 if(still){const cp=(i,x,y,w,h,c)=>`<defs><clipPath id="k${i}"><rect width="${w}" height="${h}"/></clipPath></defs><g transform="translate(${x} ${y})"><g clip-path="url(#k${i})">${c}</g><rect width="${w}" height="${h}" fill="none" stroke="${K}" stroke-width="14"/></g>`;
  const a=E[0];o+=cp(0,0,0,1080,720,fund(a.scena,.3,1080,720,760,420,720)+OM[a.scena](.3,a.scena=='umbrela'?740:780,900,a.scena=='umbrela'?1:1.12)+cade(a.scena,.3,1080,720,40)+T(300,150,104,a.cap,'#fff',K,24)+tag(300,262,112,a.eticheta,a.culoare,480)
   +(are(a)?T(300,560,250,gr(a.max),'#fff',K,32)+T(300,650,potr(a.text,58,430,'800 B'),a.text,'#fff',K,16,'word-spacing="14"'):''));
  E.slice(1,3).forEach((e,i)=>o+=cp(i+1,i*540,720,540,510,fund(e.scena,.3,540,510,390,300,430)+OM[e.scena](i?0:.3,e.scena=='umbrela'?350:392,620,.66)+cade(e.scena,.3,540,510,26)+T(150,92,potr(e.cap,66,250,'800 B'),e.cap,'#fff',K,18)+tag(140,178,40,e.eticheta,e.culoare,262)
   +(are(e)?T(124,390,118,gr(e.max),'#fff',K,16)+T(128,468,potr(e.text,50,220,'800 B'),e.text,'#fff',K,14,'word-spacing="10"'):'')));
  const z=potr(AZI.bara,56,750,'800 B');return o+`<rect y="1230" width="1080" height="120" fill="${K}"/><text x="40" y="1308" font-size="${z}" fill="#ffd23f">${AZI.bara}</text><text x="1044" y="1308" font-size="40" fill="#fff" text-anchor="end">Vâlcea Clar</text>`}
 let i=0;Q().forEach((q,j)=>{if(t>=q)i=j});const e=E[i],a=t-i*2.3,sc=e.scena,fy=1560,p=i?back(L(a,0,.3)):1,mers=sc=='munca'&&i,x=mers?mix(-300,540,ease(L(a,0,.9))):540;
 o+=fund(sc,t,1080,1920,540,1000,1480)+(sc=='umbrela'?`<ellipse cx="540" cy="1570" rx="380" ry="40" fill="#7fb4d8"/>`:'');
 o+=`<ellipse cx="${x}" cy="${fy}" rx="230" ry="24" fill="${K}" opacity=".3"/>`+OM[sc](t,x,fy+(mers?0:(1-p)*900),.98)+cade(sc,t,1080,1920,80);
 if(sc=='bucurie')conf.forEach(([vx,vy,r,c,z])=>{const b=a+.1,X=540+vx*(1-Math.exp(-1.6*b))*.75,Y=950+vy*b*.9+620*b*b;o+=`<rect x="${-z/2}" y="${-z/3}" width="${z}" height="${z*.62}" rx="3" fill="${c}" transform="translate(${X} ${Y}) rotate(${r*60+b*300}) scale(1 ${Math.cos(r+b*9)})"/>`});
 const k=i?.5+.5*back(L(a,0,.22)):1;
 o+=G(540,330,k,0,T(0,0,130,e.cap,'#fff',K,28))+G(540,480,i?back(L(a,.1,.34)):1,0,tag(0,0,128,e.eticheta,e.culoare,960));
 if(are(e))o+=G(sc=='umbrela'?400:540,700,k,0,ic(e.vreme,-150,0,1,t,{st:K,sw:9})+T(130,62,190,gr(e.max),'#fff',K,28));
 const ult=/mâine/i.test(AZI.bara)?i==0:i==E.length-1;return o+`<rect y="1660" width="1080" height="260" fill="${K}"/>`+T(540,1740,ult?potr(AZI.bara,62,960,'800 B'):62,ult?AZI.bara:'Vâlcea azi','#ffd23f',K,0)+T(540,1802,44,'valceaclar.ro','#fff',K,0)}

let AZI;
window.pune=a=>{AZI=a};
window.plan=()=>AZI.fel=='om'?{durata:AZI.om.length*2.3+.5,clipe:Q(),scene:AZI.om.map(e=>e.scena)}:{durata:3.8+(AZI.tinta-1)*.75+2.4,clipe:rupt(),scene:[]};
window.deseneaza=(still,t)=>{const h=still?1350:1920,e=document.getElementById('s');e.setAttribute('height',h);e.setAttribute('viewBox',`0 0 1080 ${h}`);e.innerHTML=(AZI.fel=='om'?om:calendar)(still,t)};
