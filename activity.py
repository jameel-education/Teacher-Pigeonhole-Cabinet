import json, uuid, shutil, os
from pathlib import Path
from datetime import datetime

def atomic(path, data):
    tmp=path.with_suffix('.tmp'); tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8'); tmp.replace(path)

def state(meta,sid):
    rows=[r for r in meta.get('logs',[]) if r.get('student_id')==sid and r.get('status')!='simulated']
    if not rows:return ''
    last=rows[-1]['status']
    return {'accepted':'Posted','attempted':'Check sent mail','uncertain':'Check sent mail','failed':'Failed'}.get(last,'')

def available(paths): return all(Path(p).is_file() for p in paths)

def text_log(cabinet, activities):
    lines=['TEACHER PIGEONHOLE CABINET','Cabinet: '+cabinet,'Posted = accepted by mail server; not proof of inbox delivery.','']
    labels={'accepted':'POSTED','failed':'FAILED','attempted':'ATTEMPT STARTED','uncertain':'CHECK SENT MAIL'}
    for name,meta in activities.items():
        lines.extend(['Activity: '+name,'-'*60])
        for r in meta.get('logs',[]):
            lines.extend([f"{r.get('time','')} | {r.get('student_id','')} | {r.get('name','')} | {r.get('email','')} | {labels.get(r.get('status'),r.get('status','').upper())}", 'Files: '+', '.join(r.get('files',[])), 'Detail: '+r.get('detail','')])
        lines.append('')
    return '\n'.join(lines)+'\nDesigned for Teachers, by a Teacher.\n'

def prune_completed(data):
    """Remove only completed live references, retaining all activity log metadata."""
    changed=False
    for c in data['classes'].values():
        for name,attachments in list(c.get('sessions',{}).items()):
            meta=c.get('activities',{}).get(name,{})
            intended=[sid for sid,paths in attachments.items() if paths]
            if intended and all(state(meta,sid)=='Posted' for sid in intended):
                del c['sessions'][name]; changed=True
    return changed

def log_rows(meta):
    # A durable pre-send journal entry is hidden only once a terminal outcome exists.
    rows=[]; pending={}
    for r in meta.get('logs',[]):
        key=r.get('attempt_id') or (r.get('student_id'),r.get('email'))
        if r.get('status')=='attempted':
            pending[key]=len(rows); rows.append(r)
        elif r.get('status') in ('accepted','failed','uncertain') and key in pending:
            rows[pending.pop(key)]=r
        else: rows.append(r)
    return rows

def text_log(cabinet, activities):
    import csv,io
    out=io.StringIO(); out.write('TEACHER PIGEONHOLE CABINET\nCabinet: '+cabinet+'\nPosted = accepted by mail server, not proof of receipt.\n\n')
    writer=csv.writer(out,delimiter='\t',lineterminator='\n'); writer.writerow(['Date & time','Activity','Student ID','Student name','Email','Files','Status','Attachment names','Detail'])
    for name,meta in activities.items():
        for r in log_rows(meta):
            files=r.get('files',[]); writer.writerow([r.get('time',''),name,r.get('student_id',''),r.get('name',''),r.get('email',''),len(files),{'accepted':'Posted','failed':'Failed','attempted':'Check sent mail','uncertain':'Check sent mail'}.get(r.get('status'),r.get('status','')),', '.join(files),r.get('detail','')])
        if meta.get('discontinued'):writer.writerow([meta['discontinued'],name,'','','','','Discontinued','','Activity discontinued by teacher'])
    return out.getvalue()
