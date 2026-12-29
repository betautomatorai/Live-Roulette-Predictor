"""Opt-in numeric motion summaries. No automatic requests or stored credentials."""
import os, json, subprocess, shutil, tempfile, math
from pathlib import Path
from urllib import request,error

MODEL='gpt-6.3-astra'
def cli():
    paths=[Path(p)/'codex.exe' for p in os.get_exec_path() if Path(p).is_absolute()]
    paths.append(Path(os.environ.get('APPDATA',''))/'npm/node_modules/@openai/codex/node_modules/@openai/codex-win32-x64/vendor/x86_64-pc-windows-msvc/codex/codex.exe')
    return next((str(p) for p in paths if p.is_absolute() and p.is_file()),None)

def prepare(summary,previous):
    def measurements(d):
        return {k:v for k,v in d.items() if k.startswith(('ball','wheel','rotor','coverage','samples','seconds','apparent_tilt')) and isinstance(v,(int,float)) and math.isfinite(v)}
    values=measurements(summary)
    if not values:raise RuntimeError('No motion measurements yet.')
    return ('Summarize the recorded motion measurements and tracking uncertainty in up to 65 words. '
            'No tools, forecasts or betting advice. Signed speed is RPM. Positive is clockwise. '
            'Do not infer fairness. '+json.dumps([measurements(d) for d in previous[-5:]]+[values]))

def review(summary,previous):
    mode=(Path(os.environ['WHEELLAB_DATA'])/'ai-mode.txt')
    choice=mode.read_text().strip() if mode.exists() else 'off'
    if choice not in ('api','codex'):raise RuntimeError('Use Connect AI to opt in.')
    prompt=prepare(summary,previous)
    if choice=='api':
        key=os.getenv('OPENAI_API_KEY')
        if not key:raise RuntimeError('Set OPENAI_API_KEY and restart WheelLab.')
        body=json.dumps(dict(model=MODEL,input=prompt,store=False,max_output_tokens=800,reasoning={'effort':'low'})).encode()
        req=request.Request('https://api.openai.com/v1/responses',body,{'Authorization':'Bearer '+key,'Content-Type':'application/json'})
        try:
            with request.urlopen(req,timeout=70) as res:data=json.load(res)
        except error.HTTPError as exc:raise RuntimeError('API error '+str(exc.code)+'. Check model access and quota.') from None
        text=' '.join(c['text'] for item in data.get('output',[]) for c in item.get('content',[]) if c.get('type')=='output_text')
    else:
        exe=cli()
        if not exe:raise RuntimeError('Install Codex CLI and sign in first.')
        with tempfile.TemporaryDirectory() as tmp:
            args=[exe,'exec','--ephemeral','--sandbox','read-only','--skip-git-repo-check','-m',MODEL,'-']
            try:
                p=subprocess.run(args,input=prompt,cwd=tmp,text=True,encoding='utf8',errors='replace',capture_output=True,
                    timeout=75,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            except subprocess.TimeoutExpired:raise RuntimeError('Codex timed out.') from None
            if p.returncode:raise RuntimeError('Check Codex login, quota and Astra access.')
            text=p.stdout.strip()
    if not text:raise RuntimeError('No review returned.')
    return text[:1800]

if __name__=='__main__':
    import sys
    exe=cli()
    if not exe:sys.exit(2)
    sys.exit(subprocess.call([exe,'login']+([] if '--login' in sys.argv else ['status']),stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL))
