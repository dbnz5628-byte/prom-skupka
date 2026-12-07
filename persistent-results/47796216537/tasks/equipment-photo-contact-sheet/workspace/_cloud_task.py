from __future__ import annotations
import io, os, sys
from pathlib import Path
from PIL import Image, ImageOps, ImageDraw, ImageFont
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
thumbs=[]
for i in range(1,19):
    path=f"assets/equipment-gallery/equipment-{i:02d}-preview.jpg"
    raw=api.read_bytes(path)
    im=Image.open(io.BytesIO(raw)).convert("RGB")
    im.thumbnail((260,165))
    canvas=Image.new("RGB",(280,205),"white")
    x=(280-im.width)//2; y=8+(165-im.height)//2
    canvas.paste(im,(x,y))
    d=ImageDraw.Draw(canvas)
    d.text((10,180),f"#{i:02d}  {path.split('/')[-1]}",fill=(25,35,45))
    thumbs.append(canvas)
sheet=Image.new("RGB",(280*3,205*6),(235,239,243))
for n,im in enumerate(thumbs):
    sheet.paste(im,((n%3)*280,(n//3)*205))
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
sheet.save(out/"equipment-photo-contact-sheet.jpg",quality=88,optimize=True)
print({"photos_checked":len(thumbs),"contact_sheet_size":sheet.size,"saved":"equipment-photo-contact-sheet.jpg"})
print("TASK_FINISHED")
