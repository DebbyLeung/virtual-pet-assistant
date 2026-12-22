"""Santa-row repair: edited sheets have Santa hat ONLY (lace hairband removed).
Extract bottom row, chroma-key, align each rabbit's bbox to the previous
variant's bbox so swapping head/body never shifts her, overwrite assets."""
import numpy as np, os
from PIL import Image
SRC=os.path.dirname(os.path.abspath(__file__)); OUT=os.path.join(SRC,"..","client","src","assets")
SHEETS={
 "main":"media-generation-edit-this-3x3-character-sprite-0-447ac914-8f49-453a-847f-903748556846.webp",
 "pet":"media-generation-edit-this-3x3-character-sprite-0-b6d8d8d5-128a-4dee-941d-0ad97ce32707.webp",
 "feed":"media-generation-edit-this-3x3-character-sprite-0-06e1adf6-3cc9-4f7a-a46f-d13d78110210.webp",
 "reminder":"media-generation-edit-this-3x3-character-sprite-0-3265baf3-e08d-4df0-9187-51bbf044e37e.webp",
}
BODIES=["none","scarf","carrot"]
def key(im):
    a=np.asarray(im.convert("RGB")).astype(np.int16); r,g,b=a[...,0],a[...,1],a[...,2]
    m=np.minimum(r,b)-g; alpha=np.clip((110-m)/70.0,0,1)
    rgb=a.astype(np.float32); spill=(alpha>0)&(alpha<1)
    excess=np.maximum(0,np.minimum(r,b)-g-30)
    rgb[...,0]-=np.where(spill,excess*0.8,0); rgb[...,2]-=np.where(spill,excess*0.8,0)
    return Image.fromarray(np.dstack([np.clip(rgb,0,255),alpha*255]).astype(np.uint8),"RGBA")
for pose,fname in SHEETS.items():
    sheet=Image.open(os.path.join(SRC,fname)).convert("RGB"); w,h=sheet.size; cw,ch=w//3,h//3
    for c,body in enumerate(BODIES):
        cell=key(sheet.crop((c*cw,2*ch,(c+1)*cw,3*ch)))
        path=os.path.join(OUT,f"mochi-{pose}-santa-{body}.webp")
        old=Image.open(path).convert("RGBA"); ob=old.getchannel("A").getbbox(); nb=cell.getchannel("A").getbbox()
        rabbit=cell.crop(nb)
        # fit into old bbox preserving aspect, centered horizontally, feet aligned
        ow,oh=ob[2]-ob[0],ob[3]-ob[1]
        scale=min(ow/rabbit.width,oh/rabbit.height)
        rabbit=rabbit.resize((round(rabbit.width*scale),round(rabbit.height*scale)),Image.LANCZOS)
        canvas=Image.new("RGBA",old.size,(0,0,0,0))
        canvas.alpha_composite(rabbit,(ob[0]+(ow-rabbit.width)//2,ob[3]-rabbit.height))
        canvas.save(path,quality=90); print(path,canvas.size,"oldbbox",ob,"newbbox",canvas.getchannel("A").getbbox())
print("done")
