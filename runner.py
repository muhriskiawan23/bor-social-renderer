"""One-shot private BOR Social Agent renderer. No TikTok or paid AI calls."""
import argparse, hashlib, json, os, re, subprocess, sys, tempfile
from pathlib import Path
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError
from datetime import date, datetime, timedelta, timezone

ROOT = Path(__file__).resolve().parent
BASE = 'https://social.getborai.com/api/renderer/'
LIMIT = 4 * 1024 * 1024
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def verify_brand_assets():
    b=(ROOT/'assets'/'brand-icon.png').read_bytes()
    if hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()!='378a9e7ba1926d11c9fb7ed273925272ce961ec0':
        raise ValueError('Brand asset integrity failure')

def validate_job(job):
    if not isinstance(job,dict) or job.get('publish') is not False or not re.fullmatch(r'bor-tiktok-\d{4}-\d{2}-\d{2}-v1',job.get('id','')): raise ValueError('Invalid job')
    day=datetime.now(timezone(timedelta(hours=7))).date()
    if job.get('day')!=day.isoformat() or job['id']!='bor-tiktok-'+day.isoformat()+'-v1': raise ValueError('Job is not for today WIB')
    if not re.fullmatch(r'[a-f0-9-]{36}',job.get('lease','')): raise ValueError('Invalid lease')
    if datetime.fromisoformat(job['lease_expires_at'].replace('Z','+00:00')) <= datetime.now(timezone.utc): raise ValueError('Expired lease')
    r=job.get('render',{}); expected={'width':1080,'height':1920,'fps':30,'duration_seconds':15,'container':'mp4','video_codec':'h264','audio_codec':'aac'}
    if any(r.get(k)!=v for k,v in expected.items()): raise ValueError('Unexpected render specification')
    c=job.get('campaign',{})
    if c.get('publish') is not False or c.get('source_status')!='snapshot_current' or (c.get('directive') and not c.get('directive_applied')): raise ValueError('Campaign blocked')
    age=(day-date.fromisoformat(c['source_checked_at'])).days
    if not 0<=age<=7: raise ValueError('Source snapshot expired')
    return c

def inspect_video(path):
    if path.stat().st_size>LIMIT: raise ValueError('Video exceeds upload cap')
    report=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(path)],timeout=20))
    streams=report['streams']; v=[x for x in streams if x['codec_type']=='video']; a=[x for x in streams if x['codec_type']=='audio']
    if len(v)!=1 or len(a)!=1 or len(streams)!=2: raise ValueError('Expected exactly one video and one audio stream')
    if (v[0]['codec_name'],v[0]['width'],v[0]['height'],v[0]['r_frame_rate'])!=('h264',1080,1920,'30/1') or a[0]['codec_name']!='aac': raise ValueError('Incorrect media format')
    duration=float(report['format']['duration'])
    if not 14.8<=duration<=15.4 or 'mp4' not in report['format']['format_name']: raise ValueError('Incorrect container or duration')
    subprocess.run(['ffmpeg','-v','error','-xerror','-threads','1','-i',str(path),'-f','null','-'],check=True,timeout=60,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    return {'bytes':path.stat().st_size,'duration':duration,'width':1080,'height':1920,'fps':30,'video':'h264','audio':'aac'}

def render(c,out):
    verify_brand_assets()
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'campaign.json'; p.write_text(json.dumps(c,ensure_ascii=False),encoding='utf-8')
        subprocess.run([sys.executable,str(ROOT/'render_campaign.py'),str(p),str(ROOT/'assets'),str(out)],check=True,timeout=240,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    return inspect_video(out)

def api(token,path,body=b'',headers=None):
    request=Request(BASE+path,data=body,method='POST',headers={'Authorization':'Bearer '+token,**(headers or {})})
    with build_opener(NoRedirect()).open(request,timeout=30) as res:
        data=res.read(65537)
        if len(data)>65536: raise ValueError('Response too large')
        return json.loads(data)

def main():
    p=argparse.ArgumentParser();p.add_argument('--test-campaign',type=Path);p.add_argument('--output',type=Path);a=p.parse_args()
    if a.test_campaign:
        if not a.output: p.error('--output required for offline testing')
        print(json.dumps(render(json.loads(a.test_campaign.read_text()),a.output))); return
    token=os.environ.get('SOCIAL_RENDERER_TOKEN','')
    if len(token)<32: raise SystemExit('Dedicated renderer token is missing; no network request made.')
    verify_brand_assets()
    result=api(token,'claim')
    if result.get('status')!=200 or 'job' not in result: raise ValueError('Unexpected claim response')
    job=result['job']
    if job is None: print('No eligible job.');return
    c=validate_job(job)
    with tempfile.TemporaryDirectory() as td:
        out=Path(td)/'review.mp4'; report=render(c,out)
        if datetime.fromisoformat(job['lease_expires_at'].replace('Z','+00:00'))<=datetime.now(timezone.utc): raise ValueError('Lease expired before upload')
        result=api(token,'complete',out.read_bytes(),{'Content-Type':'video/mp4','X-Render-Job':job['id'],'X-Render-Lease':job['lease']})
        if result.get('status')!=200 or result.get('id')!=job['id'] or result.get('review_required') is not True or result.get('publish') is not False: raise ValueError('Unexpected upload response')
        print(json.dumps({'status':'submitted_for_private_review',**report}))
if __name__=='__main__':
    try: main()
    except HTTPError as e: raise SystemExit('Renderer API returned HTTP '+str(e.code))
    except (ValueError,KeyError,TypeError,subprocess.SubprocessError,OSError) as e: raise SystemExit('Renderer stopped: '+type(e).__name__)
