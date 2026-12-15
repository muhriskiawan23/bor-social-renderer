import argparse, json, subprocess, tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import numpy as np

W,H,FPS=1080,1920,30
FONT='/usr/share/fonts/truetype/lato/Lato-Bold.ttf'
REG='/usr/share/fonts/truetype/lato/Lato-Regular.ttf'
def run(args): subprocess.run(args,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
def font(size,bold=True): return ImageFont.truetype(FONT if bold else REG,size)
def paste_asset(im,path,box):
    x,y,w,h=box
    with Image.open(path) as src: a=src.convert('RGBA')
    a.thumbnail((w,h),Image.Resampling.LANCZOS)
    im.paste(a,(x+(w-a.width)//2,y+(h-a.height)//2),a)
def wrapped(draw,txt,f,maxw):
    lines=[]; cur=''
    for word in txt.split():
        test=(cur+' '+word).strip()
        if cur and draw.textlength(test,font=f)>maxw: lines.append(cur);cur=word
        else: cur=test
    return lines+[cur]
def center(draw,txt,y,f,fill,maxw=850,space=14):
    for l in wrapped(draw,txt,f,maxw):
        draw.text((W//2,y),l,font=f,fill=fill,anchor='mt');y+=f.size+space
    return y

def card(c,scene,i,assets):
    # Calculate low-resolution background before upsampling to limit memory.
    yy,xx=np.mgrid[0:480,0:270]; gx=(xx-135)/270; gy=(yy-182.4)/480
    glow=np.exp(-((gx**2)*8+(gy**2)*16)); arr=np.zeros((480,270,3),np.uint8)
    arr[:,:,0]=(3+glow*4).astype('uint8');arr[:,:,1]=(7+glow*22).astype('uint8');arr[:,:,2]=(15+glow*52).astype('uint8')
    im=Image.fromarray(arr).resize((W,H),Image.Resampling.BILINEAR);d=ImageDraw.Draw(im)
    d.rounded_rectangle((78,96,1002,1824),radius=50,outline=(30,61,100),width=2)
    d.text((120,144),'BOR AI',font=font(34),fill='#D9F3FF');d.text((960,148),'0%d / 03'%(i+1),font=font(28),fill='#71B6D7',anchor='rt')
    d.line((120,212,960,212),fill='#204966',width=2)
    logo=assets/'brand-icon.png'
    if i==0:
        paste_asset(im,logo,(280,285,520,520));d=ImageDraw.Draw(im)
        center(d,c['hook'],870,font(76),'#FFFFFF',850,16)
    elif i==1:
        paste_asset(im,logo,(415,305,250,250));d=ImageDraw.Draw(im)
        d.rounded_rectangle((145,650,935,1080),radius=44,fill='#0B1A2F',outline='#2267A0',width=3)
        center(d,c['topic'],730,font(62),'#47DFFF',760)
        center(d,scene['narration'],900,font(39,False),'#D8EBFF',720)
    else:
        paste_asset(im,logo,(220,270,640,640));d=ImageDraw.Draw(im)
        center(d,'getborai.com',985,font(74),'#5CE3FF',850)
    d.rounded_rectangle((118,1325,962,1615),radius=32,fill='#09111F',outline='#25466A',width=2)
    center(d,scene['narration'],1380,font(48),'#F4F8FF',760,12)
    d.text((W//2,1710),'INTELLIGENCE WITHOUT LIMITS',font=font(27),fill='#B9D8EA',anchor='mt')
    return im

def main():
    p=argparse.ArgumentParser();p.add_argument('campaign',type=Path);p.add_argument('assets',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
    c=json.loads(a.campaign.read_text());scenes=c.get('script')
    if c.get('publish') is not False or c.get('source_status')!='snapshot_current' or not isinstance(scenes,list) or len(scenes)!=3: raise ValueError('Unsafe or invalid campaign')
    if not all(isinstance(s,dict) and s.get('scene')==i+1 and s.get('duration_seconds')==5 and isinstance(s.get('narration'),str) and 0<len(s['narration'])<=200 for i,s in enumerate(scenes)): raise ValueError('Invalid scenes')
    if any(not isinstance(c.get(k),str) or not 0<len(c[k])<=200 for k in ('topic','hook')): raise ValueError('Invalid title')
    with tempfile.TemporaryDirectory() as td:
      t=Path(td); seg=[]
      for i,s in enumerate(scenes):
        image=t/f'{i}.png';audio=t/f'{i}.wav';out=t/f'{i}.mp4';card(c,s,i,a.assets).save(image)
        spoken=s['narration'].replace('getborai.com','get bor ai dot com').replace('BOR AI','Bor A I')
        run(['espeak','-v','id','-s','157','-w',str(audio),'--',spoken]); dur=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','default=nk=1:nw=1',str(audio)]))
        speed=max(1,dur/4.65)
        if speed>=2: raise ValueError('Narration does not fit timeline')
        run(['ffmpeg','-y','-v','error','-filter_threads','1','-loop','1','-framerate',str(FPS),'-i',str(image),'-i',str(audio),'-vf','fade=t=in:st=0:d=0.18,fade=t=out:st=4.85:d=0.15,format=yuv420p','-af',f'atempo={speed:.4f},apad','-t','5','-c:v','libx264','-preset','veryfast','-crf','20','-threads','1','-c:a','aac','-ar','48000','-ac','1','-b:a','96k',str(out)])
        seg.append(out)
      (t/'concat.txt').write_text(''.join(f"file '{x}'\n" for x in seg));a.output.parent.mkdir(parents=True,exist_ok=True)
      run(['ffmpeg','-y','-v','error','-f','concat','-safe','0','-i',str(t/'concat.txt'),'-c','copy','-movflags','+faststart',str(a.output)])
if __name__=='__main__':main()
