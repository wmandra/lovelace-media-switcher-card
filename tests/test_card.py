"""Browser tests for media-switcher-card (stubbed hass and a stub native media-control card).

Run: python3 tests/test_card.py   (needs `pip install playwright` and
`playwright install chromium`). Prints "ALL PASS" or "FAILURES".
"""
import asyncio
import json
import sys
from pathlib import Path

from playwright.async_api import async_playwright

import struct
import zlib


def bands(colors, n=20):
    """An n x n PNG made of vertical bands: colors is [(rgb, columns), ...]."""
    row = b"".join(bytes(c) * k for c, k in colors)
    raw = b"".join(b"\x00" + row for _ in range(n))
    def chunk(k, d):
        c = struct.pack(">I", len(d)) + k + d
        return c + struct.pack(">I", zlib.crc32(k + d) & 0xFFFFFFFF)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def solid(r, g, b, n=16, right=None, at=0.5):
    """An n x n PNG in one colour; with `right`, the columns from `at` on have that colour."""
    k = int(n * at)
    row = bytes([r, g, b]) * k + bytes(right or (r, g, b)) * (n - k)
    raw = b"".join(b"\x00" + row for _ in range(n))
    def chunk(k, d):
        c = struct.pack(">I", len(d)) + k + d
        return c + struct.pack(">I", zlib.crc32(k + d) & 0xFFFFFFFF)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


JS = (Path(__file__).resolve().parent.parent / "lovelace-media-switcher-card.js").read_text()

# The stub stands in for Home Assistant's hui-media-control-card: the same class
# names and attributes the card's CSS and layout code rely on.
SETUP = """
class FakeMedia extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: 'open' });
    this.shadowRoot.innerHTML = `<style>
        :host{display:block}ha-card{display:block;background:#123;box-shadow:0 0 4px #000;border:1px solid #fff;height:100%}
        .background{display:flex;position:absolute;inset:0}
        .player{position:relative;height:140px;padding:16px;box-sizing:border-box;color:red}
        .top-info{display:flex;justify-content:space-between}
        .controls{display:flex;justify-content:space-between;margin-top:30px}.start,.end{display:flex}.start{flex:1}.end{width:48px}
        ha-icon-button{display:inline-block;width:40px;height:40px;color:red}
      </style>
      <ha-card><div class="background"></div><div class="player">
        <div class="top-info"><div class="icon-name">Name</div><div><ha-icon-button class="more-info"></ha-icon-button></div></div>
        <div class="controls"><div class="start">
          <ha-icon-button action="turn_on"></ha-icon-button><ha-icon-button action="turn_off"></ha-icon-button>
          <ha-icon-button action="media_pause"></ha-icon-button><ha-icon-button action="media_next_track"></ha-icon-button>
        </div><div class="end"><ha-icon-button class="browse-media"></ha-icon-button></div></div>
      </div></ha-card>`;
  }
  setConfig(c) { this.cfg = c; window.__cfgs.push(c); }
  set hass(h) { this._h = h; this.updateComplete = Promise.resolve(); }
}
customElements.define('hui-media-control-card', FakeMedia);
class HaCardStub extends HTMLElement {
  constructor() { super(); this.attachShadow({ mode: 'open' }).innerHTML = '<style>:host{display:block;background:rgb(34,34,34);box-shadow:0 0 3px rgb(0,0,0);border:1px solid rgb(68,68,68);backdrop-filter:blur(4px)}</style><slot></slot>'; }
}
customElements.define('ha-card', HaCardStub);
window.__cfgs = [];
window.__created = 0;
window.loadCardHelpers = async () => ({ createCardElement: (cfg) => { window.__created++; const e = document.createElement('hui-media-control-card'); e.setConfig(cfg); return e; } });
"""

EVALUATE = """async()=>{
  const tick=(ms=40)=>new Promise(r=>setTimeout(r,ms));
  const FEAT={VOLUME_SET:4,TURN_ON:128,TURN_OFF:256,VOLUME_STEP:1024,SELECT_SOURCE:2048};
  const calls=[];
  const S=(s,a={})=>({state:String(s),attributes:a});
  const base=(over={})=>({
    'media_player.appletv':S('off',{supported_features:FEAT.TURN_ON|FEAT.TURN_OFF|FEAT.VOLUME_STEP|FEAT.SELECT_SOURCE,source_list:['Plex','Netflix','TV'],source:'Plex',entity_picture:'/api/media_player_proxy/appletv?token=1'}),
    'media_player.spotify':S('playing',{supported_features:FEAT.VOLUME_SET,source:'Kitchen',volume_level:0.5,entity_picture:'/api/media_player_proxy/spotify?token=2'}),
    'media_player.alexa':S('idle',{supported_features:FEAT.TURN_ON|FEAT.TURN_OFF,entity_picture:'/api/media_player_proxy/alexa'}),
    'sensor.mode':S('movie'),
    ...over});
  const hassOf=(states)=>({states,hassUrl:(p)=>'http://ha.test'+p,callService:(d,s,data)=>calls.push([d,s,data])});
  const wrap=document.createElement('div');wrap.style.cssText='width:420px;position:relative';document.body.appendChild(wrap);
  const q=(x,s)=>[...x.shadowRoot.querySelectorAll(s)];
  const mk=(cfg,states=base())=>{const x=document.createElement('media-switcher-card');wrap.appendChild(x);x.setConfig(cfg);x.hass=hassOf(states);return x};
  const upd=(x,over)=>{x.hass=hassOf(base(over))};
  const err=(cfg)=>{try{document.createElement('media-switcher-card').setConfig(cfg);return 'no error'}catch(e){return e.message}};
  const inner=(x)=>x._inner;
  const icss=(x)=>inner(x).shadowRoot.querySelector('style[data-media-switcher]').textContent;
  const cs=(el,p)=>getComputedStyle(el)[p];
  const out={};

  // ---- rules: first match wins, fallback, defaults
  const living={players:[
    {entity:'media_player.appletv',when:{state_not:'off'}},
    {entity:'media_player.spotify',when:{attribute:'source',state:['Living Room Group']}},
    {entity:'media_player.alexa'}]};
  const ent=(x)=>inner(x)&&inner(x).cfg&&inner(x).cfg.entity;
  let a=mk(living,base({'media_player.appletv':S('playing',{})}));
  await tick();
  out.pick_appletv=ent(a);
  upd(a,{'media_player.appletv':S('off',{}),'media_player.spotify':S('playing',{source:'Living Room Group'})});await tick();
  out.pick_spotify=ent(a);
  upd(a,{});await tick();
  out.pick_alexa=ent(a);
  out.created_once=[window.__created,wrap.querySelectorAll('media-switcher-card').length];
  out.inner_config=inner(a).cfg;
  upd(a,{'media_player.appletv':S('playing',{})});await tick();
  out.back_to_appletv=ent(a);
  out.same_instance=window.__created;

  // rules: AND list, other entity, string list, missing entity
  const and=mk({players:[{entity:'media_player.appletv',when:[{entity:'sensor.mode',state:'movie'},{state_not:'playing'}]},{entity:'media_player.alexa'}]});await tick();
  out.and_match=ent(and);
  upd(and,{'sensor.mode':S('music')});await tick();
  out.and_fail=ent(and);
  const missing=mk({players:[{entity:'media_player.appletv',when:{entity:'sensor.nope',state:'on'}},{entity:'media_player.alexa'}]});await tick();
  out.missing_state=ent(missing);
  const missing_not=mk({players:[{entity:'media_player.appletv',when:{entity:'sensor.nope',state_not:'on'}},{entity:'media_player.alexa'}]});await tick();
  out.missing_state_not=ent(missing_not);
  const num=mk({players:[{entity:'media_player.appletv',when:{attribute:'volume_level',state:[0.5]}},{entity:'media_player.alexa'}]},base({'media_player.appletv':S('on',{volume_level:0.5})}));await tick();
  out.number_state=ent(num);
  const none=mk({players:[{entity:'media_player.appletv',when:{state:'playing'}}]});await tick();
  out.none_match=[none.style.display,ent(none)];
  upd(none,{'media_player.appletv':S('playing',{})});await tick();
  out.none_then_match=[none.style.display,ent(none)];
  const named=mk({players:[{entity:'media_player.alexa',name:'Kitchen'}]});await tick();
  out.name_cfg=inner(named).cfg;

  // ---- native card is restyled
  const cr=mk({players:[{entity:'media_player.appletv'}]});await tick();
  const ir=inner(cr).shadowRoot;
  out.native_bg_hidden=cs(ir.querySelector('.background'),'display');
  out.native_card_plain=[cs(ir.querySelector('ha-card'),'backgroundColor'),cs(ir.querySelector('ha-card'),'boxShadow'),cs(ir.querySelector('ha-card'),'borderTopStyle')];
  out.native_power_hidden=[cs(ir.querySelector('[action=turn_on]'),'display'),cs(ir.querySelector('[action=turn_off]'),'display'),cs(ir.querySelector('[action=media_pause]'),'display')];
  out.native_more_hidden=cs(ir.querySelector('.more-info'),'display');
  out.native_browse_shown=cs(ir.querySelector('.browse-media'),'display');
  out.native_text_color=cs(ir.querySelector('.player'),'color');
  const nb=mk({players:[{entity:'media_player.appletv',browse:false}]});await tick();
  out.browse_false=cs(inner(nb).shadowRoot.querySelector('.browse-media'),'display');
  out.style_survives_rerender=(()=>{inner(cr).shadowRoot.querySelector('.player').remove();return !!inner(cr).shadowRoot.querySelector('style[data-media-switcher]')})();

  // ---- artwork
  const art=(x)=>({cls:x.shadowRoot.querySelector('.art').className,bg:x.shadowRoot.querySelector('.img').style.backgroundImage});
  const ar=mk({players:[{entity:'media_player.spotify',artwork:'cover'}]});await tick();
  const ad=mk({players:[{entity:'media_player.spotify'}]});await tick();
  out.art_default=art(ad);
  const af=mk({players:[{entity:'media_player.spotify',artwork:'full_cover'}]});await tick();
  out.art_full=art(af).cls;
  const am=mk({players:[{entity:'media_player.spotify',artwork:'material'}]});await tick();
  out.art_material=art(am).cls;
  const an=mk({players:[{entity:'media_player.spotify',artwork:'none'}]});await tick();
  out.art_none=art(an).cls;
  const ao=mk({players:[{entity:'media_player.appletv',artwork:'cover'}]});await tick();
  out.art_off=art(ao).cls;
  const ap=mk({players:[{entity:'media_player.appletv'}]},base({'media_player.appletv':S('playing',{entity_picture_local:'/local/a.jpg',entity_picture:'/remote.jpg'})}));await tick();
  out.art_local_wins=art(ap).bg;
  const ag=mk({players:[{entity:'media_player.alexa',artwork:'cover'}]},base({'media_player.alexa':S('idle',{})}));await tick();
  out.art_no_picture=art(ag).cls;
  const img=(x)=>x.shadowRoot.querySelector('.img');
  out.art_material_mask=(()=>{const m=cs(img(am),'maskImage')||cs(img(am),'webkitMaskImage');return /linear-gradient/.test(m)})();
  out.art_material_square=(()=>{const r=img(am).getBoundingClientRect();return Math.abs(r.width-r.height)<2&&r.width>0})();
  out.art_cover_fills=(()=>{const c=ar.shadowRoot.querySelector('ha-card');const r=img(ar).getBoundingClientRect();return [Math.round(r.width)===c.clientWidth,Math.round(r.height)===c.clientHeight,cs(img(ar),'maskImage')]})();
  out.art_cover_height=(()=>{const c=ar.shadowRoot.querySelector('ha-card');return [c.classList.contains('fit'),c.clientHeight<400]})();
  out.art_full_cover=(()=>{const c=af.shadowRoot.querySelector('ha-card');const r=img(af).getBoundingClientRect();return [c.classList.contains('fit'),Math.abs(c.clientWidth-c.clientHeight)<=1,Math.round(r.width)===c.clientWidth,Math.round(r.height)===c.clientHeight]})();
  out.art_full_cover_height_set=(()=>{const x=mk({height:'200px',players:[{entity:'media_player.spotify',artwork:'full_cover'}]});return x.shadowRoot.querySelector('ha-card')})();await tick();
  out.art_full_cover_height_set=[out.art_full_cover_height_set.classList.contains('fit'),Math.round(out.art_full_cover_height_set.getBoundingClientRect().height)];
  out.art_full_cover_off=(()=>{const x=mk({players:[{entity:'media_player.appletv',artwork:'full_cover'}]});return x.shadowRoot.querySelector('ha-card')})();await tick();
  out.art_full_cover_off=out.art_full_cover_off.classList.contains('fit');
  out.art_not_clickable=cs(ar.shadowRoot.querySelector('.art'),'pointerEvents');
  out.art_scrim=(()=>{const c=getComputedStyle(img(ar),'::after');return [c.content,/gradient/.test(c.backgroundImage),c.opacity,/to top/.test(c.backgroundImage)]})();
  out.art_scrim_all=[af,am].map(x=>getComputedStyle(img(x),'::after').content);
  ar.style.setProperty('--media-switcher-card-scrim','rgb(1, 2, 3)');
  out.art_scrim_var=getComputedStyle(img(ar),'::after').backgroundColor;
  const asx=mk({players:[{entity:'media_player.spotify',artwork:'cover',scrim:0.8}]});await tick();
  out.art_scrim_option=getComputedStyle(img(asx),'::after').opacity;
  const asd=mk({defaults:{scrim:0.5},players:[{entity:'media_player.spotify'},{entity:'media_player.alexa',scrim:0}]});await tick();
  out.art_scrim_defaults=asd.shadowRoot.querySelector('.art').style.getPropertyValue('--msc-scrim');
  // material colour and text
  const matCard=(pic)=>{const x=mk({players:[{entity:'media_player.spotify',artwork:'material'}]},base({'media_player.spotify':S('playing',{supported_features:FEAT.VOLUME_SET,entity_picture:pic})}));return x};
  const mr=matCard('/art/red.png');await tick(300);
  const mw=matCard('/art/white.png');await tick(300);
  const mc=(x)=>{const c=x.shadowRoot.querySelector('ha-card');return [c.style.backgroundColor,c.style.getPropertyValue('--primary-text-color'),cs(x.shadowRoot.querySelector('.ib'),'color')]};
  out.material_red=mc(mr);
  out.material_secondary=mr.shadowRoot.querySelector('ha-card').style.getPropertyValue('--secondary-text-color');
  out.material_white=mc(mw);
  const me=matCard('/art/edge.png');await tick(300);
  const mg=matCard('/art/grey.png');await tick(300);
  out.material_edge=mc(me)[0];
  out.material_grey=mc(mg)[0];
  const mh=matCard('/art/whitish.png');await tick(300);
  const mm=matCard('/art/mid.png');await tick(300);
  out.material_whitish=mc(mh)[0];
  out.material_mid=mc(mm);
  const ms=matCard('/art/shades.png');await tick(300);
  out.material_shades=mc(ms);
  const mb=matCard('/art/missing.png');await tick(300);
  out.material_plain=mc(mb);
  mw.style.setProperty('--primary-text-color','rgb(1, 2, 3)');
  out.material_menu_text=[cs(mw.shadowRoot.querySelector('.menu'),'color'),mw.shadowRoot.querySelector('ha-card').style.getPropertyValue('--primary-text-color')];
  out.menu_vars=(()=>{const m=mw.shadowRoot.querySelector('.menu');const before=[cs(m,'backgroundColor'),cs(m,'borderTopLeftRadius')];mw.style.setProperty('--media-switcher-card-menu-background','rgb(9, 8, 7)');mw.style.setProperty('--media-switcher-card-menu-radius','6px');const after=[cs(m,'backgroundColor'),cs(m,'borderTopLeftRadius')];mw.style.removeProperty('--media-switcher-card-menu-background');mw.style.removeProperty('--media-switcher-card-menu-radius');return [before,after]})();
  const mt=mk({transparent:true,players:[{entity:'media_player.spotify',artwork:'material'}]},base({'media_player.spotify':S('playing',{entity_picture:'/art/red.png'})}));await tick(300);
  out.material_transparent=[mt.shadowRoot.querySelector('ha-card').style.getPropertyValue('--primary-text-color'),cs(mt.shadowRoot.querySelector('ha-card'),'backgroundColor')];
  const mo=matCard('/art/red.png');await tick(300);
  upd(mo,{'media_player.spotify':S('off',{supported_features:FEAT.VOLUME_SET,entity_picture:'/art/red.png'})});await tick();
  out.material_off_clears=mo.shadowRoot.querySelector('ha-card').style.getPropertyValue('--primary-text-color');

  // ---- switcher
  let sxEvent=0;
  const sxCfg={switcher:true,players:[{entity:'media_player.appletv',when:{state_not:'off'},name:'TV'},{entity:'media_player.spotify',when:{state:'playing'}},{entity:'media_player.alexa'}]};
  const sxMain=mk(sxCfg);await tick();
  sxMain.addEventListener('hass-more-info',()=>sxEvent++);
  const mn=(x)=>x.shadowRoot.querySelector('.menu');
  const items=(x)=>[...mn(x).querySelectorAll('.mi')].map(b=>b.textContent);
  const entOf=(x)=>inner(x).cfg.entity;
  out.sw_button=(()=>{const b=sxMain.shadowRoot.querySelector('.more');return [b.hidden,b.dataset.act,b.firstElementChild.getAttribute('icon')]})();
  sxMain.shadowRoot.querySelector('.more').click();await tick();
  out.sw_menu=[mn(sxMain).hidden,items(sxMain),mn(sxMain).querySelector('.sel').dataset.player,sxEvent];
  mn(sxMain).querySelector('[data-player="2"]').click();await tick();
  out.sw_pick=[entOf(sxMain),mn(sxMain).hidden,sxMain.style.display];
  sxMain.shadowRoot.querySelector('.more').click();await tick();
  out.sw_auto_item=[items(sxMain),mn(sxMain).querySelector('.sel').dataset.player];
  mn(sxMain).querySelector('[data-player="auto"]').click();await tick();
  out.sw_auto=entOf(sxMain);
  sxMain.shadowRoot.querySelector('.more').click();await tick();
  out.sw_auto_gone=items(sxMain);
  upd(sxMain,{'media_player.alexa':S('playing',{})});await tick();
  out.sw_menu_survives=mn(sxMain).hidden;
  mn(sxMain).hidden=true;
  sxMain.shadowRoot.querySelector('.more').click();await tick();mn(sxMain).querySelector('[data-player="2"]').click();await tick();
  upd(sxMain,{'sensor.mode':S('tv')});await tick();
  out.sw_manual_holds=entOf(sxMain);
  upd(sxMain,{'media_player.appletv':S('playing',{})});await tick();
  out.sw_manual_cleared=entOf(sxMain);
  upd(sxMain,{});await tick();
  out.sw_manual_cleared_back=entOf(sxMain);
  sxMain.setConfig(sxCfg);sxMain.hass=hassOf(base());await tick();
  out.sw_reset=entOf(sxMain);
  // ---- swipe and dots
  const ptr=(el,type,x,y,o={})=>el.dispatchEvent(new PointerEvent(type,{bubbles:true,composed:true,cancelable:true,pointerId:1,pointerType:'touch',clientX:x,clientY:y,button:0,...o}));
  const drag=async(el,dx,dy=0,o={})=>{ptr(el,'pointerdown',200,100,o);ptr(el,'pointermove',200+dx/2,100+dy/2,o);ptr(el,'pointermove',200+dx,100+dy,o);ptr(el,'pointerup',200+dx,100+dy,o);await tick(260)};
  const swPl=[{entity:'media_player.appletv',name:'A'},{entity:'media_player.spotify',name:'B'},{entity:'media_player.alexa',name:'C'}];
  const swc=mk({swipe:true,players:swPl});await tick();
  const grab=(x)=>inner(x).shadowRoot.querySelector('.player');
  out.swipe_start=entOf(swc);
  await drag(grab(swc),-120);await tick(250);out.swipe_left_1=entOf(swc);
  await drag(grab(swc),-120);await tick();out.swipe_left_2=entOf(swc);
  await drag(grab(swc),-120);await tick();out.swipe_wraps_forward=entOf(swc);
  await drag(grab(swc),120);await tick();out.swipe_wraps_back=entOf(swc);
  await drag(grab(swc),120);await tick();out.swipe_right=entOf(swc);
  const swHold=entOf(swc);
  await drag(grab(swc),-20);await tick();out.swipe_too_short=[entOf(swc),swHold];
  await drag(grab(swc),-120,-150);await tick();out.swipe_vertical=[entOf(swc),swHold];
  await drag(grab(swc),-120,100);await tick();out.swipe_diagonal=[entOf(swc),swHold];
  await drag(inner(swc).shadowRoot.querySelector('ha-icon-button'),-120);await tick();out.swipe_from_button=[entOf(swc),swHold];
  await drag(swc.shadowRoot.querySelector('.more'),-120);await tick();out.swipe_from_card_button=[entOf(swc),swHold];
  await drag(grab(swc),-120,0,{pointerType:'mouse',button:2});await tick();out.swipe_right_mouse_button=[entOf(swc),swHold];
  await drag(grab(swc),-120,0,{pointerType:'mouse'});await tick();out.swipe_mouse_drag=entOf(swc);
  // the card follows the finger while it is down
  {const f=mk({swipe:true,players:swPl});await tick();const el=grab(f);const card=f.shadowRoot.querySelector('ha-card');
   ptr(el,'pointerdown',200,100);ptr(el,'pointermove',150,100);ptr(el,'pointermove',100,100);
   const op=card.style.opacity;
   const wr=f.shadowRoot.querySelector('.wrap');out.swipe_follows=[card.style.transform,op==='',entOf(f),wr.classList.contains('sliding')];
   ptr(el,'pointermove',60,100);const more=card.style.transform;
   ptr(el,'pointerup',60,100);await tick(30);
   const sliding=[card.getAnimations().length>0,entOf(f)];
   await tick(220);
   out.swipe_slides_in=(()=>{const an=card.getAnimations().filter(x=>!(x instanceof CSSTransition));const k=an.length?an[0].effect.getKeyframes()[0]:{};return [an.length,entOf(f),parseFloat(String(k.transform).replace('translateX(',''))>=Math.round(card.getBoundingClientRect().width),String(k.opacity),f.shadowRoot.querySelector('.wrap').classList.contains('sliding')]})();
   await tick(400);
   out.swipe_commit=[more,sliding,entOf(f),card.style.transform,card.style.opacity,getComputedStyle(card).opacity,card.getAnimations().filter(x=>!(x instanceof CSSTransition)).length,wr.classList.contains('sliding')];
   const g=mk({swipe:true,players:swPl});await tick();const gc=g.shadowRoot.querySelector('ha-card');
   ptr(grab(g),'pointerdown',200,100);ptr(grab(g),'pointermove',170,100);const short=gc.style.transform;ptr(grab(g),'pointerup',170,100);await tick(250);
   out.swipe_springs_back=[short,gc.style.transform,gc.style.opacity,entOf(g)];
   ptr(grab(g),'pointerdown',200,100);ptr(grab(g),'pointermove',120,100);const mid=gc.style.transform;ptr(grab(g),'pointercancel',120,100);await tick(250);
   out.swipe_cancel=[mid!=='',gc.style.transform,entOf(g)];
   ptr(inner(g).shadowRoot.querySelector('ha-icon-button'),'pointerdown',200,100);ptr(inner(g).shadowRoot.querySelector('ha-icon-button'),'pointermove',100,100);
   out.swipe_no_follow_on_button=gc.style.transform;ptr(inner(g).shadowRoot.querySelector('ha-icon-button'),'pointerup',100,100);
   ptr(grab(g),'pointerdown',200,100);ptr(grab(g),'pointermove',200,170);ptr(grab(g),'pointermove',140,175);
   out.swipe_no_follow_vertical=gc.style.transform;ptr(grab(g),'pointerup',140,175);await tick(250);
  }
  const swOff=mk({players:swPl});await tick();
  await drag(grab(swOff),-120);await tick();out.swipe_off_by_default=entOf(swOff);
  const swOne=mk({swipe:true,dots:true,players:[{entity:'media_player.spotify'}]});await tick();
  await drag(grab(swOne),-120);await tick();out.swipe_single=[entOf(swOne),swOne.shadowRoot.querySelector('.dots').hidden];
  out.swipe_touch_action=[cs(swc.shadowRoot.querySelector('ha-card'),'touchAction'),cs(swOff.shadowRoot.querySelector('ha-card'),'touchAction'),cs(swOne.shadowRoot.querySelector('ha-card'),'touchAction')];
  const swk=mk({swipe:true,switcher:true,players:swPl});await tick();
  await drag(grab(swk),-120);await tick();
  swk.shadowRoot.querySelector('.more').click();await tick();
  out.swipe_swallows_click=mn(swk).hidden;
  await tick(450);
  swk.shadowRoot.querySelector('.more').click();await tick();
  out.swipe_click_after=mn(swk).hidden;
  swk.shadowRoot.querySelector('.more').click();await tick();
  out.swipe_menu_open_ignored=(()=>{swk.shadowRoot.querySelector('.more').click();const before=entOf(swk);const m=mn(swk);const it=m.querySelector('.mi');ptr(it,'pointerdown',200,100);ptr(it,'pointermove',100,100);ptr(it,'pointerup',60,100);return [before,entOf(swk)]})();
  const swAuto=mk({swipe:true,players:[{entity:'media_player.appletv',when:{state_not:'off'}},{entity:'media_player.spotify',when:{state:'playing'}},{entity:'media_player.alexa'}]});await tick();
  await drag(grab(swAuto),-120);await tick();out.swipe_manual=entOf(swAuto);
  upd(swAuto,{'media_player.appletv':S('playing',{})});await tick();out.swipe_rule_takes_over=entOf(swAuto);
  const dt=mk({dots:true,height:'200px',margin:'0 0 20px',players:swPl});await tick();
  const dd=dt.shadowRoot.querySelector('.dots');const dc=dt.shadowRoot.querySelector('ha-card');
  out.dots_markup=[dd.hidden,dd.children.length,[...dd.children].map(d=>d.classList.contains('on'))];
  {const r=dc.getBoundingClientRect(),h=dt.getBoundingClientRect(),r2=dd.getBoundingClientRect();out.dots_below=[Math.round(r.height),Math.round(h.height),Math.round(r2.top-r.bottom),Math.round(r2.height)>0]}
  dd.children[2].click();await tick();
  dt.style.height='400px';await tick(50);
  out.dots_stretched=[Math.round(dd.getBoundingClientRect().top-dc.getBoundingClientRect().bottom),Math.round(dc.getBoundingClientRect().height)];
  dt.style.height='';
  out.dots_click=[entOf(dt),[...dd.children].map(d=>d.classList.contains('on')),Math.round(dc.getBoundingClientRect().height)];
  const dOff=mk({players:swPl});await tick();
  out.dots_off=[dOff.shadowRoot.querySelector('.dots').hidden];
  // ---- zones
  const ZF=4|8|128|256;
  const zst=(over={})=>base({
    'media_player.spotify':S('playing',{supported_features:FEAT.VOLUME_SET,source:'Everywhere',volume_level:0.5}),
    'media_player.kitchen_alexa':S('playing',{friendly_name:'Kitchen Speaker',supported_features:ZF,volume_level:0.4}),
    'media_player.bath_alexa':S('idle',{friendly_name:'Bathroom Speaker',supported_features:ZF,volume_level:0.2,is_volume_muted:true}),
    'media_player.den_alexa':S('off',{friendly_name:'Den Speaker',supported_features:4}),
    'media_player.group_alexa':S('playing',{friendly_name:'Everywhere group',supported_features:ZF,volume_level:1}),
    ...over});
  const zcfg=(z={},extra={})=>({players:[{entity:'media_player.spotify',zones:{when:{attribute:'source',state:'Everywhere'},filter:{include:[{entity_id:'media_player.*_alexa'}],exclude:[{entity_id:'media_player.group_*'}]},...z}}],...extra});
  const zupd=(x,over)=>{x.hass=hassOf(zst(over))};
  const zrows=(x)=>[...x.shadowRoot.querySelectorAll('.zr')];
  const zbox=(x)=>x.shadowRoot.querySelector('.zones');
  const regH=(states)=>({...hassOf(states),
    entities:{'media_player.kitchen_alexa':{entity_id:'media_player.kitchen_alexa',device_id:'d1'},'media_player.bath_alexa':{entity_id:'media_player.bath_alexa',device_id:'d2',name:'Echo'},'media_player.den_alexa':{entity_id:'media_player.den_alexa',area_id:'a3'}},
    devices:{d1:{name:'Kitchen Speaker',area_id:'a1'},d2:{name:'Bath Dot',name_by_user:'Bath Echo',area_id:'a2'}},
    areas:{a1:{name:'Kitchen',floor_id:'f1'},a2:{name:'Bathroom'},a3:{name:'Den'}},floors:{f1:{name:'Main'}}});
  const zNames=async(name)=>{const x=mk(zcfg({name}),zst());x.hass=regH(zst());await tick(150);return zrows(x).map(r=>r.querySelector('.zn').textContent)};
  out.zones_name_default=await zNames(undefined);
  out.zones_name_area=await zNames([{type:'area'}]);
  out.zones_name_composed=await zNames([{type:'floor'},{type:'area'},{type:'entity'}]);
  out.zones_name_sorted=await (async()=>{const ov=zst({'media_player.kitchen_alexa':S('playing',{friendly_name:'A Kitchen',supported_features:ZF}),'media_player.bath_alexa':S('idle',{friendly_name:'B Bath',supported_features:ZF}),'media_player.den_alexa':S('off',{friendly_name:'C Den',supported_features:ZF})});const x=mk(zcfg({name:[{type:'area'}]}),ov);x.hass=regH(ov);await tick(150);return zrows(x).map(r=>r.querySelector('.zn').textContent)})();
  out.zones_name_device=await zNames({type:'device'});
  out.zones_name_text=await zNames([{type:'text',text:'Zone'},{type:'area'}]);
  out.zones_name_errors=[err({players:[{entity:'media_player.spotify',zones:{entities:['media_player.a'],name:'area'}}]}),err({players:[{entity:'media_player.spotify',zones:{entities:['media_player.a'],name:[{type:'text'}]}}]}),err({players:[{entity:'media_player.spotify',zones:{entities:['media_player.a'],name:[]}}]})];
  const zk=mk(zcfg(),zst());await tick(150);
  out.zones_rows=[zbox(zk).hidden,zrows(zk).map(r=>r.dataset.zone),zrows(zk).map(r=>r.querySelector('.zn').textContent)];
  out.zones_row_content=zrows(zk).map(r=>[r.querySelector('.zs').textContent,r.querySelector('.zv').value,r.querySelector('.zv').disabled,r.querySelector('.zv').hidden,r.querySelector('.zm').hidden,r.querySelector('.zm').firstElementChild.getAttribute('icon'),r.querySelector('.zp').hidden]);
  calls.length=0;
  {const r=zrows(zk)[2];const v=r.querySelector('.zv');v.value='65';v.dispatchEvent(new Event('input',{bubbles:true}));zupd(zk,{'media_player.spotify':S('playing',{supported_features:FEAT.VOLUME_SET,source:'Everywhere'})});await tick();
   out.zones_drag_holds=[r.querySelector('.zv').value,calls.length];
   v.dispatchEvent(new Event('change',{bubbles:true}));out.zones_set=[calls.at(-1)[1],calls.at(-1)[2]]}
  zrows(zk)[2].querySelector('.zm').click();out.zones_mute=[calls.at(-1)[1],calls.at(-1)[2]];
  zrows(zk)[0].querySelector('.zm').click();out.zones_unmute=[calls.at(-1)[1],calls.at(-1)[2]];
  zrows(zk)[2].querySelector('.zp').click();out.zones_power_off=[calls.at(-1)[1],calls.at(-1)[2]];
  out.zones_power_on_for_off_player=(()=>{const x=mk(zcfg({entities:['media_player.den_alexa'],filter:undefined,mute:true}),zst({'media_player.den_alexa':S('off',{friendly_name:'Den Speaker',supported_features:ZF})}));return x})();
  {const x=out.zones_power_on_for_off_player;await tick(150);zrows(x)[0].querySelector('.zp').click();out.zones_power_on_for_off_player=[calls.at(-1)[1],calls.at(-1)[2]]}
  {const keep=zrows(zk)[2].querySelector('.zv');zupd(zk,{'media_player.spotify':S('playing',{supported_features:FEAT.VOLUME_SET,source:'Everywhere'}),'media_player.kitchen_alexa':S('playing',{friendly_name:'Kitchen Speaker',supported_features:ZF,volume_level:0.9})});await tick();
   out.zones_update_in_place=[zrows(zk)[2].querySelector('.zv')===keep,keep.value]}
  zupd(zk,{'media_player.spotify':S('playing',{supported_features:FEAT.VOLUME_SET,source:'Everywhere'}),'media_player.attic_alexa':S('idle',{friendly_name:'Attic Speaker',supported_features:ZF,volume_level:0.1})});await tick();
  out.zones_new_match=zrows(zk).map(r=>r.dataset.zone);
  zupd(zk,{'media_player.spotify':S('playing',{supported_features:FEAT.VOLUME_SET,source:'Kitchen'})});await tick(500);
  out.zones_hide_when_source_changes=[zbox(zk).hidden,zrows(zk).length];
  const zn=mk(zcfg({when:undefined,filter:undefined,entities:['media_player.kitchen_alexa','media_player.bath_alexa'],mute:false,power:false}),zst());await tick(150);
  out.zones_explicit=[zrows(zn).map(r=>r.dataset.zone),zrows(zn).map(r=>[r.querySelector('.zm').hidden,r.querySelector('.zp').hidden])];
  const zo=mk({players:[{entity:'media_player.spotify',zones:{entities:['media_player.kitchen_alexa','media_player.kitchen_alexa'],filter:{include:['media_player.*_alexa']}}},{entity:'media_player.alexa'}]},zst());await tick(150);
  out.zones_dedupe_order=zrows(zo).map(r=>r.dataset.zone);
  {const x=mk({switcher:true,players:[{entity:'media_player.spotify',zones:{entities:['media_player.kitchen_alexa']}},{entity:'media_player.alexa'}]},zst());await tick(150);
   const before=zbox(x).hidden;x.shadowRoot.querySelector('.more').click();await tick();mn(x).querySelector('[data-player="1"]').click();await tick(500);
   out.zones_per_player=[before,zbox(x).hidden]}
  // layout
  const zlay=async(cfg)=>{const x=mk(cfg,zst());await tick(200);const c=x.shadowRoot.querySelector('ha-card');const i=x.shadowRoot.querySelector('.inner');return {x,card:Math.round(c.getBoundingClientRect().height),inner:Math.round(i.getBoundingClientRect().height),rows:Math.round(zbox(x).getBoundingClientRect().height),mt:Math.round(parseFloat(getComputedStyle(x).marginTop)),top:Math.round(c.getBoundingClientRect().top),art:getComputedStyle(x.shadowRoot.querySelector('.art')).bottom}};
  const lNone=await zlay({players:[{entity:'media_player.spotify'}]});
  const lAuto=await zlay(zcfg());
  out.zones_grows=[lAuto.card-lNone.card===lAuto.rows,lAuto.inner===lNone.inner,lAuto.rows>100,lAuto.art===lAuto.rows+'px'];
  const lFix0=await zlay(zcfg({},{height:300}));
  const bw=lNone.card-lNone.inner;out.zones_fixed_no_margin=[lFix0.card,lFix0.inner===300-lFix0.rows-bw,lFix0.mt];
  const lFixM=await zlay(zcfg({},{height:300,margin:'20px 0 0'}));
  out.zones_fixed_small_margin=[lFixM.card-300,lFixM.mt,lFixM.inner===300-bw,lFixM.card+lFixM.mt,lFixM.rows];
  const lFixBig=await zlay(zcfg({},{height:300,margin:'400px 0 0'}));
  out.zones_fixed_big_margin=[lFixBig.card-300===lFixBig.rows,lFixBig.mt===400-lFixBig.rows,lFixBig.inner===300-bw,lFixBig.card+lFixBig.mt];
  const lFixNeg=await zlay(zcfg({},{height:300,margin:'-10px 0 0'}));
  out.zones_fixed_negative_margin=[lFixNeg.card,lFixNeg.mt];
  {const x=lFixM.x;zupd(x,{'media_player.spotify':S('playing',{supported_features:FEAT.VOLUME_SET,source:'Kitchen'})});await tick(500);
   out.zones_margin_restored=[Math.round(x.shadowRoot.querySelector('ha-card').getBoundingClientRect().height),Math.round(parseFloat(getComputedStyle(x).marginTop)),x.style.marginTop]}
  out.zones_swipe_ignores_slider=await (async()=>{const x=mk({...zcfg(),swipe:true,players:[{entity:'media_player.spotify',zones:zcfg().players[0].zones},{entity:'media_player.alexa'}]},zst());await tick(150);const before=entOf(x);await drag(zrows(x)[0].querySelector('.zv'),-120);await tick();return [before,entOf(x)]})();
  out.zones_errors=[err({players:[{entity:'media_player.spotify',zones:5}]}),err({players:[{entity:'media_player.spotify',zones:{}}]}),err({players:[{entity:'media_player.spotify',zones:{entities:['light.x']}}]}),err({players:[{entity:'media_player.spotify',zones:{filter:{include:['media_player.*_alexa'],exclude:[5]}}}]}),err({players:[{entity:'media_player.spotify',zones:{entities:['media_player.a'],mute:'yes'}}]}),err({players:[{entity:'media_player.spotify',zones:{entities:['media_player.a'],when:{entity:'sensor.x'}}}]}),err({players:[{entity:'media_player.spotify',zones:{filter:{include:'media_player.*_alexa'}}}]})];
  // height limits: at most half the card for the split, the margin on top of that, then the rows scroll
  {const zw=(x)=>x.shadowRoot.querySelector('.zw');
   const lim=async(cfg)=>{const l=await zlay(cfg);const w=zw(l.x);return {...l,zh:Math.round(zbox(l.x).getBoundingClientRect().height),scroll:w.scrollHeight>w.clientHeight+1,w}};
   const big=await lim(zcfg({},{height:600}));
   out.zones_nocap=[big.card,big.zh===big.rows,big.scroll,big.zh>150];
   const cap=await lim(zcfg({},{height:300}));
   out.zones_cap_half=[cap.card,cap.zh,cap.scroll,cap.mt,cap.rows>cap.zh||cap.scroll];
   cap.w.scrollTop=30;out.zones_scrolls=[cap.w.scrollTop>0,cs(cap.w,'overflowY')];
   const capM=await lim(zcfg({},{height:200,margin:'10px 0 0'}));
   out.zones_cap_margin=[capM.card,capM.zh,capM.scroll,capM.mt,capM.card+capM.mt,capM.inner===200-bw];
   const capS=await lim(zcfg({},{height:300,margin:'20px 0 0'}));
   out.zones_margin_scrolls=[capS.card,capS.zh,capS.scroll,capS.mt,capS.inner===300-bw];
   const fitM=await lim(zcfg({},{height:300,margin:'200px 0 0'}));
   out.zones_margin_helps_fit=[fitM.scroll,fitM.zh===lAuto.rows,fitM.card,fitM.inner===300-bw];
   const rv=mk(zcfg(),zst());rv.style.setProperty('--media-switcher-card-zone-height','64px');await tick(150);
   out.zones_row_height=[Math.round(zrows(rv)[0].getBoundingClientRect().height),Math.round(zrows(mk(zcfg(),zst()))[0]?.getBoundingClientRect().height||0)];
   await tick(150);
  }
  // a player with no rule below the default is only reachable through the switcher or a swipe
  {const bp=[{entity:'media_player.appletv',when:{state_not:'off'},name:'TV'},{entity:'media_player.spotify',when:{state:'playing'}},{entity:'media_player.alexa',name:'Default'},{entity:'media_player.extra',name:'Spotify only'}];
   const st=base({'media_player.spotify':S('paused',{}),'media_player.extra':S('idle',{})});
   const bx=mk({switcher:true,swipe:true,players:bp},st);await tick();
   const seq=[entOf(bx)];
   await drag(grab(bx),-120);await tick();seq.push(entOf(bx));
   await drag(grab(bx),-120);await tick();seq.push(entOf(bx));
   bx.shadowRoot.querySelector('.more').hidden;
   upd(bx,{'media_player.spotify':S('paused',{}),'media_player.extra':S('playing',{})});await tick();seq.push(entOf(bx));
   out.bottom_player=[seq];
   const bm=mk({switcher:true,players:bp},st);await tick();bm.shadowRoot.querySelector('.more').click();await tick();
   out.bottom_player_menu=[items(bm)];
   upd(bm,{'media_player.spotify':S('playing',{}),'media_player.extra':S('playing',{})});await tick();out.bottom_player_never_auto=entOf(bm);
  }
  // animation
  {const dz=(extra={})=>zcfg({duration:400,...extra});
   const x=mk(dz(),zst({'media_player.spotify':S('playing',{supported_features:FEAT.VOLUME_SET,source:'Kitchen'})}));await tick(100);
   const card=()=>Math.round(x.shadowRoot.querySelector('ha-card').getBoundingClientRect().height);
   const h0=card();
   zupd(x,{});await tick(100);
   const mid=[zbox(x).hidden,zbox(x).classList.contains('closed'),Math.round(zbox(x).getBoundingClientRect().height),card()];
   await tick(700);
   const full=[Math.round(zbox(x).getBoundingClientRect().height),card()];
   out.zones_anim_in=[mid[0],mid[1],mid[2]>0&&mid[2]<full[0],mid[3]>h0&&mid[3]<full[1],full[1]-h0===full[0]];
   zupd(x,{'media_player.spotify':S('playing',{supported_features:FEAT.VOLUME_SET,source:'Kitchen'})});await tick(100);
   const out1=[zbox(x).hidden,zbox(x).classList.contains('closed'),Math.round(zbox(x).getBoundingClientRect().height)<full[0],card()<full[1]];
   await tick(700);
   out.zones_anim_out=[out1,zbox(x).hidden,card()===h0,zbox(x).querySelectorAll('.zr').length];
   const z0=mk(zcfg({duration:0}),zst());await tick(100);
   zupd(z0,{'media_player.spotify':S('playing',{supported_features:FEAT.VOLUME_SET,source:'Kitchen'})});await tick(30);
   out.zones_anim_zero=zbox(z0).hidden;
   const zv=mk(zcfg(),zst());await tick(100);
   zv.style.setProperty('--media-switcher-card-zones-duration','123ms');
   const zo2=mk(zcfg({duration:250}),zst());await tick(100);
   {const m=mk(zcfg({duration:600},{height:300,margin:'100px 0 0'}),zst({'media_player.spotify':S('playing',{supported_features:FEAT.VOLUME_SET,source:'Kitchen'})}));await tick(100);
   zupd(m,{});await tick(120);
   const c=m.shadowRoot.querySelector('ha-card').getBoundingClientRect().height,mt=parseFloat(getComputedStyle(m).marginTop),vis=zbox(m).getBoundingClientRect().height,nat=m.shadowRoot.querySelector('.zin').getBoundingClientRect().height;
   out.zones_anim_margin=[vis<nat-5,Math.abs((c-300)-vis)<2,Math.abs(c+mt-400)<2]}
  out.zones_anim_speed=[cs(zbox(zv),'transitionDuration').split(',')[0],cs(zbox(zo2),'transitionDuration').split(',')[0],cs(zbox(mk(zcfg(),zst())),'transitionDuration').split(',')[0]];
   out.zones_anim_errors=[err({players:[{entity:'media_player.spotify',zones:{entities:['media_player.a'],duration:-1}}]}),err({players:[{entity:'media_player.spotify',zones:{entities:['media_player.a'],duration:'slow'}}]})];
  }
  // background: the picture's colours paint the speaker rows for cover and full_cover
  {const zpic=(art,extra={},z={entities:['media_player.kitchen_alexa']})=>mk({...extra,players:[{entity:'media_player.spotify',artwork:art,zones:z}]},zst({'media_player.spotify':S('playing',{supported_features:FEAT.VOLUME_SET,entity_picture:'/art/red.png'})}));
   const zcol=(x)=>[zbox(x).style.backgroundColor,zbox(x).style.getPropertyValue('--primary-text-color'),x.shadowRoot.querySelector('ha-card').style.backgroundColor];
   const c1=zpic('cover');await tick(400);out.zones_bg_cover=zcol(c1);
   const c2=zpic('full_cover');await tick(400);out.zones_bg_full=zcol(c2);
   const c3=zpic('material');await tick(400);out.zones_bg_material=zcol(c3);
   const c4=zpic('none');await tick(400);out.zones_bg_none=zcol(c4);
   const c5=zpic('cover',{transparent:true});await tick(400);out.zones_bg_transparent=zcol(c5);
   const c6=zpic('cover',{},null);await tick(100);out.zones_bg_no_zones=zcol(c6);
   const c7=zpic('cover');await tick(400);zupd(c7,{'media_player.spotify':S('playing',{supported_features:FEAT.VOLUME_SET,entity_picture:'/art/red.png'})});
   c7.setConfig({players:[{entity:'media_player.spotify',artwork:'none',zones:{entities:['media_player.kitchen_alexa']}}]});c7.hass=hassOf(zst({'media_player.spotify':S('playing',{supported_features:FEAT.VOLUME_SET,entity_picture:'/art/red.png'})}));await tick(400);out.zones_bg_cleared=zcol(c7);
  }
  calls.length=0;
  // ---- conditional swipe and the switch button
  const btn=(x)=>{const b=x.shadowRoot.querySelector('.more');return [b.hidden,b.dataset.act]};
  const cOn=mk({swipe:'(min-width: 1px)',players:swPl});await tick();
  await drag(grab(cOn),-120);await tick();out.cswipe_on=entOf(cOn);
  const cOff=mk({swipe:'(max-width: 1px)',players:swPl});await tick();
  await drag(grab(cOff),-120);await tick();out.cswipe_off=[entOf(cOff),cs(cOff.shadowRoot.querySelector('ha-card'),'touchAction')];
  out.sw_btn_swipe_true=btn(mk({switcher:true,swipe:true,players:swPl}));
  out.sw_btn_swipe_false=btn(mk({switcher:true,players:swPl}));
  out.sw_btn_swipe_matches=btn(mk({switcher:true,swipe:'(min-width: 1px)',players:swPl}));
  out.sw_btn_swipe_no_match=btn(mk({switcher:true,swipe:'(max-width: 1px)',players:swPl}));
  out.sw_btn_single_player=btn(mk({switcher:true,swipe:true,players:[swPl[0]]}));
  out.sw_btn_more_info_kept=btn(mk({swipe:true,players:swPl}));
  {const real=window.matchMedia;let flag=false;let ls=[];
   window.matchMedia=(q)=>q==='(test-query)'?{get matches(){return flag},addEventListener:(t,f)=>ls.push(f),removeEventListener:(t,f)=>{ls=ls.filter(x=>x!==f)}}:real.call(window,q);
   const dy=mk({switcher:true,swipe:'(test-query)',players:swPl});await tick();
   const a=btn(dy);dy.shadowRoot.querySelector('.more').click();await tick();const opened=!mn(dy).hidden;
   flag=true;ls.forEach(f=>f());await tick();
   const b=btn(dy);const closed=mn(dy).hidden;const ta=cs(dy.shadowRoot.querySelector('ha-card'),'touchAction');
   await drag(grab(dy),-120);await tick();const moved=entOf(dy);
   flag=false;ls.forEach(f=>f());await tick();
   const c=btn(dy);const ta2=cs(dy.shadowRoot.querySelector('ha-card'),'touchAction');
   out.cswipe_live=[a,opened,b,closed,ta,moved,c,ta2];
   out.cswipe_listeners=[ls.length];
   dy.remove();out.cswipe_unwatched=[ls.length];
   wrap.appendChild(dy);out.cswipe_rewatched=[ls.length];
   dy.setConfig({players:swPl});out.cswipe_unwatched_on_config=[ls.length];
   window.matchMedia=real}
  // swipe direction, and conditions that change it
  {const f1=mk({swipe:true,swipe_direction:'left',players:swPl});await tick();
   await drag(grab(f1),120);out.dir_left_blocks_right=entOf(f1);
   const el=grab(f1);ptr(el,'pointerdown',200,100);ptr(el,'pointermove',260,100);ptr(el,'pointermove',320,100);const blockedFollow=f1.shadowRoot.querySelector('ha-card').style.transform;ptr(el,'pointerup',320,100);await tick(260);
   out.dir_blocked_no_follow=[blockedFollow,entOf(f1)];
   await drag(grab(f1),-120);out.dir_left_allows_left=entOf(f1);
   const f2=mk({swipe:true,swipe_direction:'right',players:swPl});await tick();
   await drag(grab(f2),-120);const noLeft=entOf(f2);await drag(grab(f2),120);out.dir_right=[noLeft,entOf(f2)];
   const f3=mk({swipe:true,players:swPl});await tick();await drag(grab(f3),120);const r=entOf(f3);await drag(grab(f3),-120);out.dir_both_default=[r,entOf(f3)];
   out.dir_bad=[err({swipe_direction:'up',players:swPl}),err({conditions:[{condition:'screen',max_width:767,options:{swipe_direction:'x'}}],players:swPl})];f1.remove();f2.remove();f3.remove()}
  {const real=window.matchMedia;const flags={'(max-width: 767px)':true,'(min-width: 768px)':false,'(test-query)':false};let ls=[];
   window.matchMedia=(q)=>q in flags?{get matches(){return flags[q]},addEventListener:(t,f)=>ls.push(f),removeEventListener:(t,f)=>{ls=ls.filter(x=>x!==f)}}:real.call(window,q);
   const cfg={swipe:true,players:swPl,conditions:[{condition:'screen',max_width:767,options:{swipe_direction:'both'}},{condition:'screen',min_width:768,options:{swipe_direction:'right'}}]};
   const c=mk(cfg);await tick();
   await drag(grab(c),-120);const phoneLeft=entOf(c);
   flags['(max-width: 767px)']=false;flags['(min-width: 768px)']=true;ls.forEach(f=>f());await tick();
   await drag(grab(c),-120);const wideLeft=entOf(c);await drag(grab(c),120);const wideRight=entOf(c);
   out.cond_direction=[phoneLeft,wideLeft,wideRight];
   out.cond_listeners=ls.length;
   out.cond_listeners_card=ls.length;
   {const n0=ls.length;const q=mk({players:swPl,conditions:[{condition:'screen',min_width:768,options:{swipe:'(test-query)'}}]});await tick();out.cond_listeners_option=ls.length-n0;q.remove()}
   const off=mk({swipe:true,players:swPl,conditions:[{condition:'screen',min_width:768,options:{swipe:false}}]});await tick();
   await drag(grab(off),-120);out.cond_swipe_off=entOf(off);
   const on=mk({players:swPl,conditions:[{condition:'screen',min_width:768,options:{swipe:true}}]});await tick();
   await drag(grab(on),-120);out.cond_swipe_on=entOf(on);
   const later=mk({swipe:true,swipe_direction:'left',players:swPl,conditions:[{condition:'screen',min_width:768,options:{swipe_direction:'right'}},{condition:'screen',min_width:768,options:{swipe_direction:'both'}}]});await tick();
   await drag(grab(later),-120);const l1=entOf(later);await drag(grab(later),120);out.cond_later_wins=[l1,entOf(later)];
   const mq=mk({swipe:true,players:swPl,conditions:[{condition:'screen',media_query:'(min-width: 768px)',max_width:'900px',options:{swipe_direction:'left'}}]});
   out.cond_query=mq._config.conditions[0].query;
   c.remove();off.remove();on.remove();later.remove();mq.remove();out.cond_unwatched=ls.length;
   out.cond_bad=[err({conditions:{},players:swPl}),err({conditions:[{condition:'state',options:{swipe:true}}],players:swPl}),err({conditions:[{condition:'screen',options:{swipe:true}}],players:swPl}),err({conditions:[{condition:'screen',max_width:'x',options:{swipe:true}}],players:swPl}),err({conditions:[{condition:'screen',max_width:5}],players:swPl}),err({conditions:[{condition:'screen',max_width:5,options:{width:5}}],players:swPl}),err({conditions:[{condition:'screen',max_width:5,options:{swipe:3}}],players:swPl})];
   window.matchMedia=real}
  out.swipe_bad=[err({swipe:3,players:swPl}),err({swipe:'',players:swPl}),err({swipe:'(pointer: coarse)',players:swPl})];
  const sx2=mk({switcher:true,players:[{entity:'media_player.appletv',more_info:false},{entity:'media_player.alexa'}]},base({'media_player.appletv':S('playing',{supported_features:FEAT.SELECT_SOURCE,source_list:['Plex','TV'],source:'Plex'})}));await tick();
  out.sw_ignores_more_info=sx2.shadowRoot.querySelector('.more').hidden;
  sx2.shadowRoot.querySelector('.src').click();await tick();
  const srcItems=items(sx2);
  sx2.shadowRoot.querySelector('.more').click();await tick();
  out.sw_kinds=[srcItems,items(sx2),mn(sx2).hidden];
  sx2.shadowRoot.querySelector('.more').click();await tick();
  out.sw_toggle=mn(sx2).hidden;
  const sx3=mk({players:[{entity:'media_player.appletv'},{entity:'media_player.alexa'}]});await tick();
  out.sw_off=(()=>{const b=sx3.shadowRoot.querySelector('.more');return [b.hidden,b.dataset.act,b.firstElementChild.getAttribute('icon')]})();
  const sxn=mk({switcher:true,players:[{entity:'media_player.spotify',name:'Kitchen'}]},base({'media_player.spotify':S('playing',{friendly_name:'Spot'})}));await tick();
  sxn.shadowRoot.querySelector('.more').click();await tick();
  out.sw_label_order=items(sxn);
  const sxf=mk({switcher:true,players:[{entity:'media_player.spotify'}]},base({'media_player.spotify':S('playing',{friendly_name:'Spot'})}));await tick();
  sxf.shadowRoot.querySelector('.more').click();await tick();
  out.sw_label_friendly=items(sxf);

  // margin
  const mgBox=document.createElement('div');mgBox.style.cssText='width:400px';wrap.appendChild(mgBox);
  const mgMk=(m)=>{const x=document.createElement('media-switcher-card');mgBox.appendChild(x);x.setConfig({margin:m,players:[{entity:'media_player.spotify'}]});x.hass=hassOf(base());return x};
  const mg0=mgMk(undefined);const mg1=mgMk('0 -16px 0 0');const mg2=mgMk(8);const mg3=mgMk('4 8');await tick();
  out.margin_values=[cs(mg0,'marginRight'),cs(mg1,'marginRight'),cs(mg1,'marginTop'),cs(mg2,'marginLeft'),cs(mg3,'marginTop')+'/'+cs(mg3,'marginLeft')];
  out.margin_bleed=[Math.round(mg1.getBoundingClientRect().width)-Math.round(mg0.getBoundingClientRect().width)];
  mgBox.remove();

  // the menu is not clipped by a short card
  const sxClip=mk({height:'100px',switcher:true,players:[{entity:'media_player.appletv',name:'A'},{entity:'media_player.spotify',name:'B'},{entity:'media_player.alexa',name:'C'}]});await tick();
  sxClip.style.position='fixed';sxClip.style.top='20px';sxClip.style.left='8px';sxClip.style.width='300px';
  sxClip.shadowRoot.querySelector('.more').click();await tick();
  out.menu_unclipped=(()=>{const m=mn(sxClip);const c=sxClip.shadowRoot.querySelector('ha-card').getBoundingClientRect();const r=m.getBoundingClientRect();
    m.querySelector('.mi').dispatchEvent(new PointerEvent('pointerdown',{bubbles:true,composed:true}));
    return [m.parentNode===sxClip.shadowRoot,r.bottom>c.bottom+20,r.height>0,m.hidden]})();

  // ---- power
  const pw=(x)=>x.shadowRoot.querySelector('.pwr');
  const p1=mk({players:[{entity:'media_player.appletv'}]});await tick();
  out.power_shown=[pw(p1).hidden,pw(p1).disabled];
  pw(p1).click();
  upd(p1,{'media_player.appletv':S('playing',{supported_features:FEAT.TURN_ON|FEAT.TURN_OFF})});await tick();
  pw(p1).click();
  out.power_calls=calls.splice(0).map(c=>c.slice(0,2).join('.')+':'+c[2].entity_id);
  const p2=mk({players:[{entity:'media_player.appletv',power:false}]});await tick();
  out.power_false=pw(p2).hidden;
  const p3=mk({players:[{entity:'media_player.spotify'}]});await tick();
  out.power_unsupported=pw(p3).hidden;
  const p4=mk({players:[{entity:'media_player.appletv'}],defaults:{power:false}});await tick();
  out.power_default_false=pw(p4).hidden;
  const p5=mk({players:[{entity:'media_player.appletv',power:true}],defaults:{power:false}});await tick();
  out.power_player_beats_default=pw(p5).hidden;
  upd(p1,{'media_player.appletv':S('unavailable',{supported_features:FEAT.TURN_ON|FEAT.TURN_OFF})});await tick();
  out.power_unavailable_disabled=pw(p1).disabled;

  // ---- menu height: visible rows
  const many=Array.from({length:12},(_,i)=>'Source '+(i+1));
  const vr=mk({players:[{entity:'media_player.appletv'}]},base({'media_player.appletv':S('on',{supported_features:FEAT.SELECT_SOURCE,source_list:many,source:'Source 1'})}));await tick();
  vr.shadowRoot.querySelector('.src').click();await tick();
  const vrm=vr.shadowRoot.querySelector('.menu');
  out.rows_default=[Math.round(vrm.clientHeight-8),Math.round(vrm.querySelector('.mi').getBoundingClientRect().height),vrm.scrollHeight>vrm.clientHeight];
  vr.shadowRoot.querySelector('.src').click();
  vr.style.setProperty('--media-switcher-card-menu-visible-rows','3');vr.shadowRoot.querySelector('.src').click();await tick();
  out.rows_three=Math.round(vrm.clientHeight-8);
  vr.shadowRoot.querySelector('.src').click();
  vr.style.setProperty('--media-switcher-card-menu-visible-rows','4.5');vr.shadowRoot.querySelector('.src').click();await tick();
  out.rows_fraction=Math.round(vrm.clientHeight-8);
  vr.shadowRoot.querySelector('.src').click();
  vr.style.removeProperty('--media-switcher-card-menu-visible-rows');
  const vrs=mk({players:[{entity:'media_player.appletv'}]},base({'media_player.appletv':S('on',{supported_features:FEAT.SELECT_SOURCE,source_list:['A','B'],source:'A'})}));await tick();
  vrs.shadowRoot.querySelector('.src').click();await tick();
  out.rows_short_list=Math.round(vrs.shadowRoot.querySelector('.menu').clientHeight-8);
  vrs.shadowRoot.querySelector('.src').click();
  // placement: below by default, above only near the bottom edge
  vr.style.position='fixed';vr.style.top='20px';vr.style.left='8px';vr.style.width='300px';
  const hr=vr.getBoundingClientRect();
  vr.shadowRoot.querySelector('.src').click();await tick();
  out.menu_opens_down=(()=>{const r=vrm.getBoundingClientRect();return [r.top>=hr.top+50,r.bottom<=innerHeight]})();
  vr.shadowRoot.querySelector('.src').click();
  const vb=mk({players:[{entity:'media_player.appletv'}]},base({'media_player.appletv':S('on',{supported_features:FEAT.SELECT_SOURCE,source_list:many,source:'Source 1'})}));await tick();
  vb.style.position='fixed';vb.style.left='8px';vb.style.width='300px';vb.style.top=(innerHeight-120)+'px';
  vb.shadowRoot.querySelector('.src').click();await tick();
  out.menu_opens_up_near_bottom=(()=>{const r=vb.shadowRoot.querySelector('.menu').getBoundingClientRect();const h=vb.getBoundingClientRect();return [r.bottom<=h.top+9,r.top>=0,r.height>90]})();
  vb.shadowRoot.querySelector('.src').click();vb.remove();

  // ---- source picker
  const sp=mk({players:[{entity:'media_player.appletv'}]});await tick();
  const srcBtn=sp.shadowRoot.querySelector('.src');const menu=()=>sp.shadowRoot.querySelector('.menu');
  out.source_shown=[srcBtn.hidden,menu().hidden];
  srcBtn.click();
  out.menu_open=[menu().hidden,[...menu().querySelectorAll('.mi')].map(x=>x.textContent),[...menu().querySelectorAll('.mi.sel')].map(x=>x.textContent)];
  menu().querySelectorAll('.mi')[1].click();
  out.source_call=calls.splice(0);
  out.menu_closed_after_pick=menu().hidden;
  srcBtn.click();
  document.body.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true,composed:true}));
  out.menu_closes_outside=menu().hidden;
  srcBtn.click();
  sp.shadowRoot.querySelector('.menu .mi').dispatchEvent(new PointerEvent('pointerdown',{bubbles:true,composed:true}));
  out.menu_stays_inside=menu().hidden;
  sp.shadowRoot.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}));
  out.menu_escape=menu().hidden;
  const sf=mk({players:[{entity:'media_player.appletv',source:false}]});await tick();
  out.source_false=sf.shadowRoot.querySelector('.src').hidden;
  const sn=mk({players:[{entity:'media_player.alexa'}]});await tick();
  out.source_unsupported=sn.shadowRoot.querySelector('.src').hidden;
  const se=mk({players:[{entity:'media_player.appletv'}]},base({'media_player.appletv':S('on',{supported_features:FEAT.SELECT_SOURCE,source_list:[]})}));await tick();
  out.source_empty_list=se.shadowRoot.querySelector('.src').hidden;
  const sx=mk({players:[{entity:'media_player.appletv'}]},base({'media_player.appletv':S('on',{supported_features:FEAT.SELECT_SOURCE,source_list:['<b>x</b>','A"B'],source:'A"B'})}));await tick();
  sx.shadowRoot.querySelector('.src').click();
  out.menu_escaped=[...sx.shadowRoot.querySelectorAll('.mi')].map(x=>x.textContent);
  sx.shadowRoot.querySelectorAll('.mi')[1].click();
  out.menu_escaped_call=calls.splice(0)[0][2].source;

  // ---- volume
  const on={'media_player.appletv':S('playing',{supported_features:FEAT.TURN_ON|FEAT.TURN_OFF|FEAT.VOLUME_STEP|FEAT.SELECT_SOURCE,source_list:['A']})};
  const vs=mk({players:[{entity:'media_player.appletv'}]},base(on));await tick(80);
  const vol=()=>vs.shadowRoot.querySelector('.vol');
  out.vol_shown=vol().hidden;
  vol().querySelector('[data-act=vol-up]').click();vol().querySelector('[data-act=vol-down]').click();
  out.vol_step_calls=calls.splice(0).map(c=>c[1]);
  const vset=mk({players:[{entity:'media_player.spotify'}]});await tick(80);
  vset.shadowRoot.querySelector('[data-act=vol-up]').click();vset.shadowRoot.querySelector('[data-act=vol-down]').click();
  const sc=calls.splice(0);
  out.vol_set_calls=sc.map(c=>[c[1],c[2].volume_level]);
  const vmax=mk({players:[{entity:'media_player.spotify'}]},base({'media_player.spotify':S('playing',{supported_features:FEAT.VOLUME_SET,volume_level:0.98})}));await tick(80);
  vmax.shadowRoot.querySelector('[data-act=vol-up]').click();
  out.vol_clamped=calls.splice(0)[0][2].volume_level;
  const voff=mk({players:[{entity:'media_player.appletv'}]});await tick(80);
  out.vol_off=voff.shadowRoot.querySelector('.vol').hidden;
  const vf=mk({players:[{entity:'media_player.appletv',volume:false}]},base(on));await tick(80);
  out.vol_false=vf.shadowRoot.querySelector('.vol').hidden;
  const vn=mk({players:[{entity:'media_player.alexa'}]});await tick(80);
  out.vol_unsupported=vn.shadowRoot.querySelector('.vol').hidden;
  out.vol_position=(()=>{
    const start=inner(vs).shadowRoot.querySelector('.controls .start').getBoundingClientRect();
    const card=vs.shadowRoot.querySelector('ha-card').getBoundingClientRect();
    const v=vol().getBoundingClientRect();
    const kids=[...inner(vs).shadowRoot.querySelectorAll('.controls .start > *')].filter(e=>e.getClientRects().length);
    const last=kids[kids.length-1].getBoundingClientRect();
    const end=inner(vs).shadowRoot.querySelector('.controls .end').getBoundingClientRect();
    return [v.left>=last.right-1, Math.abs((v.top+v.height/2)-(start.top+start.height/2))<=2, v.left<=last.right+8, v.right<=end.left+1, kids.length];
  })();
  const fb=mk({players:[{entity:'media_player.appletv'}]},base(on));await tick(80);
  inner(fb).shadowRoot.querySelector('.controls .start').remove();
  fb._placeVolume();
  out.vol_bottom_fallback=[fb.shadowRoot.querySelector('.vol').style.bottom,fb.shadowRoot.querySelector('.vol').style.right];

  // ---- more-info
  const mi=mk({players:[{entity:'media_player.alexa'}]});await tick();
  let moreEvent=null;wrap.addEventListener('hass-more-info',e=>{moreEvent=e.detail});
  out.more_shown=mi.shadowRoot.querySelector('.more').hidden;
  mi.shadowRoot.querySelector('.more').click();
  out.more_event=moreEvent;
  const mf=mk({players:[{entity:'media_player.alexa',more_info:false}]});await tick();
  out.more_false=mf.shadowRoot.querySelector('.more').hidden;

  // ---- per-player options swap when the active player changes
  const sw=mk({players:[
    {entity:'media_player.appletv',when:{state_not:'off'},artwork:'cover'},
    {entity:'media_player.alexa',power:false,artwork:'none'}]},base({'media_player.appletv':S('playing',{supported_features:FEAT.TURN_ON|FEAT.TURN_OFF|FEAT.VOLUME_STEP|FEAT.SELECT_SOURCE,source_list:['A'],entity_picture:'/p'})}));await tick(80);
  const snap=()=>({art:sw.shadowRoot.querySelector('.art').className,power:sw.shadowRoot.querySelector('.pwr').hidden,src:sw.shadowRoot.querySelector('.src').hidden,vol:sw.shadowRoot.querySelector('.vol').hidden,ent:ent(sw)});
  out.swap_a=snap();
  upd(sw,{});await tick(80);
  out.swap_b=snap();
  upd(sw,{'media_player.appletv':S('playing',{supported_features:FEAT.TURN_ON|FEAT.TURN_OFF|FEAT.VOLUME_STEP|FEAT.SELECT_SOURCE,source_list:['A'],entity_picture:'/p'})});await tick(80);
  out.swap_c=snap();
  out.menu_closed_on_switch=(()=>{sw.shadowRoot.querySelector('.src').click();const open=!sw.shadowRoot.querySelector('.menu').hidden;upd(sw,{});return [open,sw.shadowRoot.querySelector('.menu').hidden]})();

  // ---- switching between two players that both have sources: menu closes, per-player CSS follows
  const two=mk({players:[{entity:'media_player.appletv',when:{state_not:'off'}},{entity:'media_player.b',browse:false}]},base({'media_player.appletv':S('playing',{supported_features:FEAT.SELECT_SOURCE,source_list:['A']}),'media_player.b':S('playing',{supported_features:FEAT.SELECT_SOURCE,source_list:['X','Y'],source:'X'})}));await tick(80);
  two.shadowRoot.querySelector('.src').click();
  const open2=!two.shadowRoot.querySelector('.menu').hidden;
  const browseA=cs(inner(two).shadowRoot.querySelector('.browse-media'),'display');
  upd(two,{'media_player.appletv':S('off',{}),'media_player.b':S('playing',{supported_features:FEAT.SELECT_SOURCE,source_list:['X','Y'],source:'X'})});await tick(80);
  out.switch_keeps_sources=[open2,two.shadowRoot.querySelector('.menu').hidden,browseA,cs(inner(two).shadowRoot.querySelector('.browse-media'),'display'),!two.shadowRoot.querySelector('.src').hidden];

  // ---- card options
  const tr=mk({transparent:true,players:[{entity:'media_player.alexa'}]});
  const trc=getComputedStyle(tr.shadowRoot.querySelector('ha-card'));
  out.transparent=[trc.backgroundColor,trc.boxShadow,trc.borderTopStyle,trc.backdropFilter];
  const nt=mk({players:[{entity:'media_player.alexa'}]});
  const ntc=getComputedStyle(nt.shadowRoot.querySelector('ha-card'));
  out.not_transparent=[nt.shadowRoot.querySelector('ha-card').getAttribute('style'),ntc.backgroundColor,ntc.boxShadow!=='none',ntc.borderTopStyle,ntc.backdropFilter!=='none'];
  out.ha_card_is_plain=nt.shadowRoot.innerHTML.includes('<ha-card>');
  const wh=mk({width:300,height:'120px',players:[{entity:'media_player.alexa'}]});await tick();
  const whr=wh.shadowRoot.querySelector('ha-card').getBoundingClientRect();
  out.wh=[whr.width,whr.height,cs(wh.shadowRoot.querySelector('ha-card'),'overflow')];
  out.wh_inner_fills=[Math.round(inner(wh).getBoundingClientRect().height),wh.shadowRoot.querySelector('ha-card').clientHeight];
  const nh=mk({players:[{entity:'media_player.alexa'}]});await tick();
  out.no_height_auto=nh.shadowRoot.querySelector('ha-card').style.height==='';


  // ---- visual editor
  const mkEd=(cfg)=>{const ed=document.createElement('media-switcher-card-editor');document.body.appendChild(ed);const got=[];ed.addEventListener('config-changed',v=>got.push(v.detail.config));ed.hass={};ed.setConfig(cfg);
    const o={ed,got,card:ed.querySelector('ha-form.card'),defaults:ed.querySelector('ha-form.defaults'),pf:()=>ed.querySelector('.list ha-form.pform'),zf:()=>ed.querySelector('.list ha-form.zform'),rules:()=>[...ed.querySelectorAll('.list .rule')],rf:(r)=>ed.querySelectorAll('.list .rule ha-form')[r],tabs:()=>[...ed.querySelectorAll('.tabs .tab:not(.add)')],tab:(i)=>ed.querySelectorAll('.tabs .tab:not(.add)')[i],btn:(c)=>ed.querySelector('.toolbar .'+c),sel:()=>ed.querySelector('.tabs .tab.active')&&[...ed.querySelectorAll('.tabs .tab:not(.add)')].indexOf(ed.querySelector('.tabs .tab.active')),ents:()=>got.at(-1).players.map(p=>p.entity)};
    return o};
  const chg=(form,value)=>form.dispatchEvent(new CustomEvent('value-changed',{detail:{value}}));
  const names=(schema)=>schema.flatMap(s=>s.schema?names(s.schema):[s.name]);
  const groups=(schema)=>schema.filter(s=>s.type==='expandable').map(s=>[s.name,s.title,s.flatten===true,names(s.schema)]);
  const base2={type:'custom:media-switcher-card',defaults:{artwork:'cover'},players:[{entity:'media_player.a',when:{state_not:'off'},power:false,artwork:'material'},{entity:'media_player.b',when:[{attribute:'source',state:['X','Y']},{entity:'sensor.z',state:'on'}]},{entity:'media_player.c'}]};
  out.ed_structure=(()=>{const m=mkEd(base2);return [groups(m.card.schema),m.card.schema.filter(s=>s.type!=='expandable').length,names(m.defaults.schema),m.tabs().length,names(m.pf().schema),groups(m.pf().schema).map(g=>g[0]),m.rules().length,names(m.rf(0).schema),names(m.zf().schema),!!m.ed.querySelector('.defpanel')]})();
  out.ed_form_data=(()=>{const m=mkEd(base2);const d0=m.pf().data;m.tab(2).click();const p2=m.pf().data.power;m.tab(1).click();return [d0,p2,m.defaults.data.artwork,m.rf(0).data,m.card.data]})();
  out.ed_tabs=(()=>{const m=mkEd(base2);const a=[m.tabs().map(b=>b.textContent),m.sel()];m.tab(2).click();return [a,m.sel(),m.pf().data.entity,m.rules().length,m.got.length]})();
  out.ed_more_info_form=(()=>{const m=mkEd({players:[{entity:'media_player.a',more_info:false},{entity:'media_player.b',more_info:true},{entity:'media_player.c'}]});return [0,1,2].map(i=>{m.tab(i).click();return m.pf().data.more_info})})();
  out.ed_selects=(()=>{const m=mkEd(base2);const o=(s,n)=>{const f=s.flatMap(function fl(x){return x.schema?x.schema.flatMap(fl):[x]}).find(x=>x.name===n);return f.selector.select.options.map(x=>x.value)};return [o(m.pf().schema,'power'),o(m.pf().schema,'more_info'),o(m.pf().schema,'artwork')]})();
  out.ed_entity_selectors=(()=>{const m=mkEd(base2);m.tab(1).click();const f=(s,n)=>s.flatMap(function fl(x){return x.schema?x.schema.flatMap(fl):[x]}).find(x=>x.name===n);return [f(m.pf().schema,'entity').selector.entity.domain,f(m.pf().schema,'entity').required,f(m.rf(0).schema,'state').selector.text.multiple,!!f(m.rf(0).schema,'entity').required,f(m.zf().schema,'entities').selector.entity]})();
  out.ed_labels=(()=>{const m=mkEd(base2);return [m.pf().computeLabel({name:'more_info'}),m.rf(0).computeLabel({name:'state_not'}),m.pf().computeLabel({name:'artwork'}),m.zf().computeLabel({name:'entities'}),m.card.computeHelper({name:'width'}),m.card.computeHelper({name:'transparent'}),m.zf().computeHelper({name:'filter'})]})();
  out.ed_player_change=(()=>{const m=mkEd(base2);chg(m.pf(),{...m.pf().data,artwork:'none',power:'auto',name:'Living'});const c=m.got.at(-1);return [c.players[0],c.players[1].entity,c.players.length,c.defaults,c.type]})();
  out.ed_change_on_second_tab=(()=>{const m=mkEd(base2);m.tab(2).click();chg(m.pf(),{...m.pf().data,name:'Third'});const c=m.got.at(-1);return [c.players.map(p=>p.name),m.sel()]})();
  out.ed_same_rules_tabs=(()=>{const m=mkEd({players:[{entity:'media_player.a'},{entity:'media_player.b'}]});m.tab(1).click();chg(m.pf(),{...m.pf().data,name:'B'});return m.got.at(-1).players.map(p=>p.name)})();
  out.zones_editor_keeps=(()=>{const cfg={type:'custom:media-switcher-card',players:[{entity:'media_player.a',zones:{entities:['media_player.b']}}]};const m=mkEd(cfg);chg(m.pf(),{...m.pf().data,name:'X'});return m.got.at(-1).players[0].zones})();
  out.ed_zones_form=(()=>{const cfg={type:'custom:media-switcher-card',players:[{entity:'media_player.a',zones:{entities:['media_player.b'],mute:true,filter:{include:[{entity_id:'media_player.*_alexa'}]},name:[{type:'area'}],duration:300,when:{attribute:'source',state:'Everywhere'}}}]};const m=mkEd(cfg);return [m.zf().data,err(cfg)]})();
  out.ed_zones_change=(()=>{const m=mkEd({players:[{entity:'media_player.a',name:'n'}]});chg(m.zf(),{entities:['media_player.b'],mute:true,duration:0,filter:'',name:[]});const a=m.got.at(-1).players[0];chg(m.zf(),{});return [a,m.got.at(-1).players[0],err(m.got.at(-2))]})();
  out.ed_true_kept=(()=>{const m=mkEd({players:[{entity:'media_player.a',power:true,volume:'auto'}]});chg(m.pf(),{...m.pf().data,name:'N'});return m.got.at(-1).players[0]})();
  out.ed_hide_show_default=(()=>{const m=mkEd({players:[{entity:'media_player.a',more_info:false,browse:false,power:'auto'}]});chg(m.pf(),{...m.pf().data,more_info:'show',browse:'default',source:'hide',volume:'auto'});return m.got.at(-1).players[0]})();
  out.ed_unknown_kept=(()=>{const m=mkEd({players:[{entity:'media_player.a',foo:'bar',when:{state:'on'}}]});chg(m.pf(),{...m.pf().data,name:'N'});return m.got.at(-1).players[0]})();
  out.ed_empty_dropped=(()=>{const m=mkEd({players:[{entity:'media_player.a',name:'x'}]});chg(m.pf(),{...m.pf().data,name:''});return m.got.at(-1).players[0]})();
  out.ed_defaults_change=(()=>{const m=mkEd({players:[{entity:'media_player.a'}]});chg(m.defaults,{...m.defaults.data,power:'hide',artwork:'none'});const a=m.got.at(-1);chg(m.defaults,{artwork:'default',power:'default',source:'default',volume:'default',browse:'default',more_info:'default'});return [a.defaults,m.got.at(-1)]})();
  out.ed_card_change=(()=>{const m=mkEd(base2);chg(m.card,{type:'custom:media-switcher-card',transparent:true,width:'',height:200});const c=m.got.at(-1);return [c.transparent,c.height,'width' in c,c.players.length,c.defaults]})();
  out.ed_add_player=(()=>{const m=mkEd(base2);m.ed.querySelector('.tab.add').click();return [m.got.at(-1).players.at(-1),m.tabs().length,m.got.at(-1).players.length,m.sel()]})();
  out.ed_add_to_empty=(()=>{const m=mkEd({type:'custom:media-switcher-card'});const e=m.ed.querySelector('.empty').hidden;m.ed.querySelector('.tab.add').click();return [m.got.at(-1).players,m.tabs().length,e,m.ed.querySelector('.empty').hidden]})();
  out.ed_remove_player=(()=>{const m=mkEd(base2);m.tab(1).click();m.btn('delete').click();return [m.ents(),m.tabs().length,m.sel(),m.pf().data.entity]})();
  out.ed_remove_last=(()=>{const m=mkEd(base2);m.tab(2).click();m.btn('delete').click();return [m.ents(),m.sel()]})();
  out.ed_remove_only=(()=>{const m=mkEd({players:[{entity:'media_player.a'}]});m.btn('delete').click();return [m.got.at(-1).players,m.tabs().length,m.ed.querySelector('.empty').hidden,m.ed.querySelector('.toolbar').hidden]})();
  out.ed_move=(()=>{const m=mkEd(base2);m.btn('next').click();const a=m.ents();const s1=[m.sel(),m.pf().data.entity];m.btn('next').click();const b=m.ents();m.btn('prev').click();return [a,s1,b,m.ents(),m.sel()]})();
  out.ed_move_disabled=(()=>{const m=mkEd(base2);const a=[m.btn('prev').disabled,m.btn('next').disabled];m.tab(2).click();return [...a,m.btn('prev').disabled,m.btn('next').disabled]})();
  out.ed_copy=(()=>{const m=mkEd(base2);m.btn('copy').click();const c=m.got.at(-1).players;return [c.length,c[1],c[0]!==c[1],m.sel()]})();
  out.ed_add_rule=(()=>{const m=mkEd({players:[{entity:'media_player.a'}]});m.pf().parentNode.querySelector('.add-rule').click();const a=m.got.at(-1).players[0];m.ed.querySelector('.add-rule').click();const b=m.got.at(-1).players[0];return [a,b,m.rules().length]})();
  out.ed_remove_rule=(()=>{const m=mkEd(base2);m.tab(1).click();m.rules()[0].querySelector('.rm-rule').click();const a=m.got.at(-1).players[1];m.rules()[0].querySelector('.rm-rule').click();const b=m.got.at(-1).players[1];return [a,b,m.rules().length]})();
  out.ed_rule_change=(()=>{const m=mkEd(base2);m.tab(1).click();chg(m.rf(0),{attribute:'source',state:['X'],state_not:[]});const a=m.got.at(-1).players[1].when;chg(m.rf(1),{entity:'sensor.q',state:['on','off']});return [a,m.got.at(-1).players[1].when]})();
  out.ed_single_rule_stays_object=(()=>{const m=mkEd(base2);chg(m.rf(0),{state_not:['off','idle']});return m.got.at(-1).players[0].when})();
  out.ed_hass=(()=>{const m=mkEd(base2);m.ed.hass={x:1};const all=[...m.ed.querySelectorAll('ha-form')];return [all.length,all.every(f=>f.hass&&f.hass.x===1)]})();
  out.ed_keeps_forms=(()=>{const m=mkEd(base2);const before=m.pf();const z=m.zf();m.ed.setConfig({...base2,players:[{...base2.players[0],name:'x'},...base2.players.slice(1)]});return [m.pf()===before,m.zf()===z,m.pf().data.name]})();
  out.ed_rebuilds_on_rule_count=(()=>{const m=mkEd(base2);m.ed.setConfig({...base2,players:[{...base2.players[0],when:[{state_not:'off'},{state:'on'}]},...base2.players.slice(1)]});return m.rules().length})();
  out.ed_string_players=(()=>{const m=mkEd({players:['media_player.a','media_player.b']});m.tab(1).click();return [m.tabs().length,m.pf().data.entity]})();
  out.ed_stub=(()=>{const m=mkEd(undefined);return [m.tabs().length,m.card.data,!!m.pf()]})();
  out.ed_swipe_dir=(()=>{const m=mkEd({swipe:true,players:[{entity:'media_player.a'}]});const d0=m.card.data.swipe_direction;chg(m.card,{...m.card.data,swipe_direction:'left'});const a=m.got.at(-1).swipe_direction;chg(m.card,{...m.card.data,swipe_direction:'both'});return [d0,a,'swipe_direction' in m.got.at(-1),m.card.computeHelper({name:'swipe_direction'}),m.card.computeLabel({name:'swipe_direction'})]})();
  out.ed_conds=(()=>{const cfg={type:'custom:media-switcher-card',swipe:true,conditions:[{condition:'screen',max_width:767,options:{swipe_direction:'both'}},{condition:'screen',min_width:null,media_query:'(pointer: coarse)',options:{swipe:'(pointer: coarse)',swipe_direction:'right'}}],players:[{entity:'media_player.a'}]};
   const m=mkEd(cfg);const cf=(i)=>m.ed.querySelectorAll('.condlist .condbox ha-form')[i];const out={};
   out.n=m.ed.querySelectorAll('.condlist .condbox').length;out.d0=cf(0).data;out.d1=cf(1).data;out.fields=names(cf(0).schema);
   chg(cf(0),{...cf(0).data,swipe_direction:'right',swipe:'true',max_width:'600'});out.e0=m.got.at(-1).conditions[0];
   chg(cf(1),{...cf(1).data,max_width:'900px'});out.e1=m.got.at(-1).conditions[1];
   m.ed.setConfig(m.got.at(-1));chg(cf(0),{...cf(0).data,swipe:'default'});out.e2=m.got.at(-1).conditions[0];
   chg(m.card,{...m.card.data,dots:true});out.keptByCard=m.got.at(-1).conditions.length;
   chg(m.pf(),{...m.pf().data,name:'X'});out.keptByPlayer=m.got.at(-1).conditions.length;
   m.ed.querySelector('.addcond').click();out.added=[m.got.at(-1).conditions.length,m.got.at(-1).conditions[2],m.ed.querySelectorAll('.condlist .condbox').length,err(m.got.at(-1))];
   m.ed.querySelectorAll('.rmcond')[2].click();m.ed.querySelectorAll('.rmcond')[1].click();m.ed.querySelectorAll('.rmcond')[0].click();out.removed=['conditions' in m.got.at(-1),m.ed.querySelectorAll('.condlist .condbox').length];
   const m2=mkEd({players:[{entity:'media_player.a'}]});m2.ed.querySelector('.addcond').click();out.fromEmpty=m2.got.at(-1).conditions;
   return out})();
  out.ed_registered=!!customElements.get('media-switcher-card-editor');
  out.ed_via_card=customElements.get('media-switcher-card').getConfigElement().localName;
  out.ed_preview=(window.customCards.find(c=>c.type==='media-switcher-card')||{}).preview;
  out.ed_emits_valid=(()=>{const m=mkEd({players:[{entity:'media_player.a'}]});m.ed.querySelector('.add-rule').click();chg(m.rf(0),{state:['on']});m.ed.setConfig(m.got.at(-1));chg(m.pf(),{...m.pf().data,artwork:'cover',power:'hide'});return err(m.got.at(-1))})();

  // ---- misc
  out.sizes=[a.getCardSize(),a.getGridOptions()];
  out.stub=[customElements.get('media-switcher-card').getStubConfig({states:{'media_player.x':{},'light.y':{}}}),customElements.get('media-switcher-card').getStubConfig()];
  out.registered=window.customCards.some(c=>c.type==='media-switcher-card');
  out.no_helpers_fallback=await (async()=>{const keep=window.loadCardHelpers;window.loadCardHelpers=undefined;const before=window.__created;const x=mk({players:[{entity:'media_player.alexa'}]});await tick();const ok=!!inner(x);window.loadCardHelpers=keep;return [ok,window.__created===before]})();
  out.string_player=(()=>{const x=document.createElement('media-switcher-card');x.setConfig({players:['media_player.alexa']});return x._config.players[0].entity})();

  out.errors=[
    err({}),err({players:[]}),err({players:'media_player.x'}),err({players:[{}]}),err({players:[{entity:'light.x'}]}),
    err({players:[{entity:'media_player.x',when:{}}]}),err({players:[{entity:'media_player.x',when:{state:'on',entity:'bad'}}]}),
    err({players:[{entity:'media_player.x',when:'on'}]}),err({players:[{entity:'media_player.x',when:{state:'on',attribute:''}}]}),
    err({players:[{entity:'media_player.x',artwork:'right'}]}),err({players:[{entity:'media_player.x',power:'yes'}]}),
    err({players:[{entity:'media_player.x'}],margin:'1 2 3 4 5'}),err({players:[{entity:'media_player.x'}],margin:'wide'}),err({players:[{entity:'media_player.x',scrim:2}]}),err({players:[{entity:'media_player.x',scrim:'dark'}]}),err({players:[{entity:'media_player.x',volume:1}]}),err({players:[{entity:'media_player.x',more_info:'no'}]}),
    err({players:[{entity:'media_player.x'}],defaults:{artwork:'big'}}),err({players:[{entity:'media_player.x'}],width:-5}),
    err({players:[{entity:'media_player.x'}],height:'tall'}),err(null),err('x'),
  ];
  out.valid=[
    err({players:[{entity:'media_player.x'}]}),err({players:['media_player.x'],width:'50%',height:200}),
    err({players:[{entity:'media_player.x',when:[{state:'on'},{entity:'sensor.y',attribute:'a',state_not:['b','c']}],power:'auto',artwork:'none'}]}),
    err({players:[{entity:'media_player.x',icon:'mdi:cast',name:'N'}],defaults:{power:false,more_info:false},transparent:true}),
  ];
  out.error_text=err({players:[]});
  out.error_text_size=err({players:[{entity:'media_player.x'}],width:'wide'});
  return out;
}"""


def check(name, got, want):
    ok = got == want
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"\n      got  {got!r}\n      want {want!r}"))
    return ok


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        page = await b.new_page(viewport={"width": 520, "height": 900})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append("console: " + m.text) if m.type == "error" else None)
        await page.route(
            "http://card.test/**",
            lambda r: r.fulfill(
                content_type="text/html",
                body="<!DOCTYPE html><html><body style='margin:0'><style>:root{--primary-text-color:#eee;--card-background-color:#1c1c1c;--ha-space-1:4px;--ha-space-3:12px;--ha-space-4:16px;--ha-border-radius-md:8px;--ha-font-size-m:14px;--ha-font-weight-medium:500;--ha-color-on-neutral-normal:rgb(1, 2, 3);--ha-color-fill-neutral-quiet-hover:rgba(255,255,255,.1);--ha-color-fill-primary-quiet-resting:rgba(0,128,255,.2);--ha-color-border-neutral-quiet:rgb(60,60,60)}ha-card{display:block}ha-icon{display:inline-block;width:24px;height:24px}</style></body></html>",
            ),
        )
        png = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360f8ffff3f0005fe02fea7d6a24e0000000049454e44ae426082")
        await page.route("http://ha.test/**", lambda r: r.fulfill(content_type="image/png", body=png, headers={"access-control-allow-origin": "*"}))
        await page.route("http://ha.test/art/missing.png", lambda r: r.fulfill(content_type="image/png", body=b"not an image", headers={"access-control-allow-origin": "*"}))
        await page.route("http://ha.test/art/edge.png", lambda r: r.fulfill(content_type="image/png", body=solid(20, 60, 200, right=(200, 40, 40), at=0.25), headers={"access-control-allow-origin": "*"}))
        await page.route("http://ha.test/art/grey.png", lambda r: r.fulfill(content_type="image/png", body=solid(120, 120, 120, right=(30, 90, 220), at=0.7), headers={"access-control-allow-origin": "*"}))
        await page.route("http://ha.test/art/whitish.png", lambda r: r.fulfill(content_type="image/png", body=solid(250, 250, 250, right=(150, 130, 120), at=0.7), headers={"access-control-allow-origin": "*"}))
        await page.route("http://ha.test/art/mid.png", lambda r: r.fulfill(content_type="image/png", body=solid(130, 130, 130), headers={"access-control-allow-origin": "*"}))
        await page.route("http://ha.test/art/shades.png", lambda r: r.fulfill(content_type="image/png", body=bands([((20, 20, 20), 10), ((100, 100, 100), 5), ((255, 200, 0), 3), ((140, 140, 140), 2)]), headers={"access-control-allow-origin": "*"}))
        await page.route("http://ha.test/art/red.png", lambda r: r.fulfill(content_type="image/png", body=solid(200, 40, 40, right=(245, 245, 245), at=0.6), headers={"access-control-allow-origin": "*"}))
        await page.route("http://ha.test/art/white.png", lambda r: r.fulfill(content_type="image/png", body=solid(245, 245, 245), headers={"access-control-allow-origin": "*"}))
        await page.goto("http://card.test/")
        await page.add_script_tag(content=SETUP)
        await page.add_script_tag(content=JS)
        o = await page.evaluate(EVALUATE)
        await b.close()

    results = []
    t = lambda *a: results.append(check(*a))

    t("rules: first matching player wins (Apple TV on)", o["pick_appletv"], "media_player.appletv")
    t("rules: Apple TV off and Spotify on the room's source", o["pick_spotify"], "media_player.spotify")
    t("rules: fallback with no 'when'", o["pick_alexa"], "media_player.alexa")
    t("one native card is created and reused", [o["created_once"], o["same_instance"]], [[1, 1], 1])
    t("rules: back to the first player", o["back_to_appletv"], "media_player.appletv")
    t("the native card is configured as media-control with the entity", o["inner_config"], {"type": "media-control", "entity": "media_player.alexa"})
    t("rules: a list of conditions must all match", [o["and_match"], o["and_fail"]], ["media_player.appletv", "media_player.alexa"])
    t("rules: a missing entity fails 'state'", o["missing_state"], "media_player.alexa")
    t("rules: a missing entity passes 'state_not'", o["missing_state_not"], "media_player.appletv")
    t("rules: numbers compare as text", o["number_state"], "media_player.appletv")
    t("no match and no fallback: the card hides", o["none_match"], ["none", None])
    t("and shows again when a rule matches", o["none_then_match"], ["", "media_player.appletv"])
    t("name is passed to the native card", o["name_cfg"], {"type": "media-control", "entity": "media_player.alexa", "name": "Kitchen"})

    t("native: .background is always hidden", o["native_bg_hidden"], "none")
    t("native: the inner card has no background, shadow or border", o["native_card_plain"], ["rgba(0, 0, 0, 0)", "none", "none"])
    t("native: its own power button and more-info dots are hidden, other controls stay", o["native_power_hidden"], ["none", "none", "block"])
    t("native: more-info hidden", o["native_more_hidden"], "none")
    t("native: browse button stays unless browse: false", [o["native_browse_shown"], o["browse_false"]], ["block", "none"])
    t("native: text uses the theme colour, not the card's", o["native_text_color"], "rgb(238, 238, 238)")
    t("native: the injected style survives a re-render of the native card", o["style_survives_rerender"], True)

    t("artwork default is material; cover fills the card with no fade", [o["art_default"]["cls"], o["art_default"]["bg"].startswith('url("http://ha.test/api/media_player_proxy/spotify'), o["art_cover_fills"]], ["art material on", True, [True, True, "none"]])
    t("cover keeps the normal card height", o["art_cover_height"], [False, True])
    t("material: artwork at the right, square, fading into the card", [o["art_material"], o["art_material_mask"], o["art_material_square"]], ["art material on", True, True])
    t("full_cover: the card is as tall as it is wide and the art fills it", [o["art_full"], o["art_full_cover"]], ["art full_cover on", [True, True, True, True]])
    t("full_cover: a set height wins, and nothing grows while the player is off", [o["art_full_cover_height_set"], o["art_full_cover_off"]], [[False, 200], False])
    t("cover and full_cover get a bottom-up gradient at the scrim strength; material gets none", [o["art_scrim"][1], o["art_scrim"][2], o["art_scrim"][3], o["art_scrim_all"]], [True, "0.6", True, ["\"\"", "none"]])
    t("material: background is the most common colour, text the next one with enough contrast (as the native card)", o["material_red"], ["rgb(200, 40, 40)", "rgb(245, 245, 245)", "rgb(245, 245, 245)"])
    t("menu: falls back to the card background and HA radius; card variables override both", o["menu_vars"], [["rgb(28, 28, 28)", "8px"], ["rgb(9, 8, 7)", "6px"]])
    t("source and player menus keep the theme text colour, not the material card colour", o["material_menu_text"], ["rgb(1, 2, 3)", "rgb(0, 0, 0)"])
    t("scrim option sets the gradient strength, defaults and per player", [o["art_scrim_option"], o["art_scrim_defaults"]], ["0.8", "0.5"])
    t("material: the colour is the best-scoring one over the whole picture, not its left edge", o["material_edge"], "rgb(200, 40, 40)")
    t("material: the most common colour wins, even a dull one next to a small vivid one", o["material_grey"], "rgb(120, 120, 120)")
    t("material: a mostly near-white picture gets a light card", o["material_whitish"], "rgb(250, 250, 250)")
    t("material: with no contrasting colour in the picture, text is white on a dark card (YIQ under 200) as the native card does", o["material_mid"][:2], ["rgb(130, 130, 130)", "rgb(255, 255, 255)"])
    t("material: secondary text uses the same colour", o["material_secondary"], "rgb(245, 245, 245)")
    t("material: black text on a light picture with nothing contrasting", [o["material_white"][0], o["material_white"][1]], ["rgb(245, 245, 245)", "rgb(0, 0, 0)"]
    )
    t("material: a close shade of a failing colour is tried before the next different colour", o["material_shades"][:2], ["rgb(20, 20, 20)", "rgb(140, 140, 140)"])
    t("material: when the artwork cannot be read the theme stays", o["material_plain"][1], "")
    t("material: transparent keeps the theme and the text colours", o["material_transparent"], ["", "rgba(0, 0, 0, 0)"])
    t("material: colour is removed when the artwork goes", o["material_off_clears"], "")
    t("artwork scrim follows the theme variable", o["art_scrim_var"], "rgb(1, 2, 3)")
    t("artwork none: not drawn", o["art_none"], "art none")
    t("artwork is hidden while the player is off", o["art_off"], "art cover")
    t("entity_picture_local wins and goes through hassUrl", o["art_local_wins"], 'url("http://ha.test/local/a.jpg")')
    t("no picture, no artwork", o["art_no_picture"], "art cover")
    t("switcher: replaces the three dots, same place", o["sw_button"], [False, "switch", "mdi:swap-horizontal"])
    t("switcher: menu lists every configured player, current marked, no more-info event", o["sw_menu"], [False, ["TV", "media_player.spotify", "media_player.alexa"], "1", 0])
    t("switcher: picking a player shows it and closes the menu", o["sw_pick"], ["media_player.alexa", True, ""])
    t("switcher: an Automatic item appears once a player was picked, and the pick is marked", o["sw_auto_item"], [["Automatic", "TV", "media_player.spotify", "media_player.alexa"], "2"])
    t("switcher: Automatic goes back to the rules", o["sw_auto"], "media_player.spotify")
    t("switcher: after Automatic the item is gone, and an open player menu survives state updates", [o["sw_auto_gone"][0], o["sw_menu_survives"]], ["TV", False])
    t("switcher: a manual pick holds while states change", o["sw_manual_holds"], "media_player.alexa")
    t("switcher: a manual pick holds while an unrelated state changes", o["sw_manual_holds"], "media_player.alexa")
    t("switcher: a manual pick is dropped when a rule picks a different player", o["sw_manual_cleared"], "media_player.appletv")
    t("switcher: and the rules keep driving afterwards", o["sw_manual_cleared_back"], "media_player.spotify")
    t("switcher: setConfig drops the manual pick", o["sw_reset"], "media_player.spotify")
    t("swipe: starts on the first player", o["swipe_start"], "media_player.appletv")
    t("swipe: left goes to the next player", [o["swipe_left_1"], o["swipe_left_2"]], ["media_player.spotify", "media_player.alexa"])
    t("swipe: wraps around in both directions", [o["swipe_wraps_forward"], o["swipe_wraps_back"], o["swipe_right"]], ["media_player.appletv", "media_player.alexa", "media_player.spotify"])
    t("swipe: the card follows the finger one to one while it is down, clipped at its own sides, no fade", o["swipe_follows"], ["translateX(-100px)", True, "media_player.appletv", True])
    t("swipe: letting go far enough slides the card out, then the next player in", o["swipe_commit"], ["translateX(-140px)", [True, "media_player.appletv"], "media_player.spotify", "", "", "1", 0, False])
    t("swipe: the new player slides in from the side, starting a full card width away, with no fade, still clipped", o["swipe_slides_in"], [1, "media_player.spotify", True, "undefined", True])
    t("swipe: letting go too early springs the card back", o["swipe_springs_back"], ["translateX(-30px)", "", "", "media_player.appletv"])
    t("swipe: a cancelled drag springs back too", o["swipe_cancel"], [True, "", "media_player.appletv"])
    t("swipe: a drag on a button or a vertical drag does not move the card", [o["swipe_no_follow_on_button"], o["swipe_no_follow_vertical"]], ["", ""])
    t("swipe: a short drag does nothing", o["swipe_too_short"], ["media_player.spotify", "media_player.spotify"])
    t("swipe: a mostly vertical or diagonal drag does nothing", [o["swipe_vertical"], o["swipe_diagonal"]], [["media_player.spotify", "media_player.spotify"], ["media_player.spotify", "media_player.spotify"]])
    t("swipe: a drag that starts on a button does nothing", [o["swipe_from_button"], o["swipe_from_card_button"]], [["media_player.spotify", "media_player.spotify"], ["media_player.spotify", "media_player.spotify"]])
    t("swipe: only the main mouse button drags", o["swipe_right_mouse_button"], ["media_player.spotify", "media_player.spotify"])
    t("swipe: a mouse drag works", o["swipe_mouse_drag"], "media_player.alexa")
    t("swipe: off by default, and a single player has nothing to swipe to", [o["swipe_off_by_default"], o["swipe_single"]], ["media_player.appletv", ["media_player.spotify", True]])
    t("swipe: only a swipe card claims horizontal touches", o["swipe_touch_action"], ["pan-y", "auto", "auto"])
    t("swipe: the click that ends a swipe is swallowed, later clicks are not", [o["swipe_swallows_click"], o["swipe_click_after"]], [True, False])
    t("swipe: a drag on the open menu does not change the player", o["swipe_menu_open_ignored"], ["media_player.spotify", "media_player.spotify"])
    t("swipe: a swiped player gives way when a rule picks another one", [o["swipe_manual"], o["swipe_rule_takes_over"]], ["media_player.alexa", "media_player.appletv"])
    t("zones: rows for the filtered speakers (wildcards, exclude), by name, only while the rule matches", o["zones_rows"], [False, ["media_player.bath_alexa", "media_player.den_alexa", "media_player.kitchen_alexa"], ["Bathroom Speaker", "Den Speaker", "Kitchen Speaker"]])
    t("zones: each row shows state, volume, mute and power only where the speaker supports them", o["zones_row_content"], [["idle", "0", True, False, False, "mdi:volume-off", False], ["off", "0", False, False, True, "mdi:volume-high", True], ["playing", "40", False, False, False, "mdi:volume-high", False]])
    t("zones: a slider being dragged is not overwritten by state updates, and releasing sets that volume", [o["zones_drag_holds"], o["zones_set"]], [["65", 0], ["volume_set", {"entity_id": "media_player.kitchen_alexa", "volume_level": 0.65}]])
    t("zones: mute, unmute and power call the speaker", [o["zones_mute"], o["zones_unmute"], o["zones_power_off"], o["zones_power_on_for_off_player"]], [["volume_mute", {"entity_id": "media_player.kitchen_alexa", "is_volume_muted": True}], ["volume_mute", {"entity_id": "media_player.bath_alexa", "is_volume_muted": False}], ["turn_off", {"entity_id": "media_player.kitchen_alexa"}], ["turn_on", {"entity_id": "media_player.den_alexa"}]])
    t("zones: rows update in place, and a speaker that starts matching the filter gets a row", [o["zones_update_in_place"], o["zones_new_match"]], [[True, "90"], ["media_player.attic_alexa", "media_player.bath_alexa", "media_player.den_alexa", "media_player.kitchen_alexa"]])
    t("zones: the rows go away when the condition stops matching", o["zones_hide_when_source_changes"], [True, 0])
    t("zones: with room the rows show in full and do not scroll", [o["zones_nocap"][0], o["zones_nocap"][1], o["zones_nocap"][2], o["zones_nocap"][3]], [600, True, False, True])
    t("zones: with no margin the split is at most half the card, the card keeps its height, the rest scrolls", [o["zones_cap_half"][0], o["zones_cap_half"][1], o["zones_cap_half"][2], o["zones_cap_half"][3]], [300, 150, True, 0])
    t("zones: the rows can really scroll", o["zones_scrolls"], [True, "auto"])
    t("zones: a small margin is all the room the rows get, so they scroll and the player is untouched", o["zones_margin_scrolls"], [320, 20, True, 0, True])
    t("zones: with a top margin the rows get at most the margin, the player keeps its full height, and what does not fit scrolls", o["zones_cap_margin"], [210, 10, True, 0, 210, True])
    t("zones: when the margin is big enough for the rows there is no scroll and the player keeps its height", o["zones_margin_helps_fit"], [False, True, 300 + o["zones_margin_helps_fit"][2] - 300, True])
    t("zones: the row height is 48px, or the theme variable", o["zones_row_height"], [64, 48])
    t("a player with no rule below the default is never picked automatically, but swipe and the menu reach it", [o["bottom_player"], o["bottom_player_menu"], o["bottom_player_never_auto"]], [[["media_player.alexa", "media_player.extra", "media_player.appletv", "media_player.appletv"]], [["TV", "media_player.spotify", "Default", "Spotify only"]], "media_player.spotify"])
    t("zones: they grow in when they start matching, and the card grows with them", o["zones_anim_in"], [False, False, True, True, True])
    t("zones: they fold away when they stop matching, then are gone", o["zones_anim_out"], [[False, True, True, True], True, True, 0])
    t("zones: while they animate in, the margin is given up in step with the rows", o["zones_anim_margin"], [True, True, True])
    t("zones: a duration of 0 hides them at once", o["zones_anim_zero"], True)
    t("zones: the speed is the zones duration option, else the theme variable, else 300ms", o["zones_anim_speed"], ["0.123s", "0.25s", "0.3s"])
    t("zones: duration must be 0 or more milliseconds", o["zones_anim_errors"], ["media-switcher-card: player 1 zones 'duration' must be a number of milliseconds, 0 or more."] * 2)
    t("zones: cover and full_cover paint the picture's colours on the speaker rows only", [o["zones_bg_cover"], o["zones_bg_full"]], [["rgb(200, 40, 40)", "rgb(245, 245, 245)", ""], ["rgb(200, 40, 40)", "rgb(245, 245, 245)", ""]])
    t("zones: with material the card carries the colours and the rows add none", o["zones_bg_material"], ["", "", "rgb(200, 40, 40)"])
    t("zones: no colour paint with artwork none, a transparent card, no zones, or after switching artwork off", [o["zones_bg_none"], o["zones_bg_transparent"], o["zones_bg_no_zones"], o["zones_bg_cleared"]], [["", "", ""]] * 4)
    t("zones: a list of entities, with mute and power switched off", o["zones_explicit"], [["media_player.kitchen_alexa", "media_player.bath_alexa"], [[True, True], [True, True]]])
    t("zones: listed entities come first, and nothing is listed twice", o["zones_dedupe_order"], ["media_player.kitchen_alexa", "media_player.bath_alexa", "media_player.den_alexa", "media_player.group_alexa"])
    t("zones: each player has its own", o["zones_per_player"], [False, True])
    t("zones: with no height the card grows by the rows, the player keeps its size, the artwork stops above the rows", o["zones_grows"], [True, True, True, True])
    t("zones: with a height and no top margin the player gives up the room and the card keeps its height", o["zones_fixed_no_margin"], [300, True, 0])
    t("zones: a small top margin is grown into, the player gives up the rest, nothing below moves", o["zones_fixed_small_margin"], [20, 0, True, 320, 20])
    t("zones: a big top margin takes all of the rows, the player keeps its size", o["zones_fixed_big_margin"], [True, True, True, 700])
    t("zones: a negative top margin is left alone", o["zones_fixed_negative_margin"], [300, -10])
    t("zones: the card and the margin go back when the rows go away", o["zones_margin_restored"], [300, 20, ""])
    t("zones: a drag that starts on a slider does not swipe", o["zones_swipe_ignores_slider"], ["media_player.spotify", "media_player.spotify"])
    t("zones: no name option shows the friendly names", o["zones_name_default"], ["Bathroom Speaker", "Den Speaker", "Kitchen Speaker"])
    t("zones: name by area", o["zones_name_area"], ["Bathroom", "Den", "Kitchen"])
    t("zones: composed name, floor then area then entity", o["zones_name_composed"], ["Bathroom Echo", "Den Den Speaker", "Main Kitchen"])
    t("zones: rows are sorted by the name they show", o["zones_name_sorted"], ["Bathroom", "Den", "Kitchen"])
    t("zones: name by device", o["zones_name_device"], ["Bath Echo", "Den Speaker", "Kitchen Speaker"])
    t("zones: text parts", o["zones_name_text"], ["Zone Bathroom", "Zone Den", "Zone Kitchen"])
    t("zones: name errors", o["zones_name_errors"], ["media-switcher-card: player 1 zones 'name' must be a list of parts like {type: area}, with type entity, device, area, floor or text (text needs a 'text').","media-switcher-card: player 1 zones 'name' must be a list of parts like {type: area}, with type entity, device, area, floor or text (text needs a 'text').","media-switcher-card: player 1 zones 'name' must be a list of parts like {type: area}, with type entity, device, area, floor or text (text needs a 'text')."])
    t("zones: config errors", o["zones_errors"], ["media-switcher-card: player 1 'zones' must be an object.", "media-switcher-card: player 1 zones needs 'entities' or a filter with 'include'.", "media-switcher-card: player 1 zones 'entities' must name media players, for example media_player.*_alexa.", "media-switcher-card: player 1 zones filter 'exclude' must name media players, for example media_player.*_alexa.", "media-switcher-card: player 1 zones 'mute' must be true or false.", "media-switcher-card: player 1 zones rule 1 needs 'state' or 'state_not'.", "no error"])
    t("editor: on another tab with the same rule count the change goes to that player", o["ed_same_rules_tabs"], [None, "B"])
    t("zones: the visual editor keeps them", o["zones_editor_keeps"], {"entities": ["media_player.b"]})
    t("swipe: a media query turns swipe on where it matches", o["cswipe_on"], "media_player.spotify")
    t("swipe: and off where it does not", o["cswipe_off"], ["media_player.appletv", "auto"])
    t("swipe: the switch button is hidden while swipe is active, whether swipe is true or a matching query", [o["sw_btn_swipe_true"], o["sw_btn_swipe_matches"]], [[True, "switch"], [True, "switch"]])
    t("swipe: the switch button stays when swipe is off or the query does not match", [o["sw_btn_swipe_false"], o["sw_btn_swipe_no_match"]], [[False, "switch"], [False, "switch"]])
    t("swipe: a single player has no swipe, so the button stays; the three dots are not swipe's to hide", [o["sw_btn_single_player"], o["sw_btn_more_info_kept"]], [[False, "switch"], [False, "more"]])
    t("swipe: a query that starts or stops matching changes the button, the menu and the swiping live", o["cswipe_live"], [[False, "switch"], True, [True, "switch"], True, "pan-y", "media_player.spotify", [False, "switch"], "auto"])
    t("swipe: the query is watched while the card is on the page, and dropped when it is not", [o["cswipe_listeners"], o["cswipe_unwatched"], o["cswipe_rewatched"], o["cswipe_unwatched_on_config"]], [[1], [0], [1], [0]])
    t("swipe direction: left blocks a swipe to the right", o["dir_left_blocks_right"], "media_player.appletv")
    t("swipe direction: a blocked drag does not follow the finger", o["dir_blocked_no_follow"], ["translateX(0px)", "media_player.appletv"])
    t("swipe direction: left allows a swipe to the left", o["dir_left_allows_left"], "media_player.spotify")
    t("swipe direction: right blocks left and allows right", o["dir_right"], ["media_player.appletv", "media_player.alexa"])
    t("swipe direction: both is the default", o["dir_both_default"], ["media_player.alexa", "media_player.appletv"])
    t("swipe direction: bad values are reported", o["dir_bad"], ["media-switcher-card: 'swipe_direction' must be one of both, left, right.", "media-switcher-card: Condition 1: 'swipe_direction' must be one of both, left, right."])
    t("swipe conditions: the direction follows the screen, live", o["cond_direction"], ["media_player.spotify", "media_player.spotify", "media_player.appletv"])
    t("swipe conditions: every query is watched, and unwatched", [o["cond_listeners_card"], o["cond_listeners_option"], o["cond_unwatched"]], [2, 2, 0])
    t("swipe conditions: a condition can turn swipe off", o["cond_swipe_off"], "media_player.appletv")
    t("swipe conditions: a condition can turn swipe on", o["cond_swipe_on"], "media_player.spotify")
    t("swipe conditions: later conditions win", o["cond_later_wins"], ["media_player.spotify", "media_player.appletv"])
    t("swipe conditions: widths and a query are combined", o["cond_query"], "(max-width: 900px) and (min-width: 768px)")
    t("swipe conditions: mistakes are reported", o["cond_bad"], ["media-switcher-card: 'conditions' must be a list.", "media-switcher-card: Condition 1 needs 'condition: screen'.", "media-switcher-card: Condition 1 needs 'min_width', 'max_width' or 'media_query'.", "media-switcher-card: Condition 1: 'max_width' must be a number of pixels or a CSS length.", "media-switcher-card: Condition 1 needs 'options'.", "media-switcher-card: Condition 1: 'width' cannot be set by a condition (options: swipe, swipe_direction).", "media-switcher-card: 'swipe' must be true, false or a CSS media query such as \"(pointer: coarse)\"."])
    t("swipe: only true, false or a media query", o["swipe_bad"], ["media-switcher-card: 'swipe' must be true, false or a CSS media query such as \"(pointer: coarse)\".", "media-switcher-card: 'swipe' must be true, false or a CSS media query such as \"(pointer: coarse)\".", "no error"])
    t("dots: one per player, the current one marked", o["dots_markup"], [False, 3, [True, False, False]])
    t("dots: they sit below the card and do not change its size", o["dots_below"], [200, 200, 0, True])
    t("dots: stay just below the card even when the host is stretched taller", o["dots_stretched"], [0, 200])
    t("dots: tapping a dot picks that player and the card keeps its size", o["dots_click"], ["media_player.alexa", [False, False, True], 200])
    t("dots: off by default", o["dots_off"], [True])
    t("switcher: stays when a player hides more_info", o["sw_ignores_more_info"], False)
    t("switcher: the source menu and the player menu share one menu and swap", o["sw_kinds"], [["Plex", "TV"], ["media_player.appletv", "media_player.alexa"], False])
    t("margin: pixels, shorthand, negatives", o["margin_values"], ["0px", "-16px", "0px", "8px", "4px/8px"])
    t("a negative right margin makes the card 16px wider (the bleed)", o["margin_bleed"], [16])
    t("menus sit outside the card, so a short card does not cut them off; a press inside keeps them open", o["menu_unclipped"], [True, True, True, False])
    t("menu: shows 5 rows of 40px by default and scrolls", o["rows_default"], [200, 40, True])
    t("menu: the visible-rows variable sets the height", [o["rows_three"], o["rows_fraction"]], [120, 180])
    t("menu: a short list is only as tall as its options", o["rows_short_list"], 80)
    t("menu: opens below the button when there is room", o["menu_opens_down"], [True, True])
    t("menu: opens above near the bottom edge, and stays on screen", o["menu_opens_up_near_bottom"], [True, True, True])
    t("switcher: the button toggles its menu", o["sw_toggle"], True)
    t("no switcher: the dots stay", o["sw_off"], [False, "more", "mdi:dots-vertical"])
    t("switcher: label is name, then friendly name, then entity", [o["sw_label_order"], o["sw_label_friendly"]], [["Kitchen"], ["Spot"]])
    t("artwork never takes clicks", o["art_not_clickable"], "none")

    t("power: shown for a player that supports it", o["power_shown"], [False, False])
    t("power: turns on when off, off when on", o["power_calls"], ["media_player.turn_on:media_player.appletv", "media_player.turn_off:media_player.appletv"])
    t("power: false hides it", o["power_false"], True)
    t("power: hidden when the player cannot", o["power_unsupported"], True)
    t("power: defaults apply", o["power_default_false"], True)
    t("power: a player's own setting beats the default", o["power_player_beats_default"], False)
    t("power: disabled when unavailable", o["power_unavailable_disabled"], True)

    t("source: shown with a source list", o["source_shown"], [False, True])
    t("source: the menu lists the sources and marks the current one", o["menu_open"], [False, ["Plex", "Netflix", "TV"], ["Plex"]])
    t("source: picking calls select_source", o["source_call"], [["media_player", "select_source", {"entity_id": "media_player.appletv", "source": "Netflix"}]])
    t("source: the menu closes after a pick", o["menu_closed_after_pick"], True)
    t("source: a press outside closes the menu", o["menu_closes_outside"], True)
    t("source: a press inside keeps it open", o["menu_stays_inside"], False)
    t("source: Escape closes it", o["menu_escape"], True)
    t("source: false hides it", o["source_false"], True)
    t("source: hidden when the player has none", o["source_unsupported"], True)
    t("source: hidden with an empty list", o["source_empty_list"], True)
    t("source: names are escaped and sent as they are", [o["menu_escaped"], o["menu_escaped_call"]], [["<b>x</b>", 'A"B'], 'A"B'])

    t("volume: shown while playing", o["vol_shown"], False)
    t("volume: step players use volume_up and volume_down", o["vol_step_calls"], ["volume_up", "volume_down"])
    t("volume: set players move the level by 5% from the current level", o["vol_set_calls"], [["volume_set", 0.55], ["volume_set", 0.45]])
    t("volume: the level stays within 0 to 1", o["vol_clamped"], 1)
    t("volume: hidden while the player is off", o["vol_off"], True)
    t("volume: false hides it", o["vol_false"], True)
    t("volume: hidden when the player cannot", o["vol_unsupported"], True)
    t("volume: sits right after the last visible transport button, on its line, clear of the browse button (the native row stretches across the card)", o["vol_position"], [True, True, True, True, 2])
    t("volume: falls back to the bottom without the native row", o["vol_bottom_fallback"], ["12px", "12px"])

    t("more-info: shown, fires hass-more-info", [o["more_shown"], o["more_event"]], [False, {"entityId": "media_player.alexa"}])
    t("more-info: false hides it", o["more_false"], True)

    t("per-player options: Apple TV", o["swap_a"], {"art": "art cover on", "power": False, "src": False, "vol": False, "ent": "media_player.appletv"})
    t("per-player options swap with the player", o["swap_b"], {"art": "art none", "power": True, "src": True, "vol": True, "ent": "media_player.alexa"})
    t("per-player options swap back", o["swap_c"], o["swap_a"])
    t("the source menu closes when the player switches", o["menu_closed_on_switch"], [True, True])

    t("transparent: true removes background, shadow, border and backdrop filter", o["transparent"], ["rgba(0, 0, 0, 0)", "none", "none", "none"])
    t("default: a plain ha-card, so the theme styling applies", [o["not_transparent"], o["ha_card_is_plain"]], [[None, "rgb(34, 34, 34)", True, "solid", True], True])
    t("switching between players with sources closes the menu and applies the new player's CSS", o["switch_keeps_sources"], [True, True, "block", "none", True])
    t("width and height clip the card", o["wh"], [300, 120, "hidden"])
    t("the native card fills a set height", o["wh_inner_fills"][0], o["wh_inner_fills"][1])
    t("no height: the card grows", o["no_height_auto"], True)

    t("card and grid sizes", o["sizes"], [3, {"columns": 12, "min_columns": 6, "rows": "auto"}])
    t("stub config", o["stub"], [{"players": [{"entity": "media_player.x"}]}, {"players": [{"entity": "media_player.example"}]}])
    t("registered", o["registered"], True)
    t("without loadCardHelpers the native element is made directly", o["no_helpers_fallback"], [True, True])
    t("a player can be a plain entity id", o["string_player"], "media_player.alexa")
    t("every bad config is rejected", [e == "no error" for e in o["errors"]], [False] * 22)
    t("valid configs", o["valid"], ["no error"] * 4)
    t("error text", o["error_text"], "media-switcher-card: 'players' must be a list with at least one media player.")
    t("size error text", o["error_text_size"], "media-switcher-card: 'width' must be a number of pixels or a CSS length such as 120, \"50%\" or \"calc(100% - 20px)\".")

    t("editor: card groups, defaults, tabs, player and zone forms", o["ed_structure"], [[["behavior","Behavior",True,["switcher","swipe","swipe_direction","dots"]],["appearance","Appearance",True,["transparent","width","height","margin"]]],0,['artwork', 'scrim', 'power', 'source', 'volume', 'browse', 'more_info'],3,["entity","name","icon"]+['artwork', 'scrim', 'power', 'source', 'volume', 'browse', 'more_info'],["display"],1,["entity","attribute","state","state_not"],["entities","mute","power","duration","when","filter","name"],True])
    t("editor: config values become form values", o["ed_form_data"], [{"entity": "media_player.a", "when": {"state_not": "off"}, "power": "hide", "artwork": "material", "source": "default", "volume": "default", "browse": "default", "more_info": "default"}, "default", "cover", {"attribute": "source", "state": ["X", "Y"]}, {"type": "custom:media-switcher-card", "swipe_direction": "both"}])
    t("editor: one tab per player, the first selected, a click shows another", o["ed_tabs"], [[["1","2","3"],0],2,"media_player.c",0,0])
    t("editor: more_info shows as hide, show or default", o["ed_more_info_form"], ["hide", "show", "default"])
    t("editor: select options", o["ed_selects"], [["default", "auto", "hide"], ["default", "show", "hide"], ["default", "none", "cover", "material", "full_cover"]])
    t("editor: the player picks a media player, a rule's entity is optional, zones take several", o["ed_entity_selectors"], ["media_player", True, True, False, {"domain": "media_player", "multiple": True}])
    t("editor: labels and help", o["ed_labels"], ["More info (the three dots)", "State is not", "Artwork", "Speakers (listed ones come first)", "Pixels or a CSS length.", None, "YAML with include and exclude lists of {entity_id: media_player.*_alexa}."])
    t("editor: a player change keeps the rest of the config", o["ed_player_change"], [{"entity": "media_player.a", "when": {"state_not": "off"}, "name": "Living", "artwork": "none", "power": "auto"}, "media_player.b", 3, {"artwork": "cover"}, "custom:media-switcher-card"])
    t("editor: a change on another tab edits that player", o["ed_change_on_second_tab"], [[None, None, "Third"], 2])
    t("zones: the visual editor keeps them", o["zones_editor_keeps"], {"entities": ["media_player.b"]})
    t("editor: the zones form shows every zone option, and the card accepts them", o["ed_zones_form"], [{"entities": ["media_player.b"], "mute": True, "filter": {"include": [{"entity_id": "media_player.*_alexa"}]}, "name": [{"type": "area"}], "duration": 300, "when": {"attribute": "source", "state": "Everywhere"}}, "no error"])
    t("editor: a zones change drops empties, and no zones left removes the key", o["ed_zones_change"], [{"entity": "media_player.a", "name": "n", "zones": {"entities": ["media_player.b"], "mute": True, "duration": 0}}, {"entity": "media_player.a", "name": "n"}, "no error"])
    t("editor: a value that did not change keeps its written form (true stays true)", o["ed_true_kept"], {"entity": "media_player.a", "power": True, "volume": "auto", "name": "N"})
    t("editor: hide is false, show is true, default removes the key", o["ed_hide_show_default"], {"entity": "media_player.a", "power": "auto", "more_info": True, "source": False, "volume": "auto"})
    t("editor: keys the form does not know are kept", o["ed_unknown_kept"], {"entity": "media_player.a", "foo": "bar", "when": {"state": "on"}, "name": "N"})
    t("editor: an emptied field is dropped", o["ed_empty_dropped"], {"entity": "media_player.a"})
    t("editor: defaults change, and disappear when all are default", o["ed_defaults_change"], [{"power": False, "artwork": "none"}, o["ed_defaults_change"][1]])
    t("editor: no defaults left means no 'defaults' key", "defaults" in o["ed_defaults_change"][1], False)
    t("editor: a card change keeps players and defaults", o["ed_card_change"], [True, 200, False, 3, {"artwork": "cover"}])
    t("editor: the plus tab adds a player and shows it", o["ed_add_player"], [{"entity": ""}, 4, 4, 3])
    t("editor: add to an empty card", o["ed_add_to_empty"], [[{"entity": ""}], 1, False, True])
    t("editor: delete removes the player and selects the one before", o["ed_remove_player"], [["media_player.a", "media_player.c"], 2, 0, "media_player.a"])
    t("editor: deleting the last tab selects the new last", o["ed_remove_last"], [["media_player.a", "media_player.b"], 1])
    t("editor: deleting the only player leaves the empty message", o["ed_remove_only"], [[], 0, False, True])
    t("editor: move after and before follows the player", o["ed_move"], [["media_player.b", "media_player.a", "media_player.c"], [1, "media_player.a"], ["media_player.b", "media_player.c", "media_player.a"], ["media_player.b", "media_player.a", "media_player.c"], 1])
    t("editor: move buttons are disabled at the ends", o["ed_move_disabled"], [True, False, False, True])
    t("editor: duplicate puts a copy after and selects it", o["ed_copy"], [4, {"entity": "media_player.a", "when": {"state_not": "off"}, "power": False, "artwork": "material"}, True, 1])
    t("editor: add a rule: none, then a list", o["ed_add_rule"], [{"entity": "media_player.a", "when": {}}, {"entity": "media_player.a", "when": [{}, {}]}, 2])
    t("editor: remove a rule: a list becomes one rule, then none", o["ed_remove_rule"], [{"entity": "media_player.b", "when": {"entity": "sensor.z", "state": "on"}}, {"entity": "media_player.b"}, 0])
    t("editor: a rule change drops empties and keeps lists", o["ed_rule_change"], [[{"attribute": "source", "state": ["X"]}, {"entity": "sensor.z", "state": "on"}], [{"attribute": "source", "state": ["X"]}, {"entity": "sensor.q", "state": ["on", "off"]}]])
    t("editor: one rule stays an object", o["ed_single_rule_stays_object"], {"state_not": ["off", "idle"]})
    t("editor: hass reaches every form", o["ed_hass"], [o["ed_hass"][0], True])
    t("editor: an update keeps the forms and refreshes their data", o["ed_keeps_forms"], [True, True, "x"])
    t("editor: the panel rebuilds when a rule count changes", o["ed_rebuilds_on_rule_count"], 2)
    t("editor: plain entity ids are shown as players", o["ed_string_players"], [2, "media_player.b"])
    t("editor: no config, no players", o["ed_stub"], [0, {"swipe_direction": "both"}, False])
    t("editor: swipe direction is a dropdown that defaults to both and is not stored as both", o["ed_swipe_dir"], ["both", "left", False, "Which way a swipe works. Left means the finger moves left.", "Swipe direction"])
    t("editor: conditions show their screen and swipe settings", [o["ed_conds"]["n"], o["ed_conds"]["d0"], o["ed_conds"]["d1"], o["ed_conds"]["fields"]], [2, {"min_width": "", "max_width": "767", "media_query": "", "swipe": "default", "swipe_direction": "both"}, {"min_width": "", "max_width": "", "media_query": "(pointer: coarse)", "swipe": "default", "swipe_direction": "right"}, ["min_width", "max_width", "media_query", "swipe", "swipe_direction"]])
    t("editor: a condition edit writes numbers and booleans", o["ed_conds"]["e0"], {"condition": "screen", "max_width": 600, "options": {"swipe_direction": "right", "swipe": True}})
    t("editor: an untouched swipe media query and a null width are kept as written", o["ed_conds"]["e1"], {"condition": "screen", "min_width": None, "media_query": "(pointer: coarse)", "max_width": "900px", "options": {"swipe": "(pointer: coarse)", "swipe_direction": "right"}})
    t("editor: Default removes an option", o["ed_conds"]["e2"], {"condition": "screen", "max_width": 600, "options": {"swipe_direction": "right"}})
    t("editor: card and player changes keep the conditions", [o["ed_conds"]["keptByCard"], o["ed_conds"]["keptByPlayer"]], [2, 2])
    t("editor: add a condition (valid for the card), then remove them all", [o["ed_conds"]["added"], o["ed_conds"]["removed"]], [[3, {"condition": "screen", "max_width": 767, "options": {"swipe_direction": "both"}}, 3, "no error"], [False, 0]])
    t("editor: the first condition on an empty card", o["ed_conds"]["fromEmpty"], [{"condition": "screen", "max_width": 767, "options": {"swipe_direction": "both"}}])
    t("editor element comes from the card", [o["ed_registered"], o["ed_via_card"]], [True, "media-switcher-card-editor"])
    t("editor: the picker preview is on", o["ed_preview"], True)
    t("editor: what it emits is a valid card config", o["ed_emits_valid"], "no error")
    t("no page errors", errors, [])
    print("ALL PASS" if all(results) else "FAILURES")
    return 0 if all(results) else 1


sys.exit(asyncio.run(main()))
