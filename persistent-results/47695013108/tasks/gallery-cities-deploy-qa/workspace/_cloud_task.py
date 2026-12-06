from __future__ import annotations

import hashlib
import html
import json
import os
import re
import sys
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

EXPECTED_INDEX_SHA256 = "a13929af7001ee1458c643e21a89d95758179ca139175806351c7571729eb2d6"
LEGACY_URL = "https://promskupka.ru/"
GALLERY_HEADING = "примеры выкупаемого оборудования"

class Node:
    def __init__(self, tag, attrs, parent=None):
        self.tag = tag
        self.attrs = dict(attrs)
        self.parent = parent
        self.children = []
        self.parts = []
    def text(self):
        chunks = list(self.parts)
        for child in self.children:
            chunks.append(child.text())
        return " ".join(chunks)
    def descendants(self, tag=None):
        for child in self.children:
            if tag is None or child.tag == tag:
                yield child
            yield from child.descendants(tag)

class TreeParser(HTMLParser):
    VOID = {"area","base","br","col","embed","hr","img","input","link","meta","param","source","track","wbr"}
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("document", [])
        self.stack = [self.root]
    def handle_starttag(self, tag, attrs):
        parent = self.stack[-1]
        node = Node(tag, attrs, parent)
        parent.children.append(node)
        if tag not in self.VOID:
            self.stack.append(node)
    def handle_startendtag(self, tag, attrs):
        self.stack[-1].children.append(Node(tag, attrs, self.stack[-1]))
    def handle_endtag(self, tag):
        for i in range(len(self.stack)-1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return
    def handle_data(self, data):
        if data and self.stack:
            self.stack[-1].parts.append(data.strip())

CITY_PATTERN = re.compile(
    r'<li><span class="area-city-dot" aria-hidden="true"></span>([^<]+)</li>'
)

GALLERY_CSS = r"""
/* Photo carousel and lightbox — clean gallery, intentionally no shadows */
.equipment-gallery-section{position:relative;overflow:hidden;padding:66px 0 72px;background:linear-gradient(180deg,#f8fbfe 0%,#fff 100%)}
.equipment-gallery-section:before{content:"";position:absolute;inset:0;pointer-events:none;opacity:.46;background-image:radial-gradient(#9ec8df 1px,transparent 1px);background-size:24px 24px;mask-image:linear-gradient(180deg,#000,transparent 82%)}
.equipment-gallery-section .wrap{position:relative;z-index:1}
.gallery-heading{max-width:790px;margin:0 auto 30px;text-align:center}
.gallery-kicker{display:inline-flex;align-items:center;gap:8px;margin:0 0 10px;color:#0a83bd;font-size:10px;font-weight:900;letter-spacing:1.35px;text-transform:uppercase}
.gallery-kicker:before{content:"";width:20px;height:3px;border-radius:3px;background:#f28a0a}
.gallery-heading h2{margin:0;color:#073b70;font-size:clamp(28px,3.3vw,39px);line-height:1.15;letter-spacing:-.8px}
.gallery-heading>p:last-child{max-width:700px;margin:11px auto 0;color:#607b91;font-size:13px;line-height:1.65}
.gallery-carousel{display:grid;grid-template-columns:46px minmax(0,1fr) 46px;align-items:center;gap:14px}
.gallery-viewport{min-width:0;overflow:hidden;border:0;outline:none;cursor:grab;touch-action:pan-y;user-select:none}
.gallery-viewport:focus-visible{outline:2px solid #42a8d7;outline-offset:4px;border-radius:12px}
.gallery-viewport.is-dragging{cursor:grabbing}
.gallery-track{display:flex;align-items:stretch;gap:14px;will-change:transform;transition:transform .48s cubic-bezier(.22,.61,.36,1)}
.gallery-slide{position:relative;display:block;flex:0 0 calc((100% - 28px)/3);min-width:0;padding:0;overflow:hidden;border:1px solid #d5e7f2;border-radius:13px;color:#123b60;background:#fff;text-align:left;cursor:zoom-in;box-shadow:none!important;transition:border-color .2s ease}
.gallery-slide:hover{border-color:#8fc5e1}
.gallery-image-frame{position:relative;display:block;overflow:hidden;aspect-ratio:4/3;background:#e8f2f8}
.gallery-image-frame img{display:block;width:100%;height:100%;object-fit:cover;pointer-events:none;user-select:none;-webkit-user-drag:none;box-shadow:none!important;transition:transform .42s ease}
.gallery-slide:hover .gallery-image-frame img{transform:scale(1.025)}
.gallery-slide-label{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:10px 12px;color:#315b79;font-size:10px;font-weight:850;letter-spacing:.35px}
.gallery-slide-label:after{content:"УВЕЛИЧИТЬ";color:#0a83bd;font-size:8px;letter-spacing:.8px}
.gallery-arrow{display:grid;place-items:center;width:44px;height:44px;padding:0;border:1px solid #cfe3ef;border-radius:50%;color:#0a5688;background:#fff;cursor:pointer;box-shadow:none!important;transition:background .18s ease,border-color .18s ease,color .18s ease}
.gallery-arrow svg{width:19px;height:19px;stroke:currentColor;fill:none;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.gallery-arrow:hover:not(:disabled){border-color:#89c5e1;color:#fff;background:#087fc3}
.gallery-arrow:disabled{opacity:.38;cursor:not-allowed}
.gallery-arrow:focus-visible,.gallery-slide:focus-visible{outline:3px solid #65bfe3;outline-offset:3px}
.gallery-footer{display:flex;align-items:center;gap:14px;max-width:270px;margin:18px auto 0}
.gallery-counter{flex:none;color:#315b79;font-size:10px;font-weight:900;font-variant-numeric:tabular-nums;letter-spacing:.8px}
.gallery-progress{height:3px;flex:1;overflow:hidden;border-radius:4px;background:#dcebf4}
.gallery-progress-fill{display:block;width:0;height:100%;border-radius:4px;background:linear-gradient(90deg,#087fc3,#f28a0a);transition:width .25s ease}
.gallery-lightbox[hidden]{display:none!important}
.gallery-lightbox{position:fixed;inset:0;z-index:10000;display:flex;align-items:center;justify-content:center;padding:36px 22px 24px;background:rgba(2,17,31,.96);box-shadow:none!important}
.gallery-lightbox-inner{display:flex;flex-direction:column;width:min(1180px,100%);height:min(900px,100%);min-height:0}
.gallery-lightbox-top{display:flex;align-items:center;justify-content:space-between;gap:18px;padding:0 56px 15px;color:#d9ebf5;font-size:11px;font-weight:800;letter-spacing:.5px}
.gallery-lightbox-top small{color:#8eafc4;font-size:9px;font-weight:700;letter-spacing:1px}
.gallery-lightbox-stage{position:relative;display:flex;flex:1;align-items:center;justify-content:center;min-height:0;overflow:hidden;touch-action:pan-y}
.gallery-lightbox-image{display:block;max-width:calc(100% - 112px);max-height:100%;width:auto;height:auto;object-fit:contain;user-select:none;-webkit-user-drag:none;box-shadow:none!important;transform:translateX(0);transition:transform .28s ease,opacity .28s ease}
.gallery-lightbox-nav{position:absolute;top:50%;z-index:2;display:grid;place-items:center;width:48px;height:48px;padding:0;transform:translateY(-50%);border:1px solid rgba(200,229,245,.36);border-radius:50%;color:#fff;background:rgba(255,255,255,.09);cursor:pointer;box-shadow:none!important;transition:background .18s ease,border-color .18s ease}
.gallery-lightbox-nav:hover{border-color:#8bd5ef;background:rgba(28,139,188,.42)}
.gallery-lightbox-nav svg{width:21px;height:21px;stroke:currentColor;fill:none;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.gallery-lightbox-prev{left:0}
.gallery-lightbox-next{right:0}
.gallery-lightbox-close{position:absolute;top:18px;right:22px;z-index:3;display:grid;place-items:center;width:42px;height:42px;padding:0;border:1px solid rgba(200,229,245,.32);border-radius:50%;color:#fff;background:rgba(255,255,255,.08);font-size:25px;line-height:1;cursor:pointer;box-shadow:none!important}
.gallery-lightbox-close:hover{background:rgba(255,255,255,.18)}
.gallery-lightbox-bottom{padding:14px 0 0;color:#9bbbd0;text-align:center;font-size:10px}
.gallery-lightbox button:focus-visible{outline:3px solid #78cbea;outline-offset:3px}
@media(max-width:900px){
 .gallery-slide{flex-basis:calc((100% - 14px)/2)}
 .equipment-gallery-section{padding:58px 0 62px}
}
@media(max-width:620px){
 .equipment-gallery-section{padding:50px 0 54px}
 .gallery-heading{margin-bottom:22px}
 .gallery-heading>p:last-child{font-size:12px}
 .gallery-carousel{grid-template-columns:36px minmax(0,1fr) 36px;gap:7px}
 .gallery-arrow{width:36px;height:36px}
 .gallery-arrow svg{width:16px;height:16px}
 .gallery-track{gap:10px}
 .gallery-slide{flex-basis:100%}
 .gallery-lightbox{padding:62px 10px 18px}
 .gallery-lightbox-close{top:12px;right:12px;width:38px;height:38px}
 .gallery-lightbox-top{padding:0 2px 12px;font-size:10px}
 .gallery-lightbox-image{max-width:calc(100% - 78px);max-height:100%}
 .gallery-lightbox-nav{width:34px;height:34px;background:rgba(255,255,255,.15)}
 .gallery-lightbox-nav svg{width:17px;height:17px}
 .gallery-lightbox-bottom{font-size:9px}
}
@media(prefers-reduced-motion:reduce){
 .gallery-track,.gallery-slide,.gallery-image-frame img,.gallery-arrow,.gallery-progress-fill,.gallery-lightbox-image{transition:none!important}
}

/* City list links are placeholders until their individual pages are ready */
.area-city-list li{padding:6px 7px;font-size:13px;font-weight:700;line-height:1.38}
.area-city-link{display:block;min-width:0;color:#254f70;font-size:inherit;font-weight:750;line-height:inherit;text-decoration:underline;text-decoration-style:dotted;text-decoration-color:#b4d2e3;text-decoration-thickness:1px;text-underline-offset:3px;overflow-wrap:anywhere;cursor:pointer;transition:color .16s ease,text-decoration-color .16s ease}
.area-city-link:hover,.area-city-link:focus-visible{color:#087fc3;text-decoration-color:#087fc3}
.area-city-dot{width:6px;height:6px}
@media(max-width:800px){.area-city-list li{font-size:13px;padding:6px 5px}}
@media(max-width:620px){.area-city-list li{font-size:13px;line-height:1.4;padding:6px 4px}}
@media(max-width:360px){.area-city-list li{font-size:12.5px}}
"""

GALLERY_JS = r"""
(function(){
  'use strict';
  var root=document.getElementById('equipment-gallery');
  if(!root)return;
  var viewport=root.querySelector('.gallery-viewport');
  var track=root.querySelector('.gallery-track');
  var slides=Array.prototype.slice.call(root.querySelectorAll('.gallery-slide'));
  var prev=root.querySelector('.gallery-prev');
  var next=root.querySelector('.gallery-next');
  var counter=root.querySelector('.gallery-current');
  var progress=root.querySelector('.gallery-progress-fill');
  var current=0;
  var visible=1;
  var suppressClickUntil=0;

  var modal=document.getElementById('gallery-lightbox');
  var modalImage=modal.querySelector('.gallery-lightbox-image');
  var modalCounter=modal.querySelector('.gallery-lightbox-counter');
  var modalClose=modal.querySelector('.gallery-lightbox-close');
  var modalPrev=modal.querySelector('.gallery-lightbox-prev');
  var modalNext=modal.querySelector('.gallery-lightbox-next');
  var modalStage=modal.querySelector('.gallery-lightbox-stage');
  var modalIndex=0;
  var returnFocus=null;
  var previousOverflow='';

  function visibleCount(){
    if(window.matchMedia('(max-width: 620px)').matches)return 1;
    if(window.matchMedia('(max-width: 900px)').matches)return 2;
    return 3;
  }
  function gapSize(){
    var value=parseFloat(window.getComputedStyle(track).columnGap||window.getComputedStyle(track).gap);
    return Number.isFinite(value)?value:14;
  }
  function stepSize(){
    var first=slides[0];
    return first?first.getBoundingClientRect().width+gapSize():0;
  }
  function maxIndex(){return Math.max(0,slides.length-visible);}
  function render(animate){
    visible=visibleCount();
    current=Math.max(0,Math.min(current,maxIndex()));
    track.style.transition=animate===false?'none':'';
    track.style.transform='translate3d('+(-current*stepSize())+'px,0,0)';
    if(animate===false){
      void track.offsetWidth;
      track.style.transition='';
    }
    prev.disabled=current<=0;
    next.disabled=current>=maxIndex();
    counter.textContent=String(current+1).padStart(2,'0')+' / '+String(slides.length).padStart(2,'0');
    progress.style.width=(Math.min(100,((current+visible)/slides.length)*100))+'%';
    track.setAttribute('aria-label','Фотографии '+(current+1)+'–'+Math.min(slides.length,current+visible)+' из '+slides.length);
  }
  prev.addEventListener('click',function(){current--;render(true);});
  next.addEventListener('click',function(){current++;render(true);});

  slides.forEach(function(slide){
    slide.addEventListener('click',function(event){
      if(Date.now()<suppressClickUntil){event.preventDefault();event.stopPropagation();return;}
      openModal(parseInt(slide.getAttribute('data-gallery-index'),10)||0);
    });
  });

  var pointer=null,startX=0,startY=0,baseX=0,dragMoved=false;
  viewport.addEventListener('pointerdown',function(event){
    if(event.pointerType==='mouse'&&event.button!==0)return;
    pointer=event.pointerId;startX=event.clientX;startY=event.clientY;
    baseX=-current*stepSize();dragMoved=false;
    track.style.transition='none';
    viewport.classList.add('is-dragging');
    try{viewport.setPointerCapture(event.pointerId);}catch(ignore){}
  });
  viewport.addEventListener('pointermove',function(event){
    if(pointer!==event.pointerId)return;
    var dx=event.clientX-startX,dy=event.clientY-startY;
    if(Math.abs(dx)>6&&Math.abs(dx)>Math.abs(dy)){
      dragMoved=true;
      event.preventDefault();
      track.style.transform='translate3d('+(baseX+dx)+'px,0,0)';
    }
  });
  function finishMainDrag(event){
    if(pointer!==event.pointerId)return;
    var dx=event.clientX-startX,dy=event.clientY-startY;
    if(dragMoved&&Math.abs(dx)>Math.abs(dy)){
      var threshold=Math.max(42,stepSize()*0.16);
      if(dx < -threshold)current++;
      else if(dx > threshold)current--;
      suppressClickUntil=Date.now()+350;
    }
    pointer=null;
    viewport.classList.remove('is-dragging');
    render(true);
  }
  viewport.addEventListener('pointerup',finishMainDrag);
  viewport.addEventListener('pointercancel',finishMainDrag);

  function modalRender(direction){
    var slide=slides[modalIndex];
    if(direction){
      modalImage.style.transition='none';
      modalImage.style.transform='translateX('+(direction>0?28:-28)+'px)';
    }else{
      modalImage.style.transition='';
      modalImage.style.transform='translateX(0)';
    }
    modalImage.src=slide.getAttribute('data-full-src');
    modalImage.alt=slide.querySelector('img').alt;
    modalCounter.textContent=String(modalIndex+1).padStart(2,'0')+' / '+String(slides.length).padStart(2,'0');
    if(direction){
      window.requestAnimationFrame(function(){
        modalImage.style.transition='transform .28s ease,opacity .28s ease';
        modalImage.style.transform='translateX(0)';
      });
    }
  }
  function openModal(index){
    modalIndex=Math.max(0,Math.min(slides.length-1,index));
    returnFocus=document.activeElement;
    previousOverflow=document.body.style.overflow;
    document.body.style.overflow='hidden';
    modal.hidden=false;
    modalRender(0);
    modalClose.focus();
  }
  function closeModal(){
    modal.hidden=true;
    document.body.style.overflow=previousOverflow;
    modalImage.removeAttribute('src');
    if(returnFocus&&typeof returnFocus.focus==='function')returnFocus.focus();
  }
  function modalMove(direction){
    modalIndex=(modalIndex+direction+slides.length)%slides.length;
    modalRender(direction);
  }
  modalClose.addEventListener('click',closeModal);
  modalPrev.addEventListener('click',function(){modalMove(-1);});
  modalNext.addEventListener('click',function(){modalMove(1);});
  modal.addEventListener('click',function(event){if(event.target===modal)closeModal();});
  document.addEventListener('keydown',function(event){
    if(modal.hidden)return;
    if(event.key==='Escape'){event.preventDefault();closeModal();}
    else if(event.key==='ArrowLeft'){event.preventDefault();modalMove(-1);}
    else if(event.key==='ArrowRight'){event.preventDefault();modalMove(1);}
  });

  var modalPointer=null,modalStartX=0,modalStartY=0,modalMoved=false;
  modalStage.addEventListener('pointerdown',function(event){
    if(event.target.closest('button'))return;
    if(event.pointerType==='mouse'&&event.button!==0)return;
    modalPointer=event.pointerId;modalStartX=event.clientX;modalStartY=event.clientY;modalMoved=false;
    try{modalStage.setPointerCapture(event.pointerId);}catch(ignore){}
  });
  modalStage.addEventListener('pointermove',function(event){
    if(modalPointer!==event.pointerId)return;
    var dx=event.clientX-modalStartX,dy=event.clientY-modalStartY;
    if(Math.abs(dx)>7&&Math.abs(dx)>Math.abs(dy)){
      modalMoved=true;
      event.preventDefault();
      modalImage.style.transition='none';
      modalImage.style.transform='translateX('+dx+'px)';
    }
  });
  function finishModalDrag(event){
    if(modalPointer!==event.pointerId)return;
    var dx=event.clientX-modalStartX,dy=event.clientY-modalStartY;
    if(modalMoved&&Math.abs(dx)>Math.abs(dy)&&Math.abs(dx)>55){
      modalMove(dx<0?1:-1);
    }else{
      modalImage.style.transition='transform .28s ease';
      modalImage.style.transform='translateX(0)';
    }
    modalPointer=null;
  }
  modalStage.addEventListener('pointerup',finishModalDrag);
  modalStage.addEventListener('pointercancel',finishModalDrag);

  root.querySelectorAll('.area-city-link').forEach(function(link){
    link.addEventListener('click',function(event){event.preventDefault();});
  });
  window.addEventListener('resize',function(){render(false);});
  render(false);
})();
"""

def request_bytes(url: str, max_bytes: int = 20 * 1024 * 1024) -> tuple[bytes, str]:
    host = urlsplit(url).hostname
    if host not in {"promskupka.ru", "www.promskupka.ru"}:
        raise RuntimeError(f"Refusing legacy image URL outside old website: {host}")
    req = urllib.request.Request(url, headers={"User-Agent":"Mozilla/5.0 (compatible; PromSkupkaGallery/1.0)"})
    with urllib.request.urlopen(req, timeout=45) as response:
        ctype = response.headers.get("Content-Type","")
        data = response.read(max_bytes + 1)
        if len(data) > max_bytes:
            raise RuntimeError(f"Legacy asset exceeds size limit: {url}")
        if response.status != 200:
            raise RuntimeError(f"Legacy asset HTTP status {response.status}: {url}")
        return data, ctype

def main() -> int:
    artifacts = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
    artifacts.mkdir(parents=True, exist_ok=True)
    api = SiteFilesApiClient.from_environment()

    # Preflight and exact live target snapshot. No site write before every source image passes validation.
    handler = api.handler_capabilities()
    ping = api.ping()
    capabilities = api.capabilities(refresh=True)
    features = capabilities.get("features", {}) if isinstance(capabilities,dict) else {}
    if not isinstance(features,dict):
        features = {}
    if not isinstance(ping,dict):
        raise RuntimeError("Site Files API is unavailable; no site changes attempted.")
    if features.get("resumable_upload") is not True:
        raise RuntimeError("Site Handler does not advertise resumable upload; no site changes attempted.")

    current = api.read_bytes("index.html")
    current_sha = hashlib.sha256(current).hexdigest()
    (artifacts/"index-before.html").write_bytes(current)
    if current_sha != EXPECTED_INDEX_SHA256:
        raise RuntimeError(f"Live index conflict: expected {EXPECTED_INDEX_SHA256}, got {current_sha}. No site write attempted.")
    current_html = current.decode("utf-8-sig")
    nom_anchor = '<section class="nomenclature-section" id="nomenclature">'
    if current_html.count(nom_anchor) != 1 or current_html.count('id="geography"') != 1:
        raise RuntimeError("Expected existing nomenclature and geography anchors were not found exactly once.")
    if 'id="equipment-gallery"' in current_html:
        raise RuntimeError("Equipment gallery already exists; duplicate insertion stopped.")

    # Find the exact gallery container that follows the legacy heading.
    page_raw, page_type = request_bytes(LEGACY_URL, max_bytes=20*1024*1024)
    if "html" not in page_type.lower():
        raise RuntimeError(f"Legacy website did not return HTML: {page_type}")
    page = page_raw.decode("utf-8",errors="replace")
    parser = TreeParser()
    parser.feed(page)
    heading_nodes = [
        node for node in parser.root.descendants()
        if node.tag in {"h2","h3","h4"}
        and GALLERY_HEADING in re.sub(r"\s+"," ",node.text()).casefold()
    ]
    if not heading_nodes:
        raise RuntimeError("Legacy gallery heading was not found.")
    heading_parent = heading_nodes[0].parent
    if heading_parent is None or heading_parent.parent is None:
        raise RuntimeError("Cannot locate legacy gallery sibling container.")
    tabs = next((node for node in heading_parent.parent.children if node.tag=="div" and node.attrs.get("id")=="tabs_portfolio"),None)
    if tabs is None:
        raise RuntimeError("Cannot locate the legacy #tabs_portfolio block after the examples heading.")
    portfolio = next((node for node in tabs.descendants("div") if "portfolio_main" in node.attrs.get("class","").split()),None)
    if portfolio is None:
        raise RuntimeError("Cannot locate the legacy portfolio_main photo gallery.")

    pairs=[]
    for block in portfolio.descendants("div"):
        if "block" not in block.attrs.get("class","").split():
            continue
        anchor=next((x for x in block.descendants("a") if x.attrs.get("href")),None)
        image=next((x for x in block.descendants("img") if x.attrs.get("src")),None)
        if not anchor or not image:
            continue
        full_url=urljoin(LEGACY_URL,anchor.attrs["href"])
        preview_url=urljoin(LEGACY_URL,image.attrs["src"])
        full_name=Path(urlsplit(full_url).path).name
        preview_name=Path(urlsplit(preview_url).path).name
        if not re.fullmatch(r"ph_\d+\.jpg",full_name) or not re.fullmatch(r"ph_\d+_preview\.jpg",preview_name):
            raise RuntimeError(f"Unexpected legacy gallery file naming: {full_name} / {preview_name}")
        if preview_name != full_name.replace(".jpg","_preview.jpg"):
            raise RuntimeError(f"Preview/full source mismatch: {full_name} / {preview_name}")
        pairs.append((full_url,preview_url))
    if len(pairs)!=18:
        raise RuntimeError(f"Expected 18 examples gallery photo pairs, found {len(pairs)}.")

    # Download original-resolution files for the lightbox and legacy previews for the slider.
    gallery_dir=artifacts/"gallery-assets"
    gallery_dir.mkdir(parents=True,exist_ok=True)
    local_assets=[]
    source_summary=[]
    for number,(full_url,preview_url) in enumerate(pairs,start=1):
        full_data,full_type=request_bytes(full_url)
        preview_data,preview_type=request_bytes(preview_url)
        if not full_type.lower().startswith("image/jpeg") or not preview_type.lower().startswith("image/jpeg"):
            raise RuntimeError(f"Gallery photo {number} is not served as JPEG.")
        if not full_data.startswith(b"\xff\xd8\xff") or not preview_data.startswith(b"\xff\xd8\xff"):
            raise RuntimeError(f"Gallery photo {number} failed JPEG signature validation.")
        if len(full_data)<2048 or len(preview_data)<512:
            raise RuntimeError(f"Gallery photo {number} is unexpectedly small.")
        full_name=f"equipment-{number:02d}-full.jpg"
        preview_name=f"equipment-{number:02d}-preview.jpg"
        full_path=gallery_dir/full_name
        preview_path=gallery_dir/preview_name
        full_path.write_bytes(full_data)
        preview_path.write_bytes(preview_data)
        local_assets.extend([
            {"remote":f"assets/equipment-gallery/{full_name}","local":full_path,"sha256":hashlib.sha256(full_data).hexdigest(),"bytes":len(full_data),"kind":"full","number":number},
            {"remote":f"assets/equipment-gallery/{preview_name}","local":preview_path,"sha256":hashlib.sha256(preview_data).hexdigest(),"bytes":len(preview_data),"kind":"preview","number":number},
        ])
        source_summary.append({
            "number":number,"legacy_full_url":full_url,"legacy_preview_url":preview_url,
            "full_bytes":len(full_data),"preview_bytes":len(preview_data)
        })
    if len(local_assets)!=36:
        raise RuntimeError("The complete set of 36 local gallery assets was not prepared.")

    # Replace the 76 plain-text city names with disabled link placeholders.
    city_names=[]
    def city_link(match):
        name=html.unescape(match.group(1).strip())
        city_names.append(name)
        escaped=html.escape(name,quote=True)
        return (
            '<li><span class="area-city-dot" aria-hidden="true"></span>'
            f'<a class="area-city-link" href="#geography" data-city="{escaped}" '
            'aria-disabled="true" title="Ссылка на страницу города будет добавлена позже">'
            f'{html.escape(name)}</a></li>'
        )
    after_html,city_replacements=CITY_PATTERN.subn(city_link,current_html)
    if city_replacements!=76 or len(city_names)!=76 or len(set(city_names))!=76:
        raise RuntimeError(f"City placeholder transformation failed: replaced={city_replacements}, unique={len(set(city_names))}.")
    (artifacts/"city-links-audit.json").write_text(json.dumps({
        "replaced_city_items":city_replacements,"unique_city_names":len(set(city_names)),
        "font_size_desktop_px":13,"font_size_mobile_px":13,
        "href_placeholder":"#geography","aria_disabled":True
    },ensure_ascii=False,indent=2),encoding="utf-8")

    image_cards=[]
    for number in range(1,19):
        full=f"/assets/equipment-gallery/equipment-{number:02d}-full.jpg"
        preview=f"/assets/equipment-gallery/equipment-{number:02d}-preview.jpg"
        image_cards.append(
            f'<button class="gallery-slide" type="button" data-gallery-index="{number-1}" data-full-src="{full}" '
            f'aria-label="Открыть фотографию оборудования {number:02d} в увеличенном виде">'
            f'<span class="gallery-image-frame"><img src="{preview}" alt="Пример выкупаемого промышленного оборудования, фотография {number:02d}" '
            f'width="640" height="480" loading="{"eager" if number<=3 else "lazy"}" decoding="async" draggable="false"></span>'
            f'<span class="gallery-slide-label">ПРИМЕР РАБОТЫ <span>{number:02d} / 18</span></span></button>'
        )
    gallery_section = """
<section class="equipment-gallery-section" id="equipment-gallery" aria-labelledby="gallery-title">
  <div class="wrap">
    <div class="gallery-heading">
      <p class="gallery-kicker">Фотографии с объектов</p>
      <h2 id="gallery-title">Примеры выкупаемого оборудования</h2>
      <p>Реальные фотографии из галереи прежнего сайта. Листайте ленту, чтобы посмотреть примеры, и нажмите на изображение для просмотра в полном размере.</p>
    </div>
    <div class="gallery-carousel">
      <button class="gallery-arrow gallery-prev" type="button" aria-label="Предыдущие фотографии" disabled>
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M19 12H5M11 18l-6-6 6-6"/></svg>
      </button>
      <div class="gallery-viewport" tabindex="0" role="region" aria-label="Карусель примеров выкупаемого оборудования">
        <div class="gallery-track">
""" + "\n".join(image_cards) + """
        </div>
      </div>
      <button class="gallery-arrow gallery-next" type="button" aria-label="Следующие фотографии">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6"/></svg>
      </button>
    </div>
    <div class="gallery-footer" aria-live="polite">
      <span class="gallery-counter gallery-current">01 / 18</span>
      <span class="gallery-progress"><span class="gallery-progress-fill"></span></span>
    </div>
  </div>
</section>
<div class="gallery-lightbox" id="gallery-lightbox" hidden role="dialog" aria-modal="true" aria-label="Увеличенный просмотр фотографий оборудования">
  <button class="gallery-lightbox-close" type="button" aria-label="Закрыть просмотр">×</button>
  <div class="gallery-lightbox-inner">
    <div class="gallery-lightbox-top"><span>ПРИМЕРЫ ВЫКУПАЕМОГО ОБОРУДОВАНИЯ</span><small>ПЕРЕЛИСТЫВАЙТЕ СТРЕЛКАМИ ИЛИ ПЕРЕТЯГИВАНИЕМ</small></div>
    <div class="gallery-lightbox-stage">
      <button class="gallery-lightbox-nav gallery-lightbox-prev" type="button" aria-label="Предыдущая фотография">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M19 12H5M11 18l-6-6 6-6"/></svg>
      </button>
      <img class="gallery-lightbox-image" alt="" draggable="false">
      <button class="gallery-lightbox-nav gallery-lightbox-next" type="button" aria-label="Следующая фотография">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6"/></svg>
      </button>
    </div>
    <div class="gallery-lightbox-bottom gallery-lightbox-counter" aria-live="polite">01 / 18</div>
  </div>
</div>
"""
    style_anchor="</style>"
    script_anchor="</body>"
    if after_html.count(style_anchor)!=1 or after_html.count(script_anchor)!=1:
        raise RuntimeError("Expected unique style/body closing anchors.")
    if after_html.count(nom_anchor)!=1:
        raise RuntimeError("Nomenclature insertion anchor became ambiguous.")
    after_html=after_html.replace(style_anchor,GALLERY_CSS+"\n"+style_anchor,1)
    after_html=after_html.replace(nom_anchor,gallery_section+"\n"+nom_anchor,1)
    after_html=after_html.replace(script_anchor,"<script>\n"+GALLERY_JS+"\n</script>\n"+script_anchor,1)

    new_sha=hashlib.sha256(after_html.encode("utf-8")).hexdigest()
    new_path=artifacts/"index-after.html"
    new_path.write_text(after_html,encoding="utf-8")
    if not (after_html.index('id="equipment-gallery"') < after_html.index('id="nomenclature"') < after_html.index('id="geography"') < after_html.index('id="process"')):
        raise RuntimeError("Required gallery/nomenclature/geography/process section order is incorrect.")
    if after_html.count('class="gallery-slide"')!=18:
        raise RuntimeError("Generated gallery slide count is not exactly 18.")
    if after_html.count('class="area-city-link"')!=76:
        raise RuntimeError("Generated city link placeholder count is not exactly 76.")

    # Guard against overwriting any pre-existing gallery file.
    if api.exists("assets/equipment-gallery"):
        raise RuntimeError("assets/equipment-gallery already exists; preserving existing content and stopping before image upload.")
    for item in local_assets:
        if api.exists(item["remote"]):
            raise RuntimeError(f"Gallery target already exists: {item['remote']}; no existing image will be overwritten.")

    # Upload only new gallery assets. Each file is verified by its server SHA-256.
    api.mkdir("assets/equipment-gallery",parents=True)
    uploaded=[]
    for item in local_assets:
        result=api.upload_file(item["remote"],item["local"],overwrite=False)
        server_hash=api.hash(item["remote"])
        if server_hash.get("sha256")!=item["sha256"] or server_hash.get("size")!=item["bytes"]:
            raise RuntimeError(f"Uploaded image failed SHA/size check: {item['remote']}")
        uploaded.append({
            "path":item["remote"],"sha256":item["sha256"],"bytes":item["bytes"],
            "upload_committed":result.get("committed"),"kind":item["kind"],"number":item["number"]
        })

    # Upload index.html with an exact target-hash guard; Site Handler automatically creates a private backup.
    upload=api.upload_file(
        "index.html",new_path,overwrite=True,
        expected_target_sha256=EXPECTED_INDEX_SHA256
    )
    server_index_hash=api.hash("index.html")
    readback=api.read_bytes("index.html")
    readback_hash=hashlib.sha256(readback).hexdigest()
    if readback_hash!=new_sha or server_index_hash.get("sha256")!=new_sha:
        raise RuntimeError(
            f"Published index verification failed: expected {new_sha}, raw={readback_hash}, api={server_index_hash.get('sha256')}"
        )
    (artifacts/"index-published.html").write_bytes(readback)

    deploy_report={
        "status":"published",
        "file":"index.html",
        "before_sha256":current_sha,
        "after_sha256":new_sha,
        "before_bytes":len(current),
        "after_bytes":len(readback),
        "private_backup":upload.get("backup") or upload.get("backup_id") or upload.get("backup_path"),
        "index_upload":{k:v for k,v in upload.items() if k not in {"content","content_base64"}},
        "gallery_images":len(uploaded),
        "gallery_photos":18,
        "city_links":city_replacements,
        "all_city_links_are_placeholders":True,
        "database_modified":False
    }
    (artifacts/"gallery-cities-deployment-report.json").write_text(json.dumps(deploy_report,ensure_ascii=False,indent=2),encoding="utf-8")
    (artifacts/"gallery-source-images.json").write_text(json.dumps(source_summary,ensure_ascii=False,indent=2),encoding="utf-8")
    (artifacts/"gallery-upload-manifest.json").write_text(json.dumps(uploaded,ensure_ascii=False,indent=2),encoding="utf-8")

    # Verify actual rendered page and interactions in Google Chrome.
    from playwright.sync_api import sync_playwright
    viewports={"desktop":{"width":1440,"height":1100},"tablet":{"width":820,"height":1100},"mobile":{"width":390,"height":844}}
    qa={"status":"passed","expected_gallery_photos":18,"expected_city_links":76,"viewports":{}}
    with sync_playwright() as p:
        chrome_path=os.path.join(os.environ.get("ProgramFiles",r"C:\Program Files"),"Google","Chrome","Application","chrome.exe")
        browser=p.chromium.launch(executable_path=chrome_path,headless=True)
        for name,viewport in viewports.items():
            page=browser.new_page(viewport=viewport,device_scale_factor=1)
            response=page.goto("https://prom-skupka.ru/?gallery-qa=20261206",wait_until="domcontentloaded",timeout=60000)
            page.wait_for_selector("#equipment-gallery .gallery-slide",timeout=30000)
            page.wait_for_timeout(350)
            # Load every preview before inspecting the final gallery render.
            image_load=page.evaluate("""async () => {
              const images=[...document.querySelectorAll('#equipment-gallery .gallery-slide img')];
              images.forEach(img=>img.loading='eager');
              await Promise.all(images.map(img=>img.decode().catch(()=>null)));
              return images.map(img=>({src:img.getAttribute('src'),complete:img.complete,naturalWidth:img.naturalWidth,naturalHeight:img.naturalHeight}));
            }""")
            page.wait_for_timeout(150)
            info=page.evaluate("""() => {
              const gallery=document.querySelector('#equipment-gallery');
              const slider=gallery.querySelector('.gallery-viewport');
              const slides=[...gallery.querySelectorAll('.gallery-slide')];
              const cities=[...document.querySelectorAll('#geography .area-city-link')];
              const visible=innerWidth<=620?1:(innerWidth<=900?2:3);
              const first=slides[0];
              const styles=getComputedStyle(first);
              return {
                galleryTitle:gallery.querySelector('h2')?.textContent.trim(),
                photoCount:slides.length,
                loadedThumbs:slides.filter(s=>{const i=s.querySelector('img');return i.complete&&i.naturalWidth>0;}).length,
                visiblePerView:visible,
                slideWidth:first.getBoundingClientRect().width,
                sliderViewportWidth:slider.getBoundingClientRect().width,
                trackGap:getComputedStyle(gallery.querySelector('.gallery-track')).gap,
                gallerySectionOrder:gallery.compareDocumentPosition(document.querySelector('#nomenclature')) & Node.DOCUMENT_POSITION_FOLLOWING,
                cityLinks:cities.length,
                citiesArePlaceholders:cities.every(a=>a.getAttribute('href')==='#geography'&&a.getAttribute('aria-disabled')==='true'&&!!a.dataset.city),
                cityFontSizes:[...new Set(cities.map(a=>getComputedStyle(a).fontSize))],
                sliderBoxShadow:styles.boxShadow,
                imageBoxShadow:getComputedStyle(first.querySelector('img')).boxShadow,
                arrowBoxShadow:getComputedStyle(gallery.querySelector('.gallery-next')).boxShadow,
                horizontalOverflow:document.documentElement.scrollWidth>innerWidth,
                scrollWidth:document.documentElement.scrollWidth,
                viewportWidth:innerWidth
              };
            }""")
            issues=[]
            if response is None or response.status!=200:issues.append("Page did not return HTTP 200")
            if info["photoCount"]!=18 or info["loadedThumbs"]!=18:issues.append("Not all 18 preview images loaded")
            if info["cityLinks"]!=76 or not info["citiesArePlaceholders"]:issues.append("City placeholder links are missing or active")
            if any(float(x.replace("px",""))<12.5 for x in info["cityFontSizes"]):issues.append("City link font is still too small")
            if info["visiblePerView"] not in (1,2,3):issues.append("Unexpected visible slide count")
            if info["sliderBoxShadow"]!="none" or info["imageBoxShadow"]!="none" or info["arrowBoxShadow"]!="none":issues.append("Gallery contains a box shadow")
            if info["horizontalOverflow"]:issues.append("Horizontal page overflow")
            screenshot=artifacts/f"gallery-{name}.png"
            page.screenshot(path=str(screenshot),full_page=True,animations="disabled")

            # Main carousel arrow and pointer drag.
            page.locator("#equipment-gallery .gallery-next").click()
            page.wait_for_timeout(520)
            after_arrow=page.locator("#equipment-gallery .gallery-current").inner_text()
            rect=page.locator("#equipment-gallery .gallery-viewport").bounding_box()
            sx=rect["x"]+rect["width"]*.72
            sy=rect["y"]+rect["height"]*.48
            page.mouse.move(sx,sy)
            page.mouse.down()
            page.mouse.move(sx-min(150,rect["width"]*.45),sy,steps=8)
            page.mouse.up()
            page.wait_for_timeout(520)
            after_drag=page.locator("#equipment-gallery .gallery-current").inner_text()
            if after_arrow!="02 / 18" or after_drag!="03 / 18":
                issues.append(f"Main slider navigation failed: arrow={after_arrow}, drag={after_drag}")

            # Open a photo, navigate in the enlarged view with an arrow and drag, then close.
            page.locator("#equipment-gallery .gallery-slide").first.click()
            page.wait_for_selector("#gallery-lightbox:not([hidden])",timeout=5000)
            initial_modal=page.locator(".gallery-lightbox-counter").inner_text()
            modal_img_src=page.locator(".gallery-lightbox-image").get_attribute("src")
            page.locator(".gallery-lightbox-next").click()
            page.wait_for_timeout(320)
            after_modal_arrow=page.locator(".gallery-lightbox-counter").inner_text()
            mrect=page.locator(".gallery-lightbox-stage").bounding_box()
            mx=mrect["x"]+mrect["width"]*.72
            my=mrect["y"]+mrect["height"]*.5
            page.mouse.move(mx,my)
            page.mouse.down()
            page.mouse.move(mx-min(190,mrect["width"]*.42),my,steps=8)
            page.mouse.up()
            page.wait_for_timeout(380)
            after_modal_drag=page.locator(".gallery-lightbox-counter").inner_text()
            if initial_modal!="01 / 18" or after_modal_arrow!="02 / 18" or after_modal_drag!="03 / 18":
                issues.append(f"Lightbox navigation failed: initial={initial_modal}, arrow={after_modal_arrow}, drag={after_modal_drag}")
            if modal_img_src is None or "-full.jpg" not in modal_img_src:
                issues.append("Lightbox did not open the full-size original image")
            page.locator(".gallery-lightbox-close").click()
            if page.locator("#gallery-lightbox").is_visible():
                issues.append("Lightbox close button failed")
            qa["viewports"][name]={
                "httpStatus":response.status if response else None,
                "result":info,
                "imageLoads":image_load,
                "mainArrow":"02 / 18" if after_arrow=="02 / 18" else after_arrow,
                "mainDrag":after_drag,
                "lightboxInitial":initial_modal,
                "lightboxOriginalImage":modal_img_src,
                "lightboxArrow":after_modal_arrow,
                "lightboxDrag":after_modal_drag,
                "issues":issues,
                "screenshot":screenshot.name
            }
            page.close()
        browser.close()
    failed=[name for name,result in qa["viewports"].items() if result["issues"]]
    if failed:
        qa["status"]="needs_review"
        qa["failed_viewports"]=failed
    (artifacts/"gallery-cities-browser-qa.json").write_text(json.dumps(qa,ensure_ascii=False,indent=2),encoding="utf-8")
    print("GALLERY_CITIES_DEPLOYMENT=SUCCESS")
    print(json.dumps(deploy_report,ensure_ascii=False,indent=2))
    print("GALLERY_CITIES_BROWSER_QA="+qa["status"].upper())
    print(json.dumps(qa,ensure_ascii=False,indent=2))
    return 0 if qa["status"]=="passed" else 1

if __name__=="__main__":
    raise SystemExit(main())
