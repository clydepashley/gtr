"""Resumable, isolated Codex CLI vision calls; source files are data, never tools.

Uses the existing CLI sign-in. Credentials are never read by this module.
Each immutable attempt retains its inputs, response, diagnostics and usage.
"""
import hashlib, json, shutil, subprocess, time
from pathlib import Path

MODEL = 'gpt-6.2-sol'

def write_json(path, value):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(value, indent=2) + '\n'); tmp.replace(path)

def run(folder, prompt, images, schema, model=MODEL, effort='medium', timeout=900):
    folder = Path(folder).resolve(); folder.mkdir(parents=True, exist_ok=True)
    images = [Path(p).resolve() for p in images]
    signature = hashlib.sha256(json.dumps({'prompt':prompt,'schema':schema,'model':model,'effort':effort,'images':[hashlib.sha256(p.read_bytes()).hexdigest() for p in images]}, sort_keys=True).encode()).hexdigest()
    folder = folder / signature[:16]; folder.mkdir(exist_ok=True)
    response = folder / 'response.json'; meta_path = folder / 'run.json'
    if meta_path.exists():
        meta = json.loads(meta_path.read_text())
        if meta['exitCode'] == 0 and response.stat().st_size:
            return json.loads(response.read_text()), meta
        raise RuntimeError(f'Preserved failed attempt: {folder}; inspect before retrying')
    write_json(folder/'schema.json',schema); (folder/'prompt.txt').write_text(prompt)
    command = [shutil.which('codex') or '/Users/cpashley/.local/bin/codex','exec','--ignore-user-config','--ephemeral','--skip-git-repo-check','--sandbox','read-only','--model',model,'-c','model_reasoning_effort='+json.dumps(effort),'-c','web_search="disabled"']
    for feature in ['shell_tool','apps','plugins','browser_use','computer_use','view_image','multi_agent']:
        command.extend(['--disable',feature])
    command.extend(['--enable','skip_host_skill_discovery','--cd',str(folder)])
    for image in images: command.extend(['--image',str(image)])
    command.extend(['--output-schema',str(folder/'schema.json'),'--output-last-message',str(response),'--json','-'])
    write_json(folder/'invocation.json',{'signature':signature,'command':command,'model':model,'effort':effort})
    start=time.monotonic(); error=None
    with (folder/'events.jsonl').open('w') as out, (folder/'stderr.log').open('w') as err:
        try: code=subprocess.run(command,input=prompt,text=True,stdout=out,stderr=err,timeout=timeout).returncode
        except subprocess.TimeoutExpired: code=124; error='Timed out'
    meta={'model':model,'effort':effort,'signature':signature,'exitCode':code,'elapsedSeconds':round(time.monotonic()-start,2),'attempt':str(folder)}
    if error:meta['error']=error
    for line in (folder/'events.jsonl').read_text().splitlines():
        try: event=json.loads(line)
        except ValueError: continue
        if event.get('type')=='turn.completed':meta['usage']=event.get('usage')
        if event.get('type') in ['error','turn.failed']:meta.setdefault('errors',[]).append(event)
    write_json(meta_path,meta)
    if code or not response.exists() or not response.stat().st_size:raise RuntimeError(f'Model call failed: {folder}')
    return json.loads(response.read_text()),meta
