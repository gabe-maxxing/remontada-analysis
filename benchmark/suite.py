"""Check the frozen study reports together, or regenerate validation in isolation."""
import argparse
from hashlib import sha256
import json
from math import isclose
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from audit import counts
from challenge import CORPUS_SHA256, REGIMES
from verification import CORPUS, GENERATOR, COMPILED, START, STOP, passed

HERE = Path(__file__).resolve().parent
REPORTS = ('train','val','audit','sensitivity','selection_train','selection_val','robustness',
               'tracking','feedback_study','challenge','verification')
MODEL = 'd26992251f3ef5bd704f434ccf1623b9e8ac5aff1c7b274637888ab87bbb35af'
SELECTION = '668e9334326481030b2f54339f761ee74fcbeffed95e256fbeffbc34285a90ea'
MANIFEST = '7fde658037091ecd8821044dd01b65788eb8776299515b469b39e1ec6e6fac46'
TARGETS = dict(precision=0.95,recall=0.25)
STEPS = (('replay','--split','both'), ('study','validate'), ('audit','validate'),
             ('selection_study','validate'), ('sensitivity',), ('robustness',),
             ('feedback_study',), ('challenge',), ('verification',), ('tracking','--out','tracking.json'))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def row(values):
    """Derive rates and apply inclusive gates on integer counts, before rounding."""
    tp,fp,fn = (values[k] for k in ('tp','fp','fn'))
    require(all(type(x)==int and x>=0 for x in (tp,fp,fn)), 'Expected nonnegative link counts')
    result = counts(tp,fp,tp+fn)
    for k,v in result.items():
        require(k not in values or isclose(values[k],v,abs_tol=1e-12), 'Inconsistent handover '+k)
    gate = passed(tp,fp,tp+fn)
    require('passes' not in values or values['passes']==gate, 'Incorrect target flag')
    return dict(result,passes=gate)


def pool(rows):
    rows = list(rows)
    return row({k:sum(r[k] for r in rows) for k in ('tp','fp','fn')})


def costs(broad, strict):
    """Cost equals misses plus errors times the relative price of a false join."""
    avoided = broad['fp']-strict['fp']
    extra = strict['fn']-broad['fn']
    require(broad['tp']+broad['fn']==strict['tp']+strict['fn'], 'Different handover populations')
    options = {str(w):{name:r['fn']+w*r['fp'] for name,r in [('suggested',broad),('selected',strict)]}
               for w in (1,2,5,10)}
    return dict(wrong_joins_avoided=avoided,extra_misses=extra,
                break_even_wrong_to_missed=extra/avoided if avoided else None,loss_by_price=options)


def check_file(path, expected):
    require(sha256(path.read_bytes()).hexdigest()==expected,'Unexpected file digest for '+path.name)


def verify(here, docs):
    library = here.parent/'src/remontada'
    check_file(library/'weights.json',MODEL)
    check_file(library/'selection.json',SELECTION)
    check_file(here/'labels.sha256',MANIFEST)
    check_file(here/'challenge.kao',GENERATOR)
    check_file(here/'challenge.py',COMPILED)
    for name in ('train','val','sensitivity','audit','feedback_study'):
        require(docs[name]['model_sha256']==MODEL,'Different ranker in '+name)
    policy = json.loads((library/'selection.json').read_text())
    for name in ('selection_train','selection_val'):
        require(docs[name]['model_sha256']==SELECTION and docs[name]['threshold']==policy['threshold'],
                'Different selector in '+name)
    for name in ('robustness','tracking','feedback_study','challenge'):
        require(docs[name]['selection_sha256']==SELECTION,'Different selector in '+name)
    tr,sim,hold = (docs[name] for name in ('tracking','challenge','verification'))
    require(tr['manifest_sha256']==MANIFEST and tr['split']=='val','Different tracking inputs')
    require(sim['selection_threshold']==policy['threshold'] and sim['review_cutoff']==docs['audit']['threshold']
            and sim['corpus_sha256']==CORPUS_SHA256,'Different challenge or cutoff')
    require(hold['generator_sha256']==GENERATOR and hold['corpus_sha256']==CORPUS and hold['targets']==TARGETS
            and (hold['first_index'],hold['last_index'])==(START,STOP-1),'Different holdout')
    for key in ('identity.py','weights.json','selection.py','selection.json','verification.py','verification.kao'):
        check_file(library/key,hold['library_sha256'][key])


def sportsmot(docs):
    val = docs['selection_val']
    sources = {k:row(v) for k,v in val['sources'].items()}
    training = set(docs['selection_train']['sources'])
    require(training.isdisjoint(sources) and len(sources)==5,'Overlap or missing sources')
    sets = {}
    for split in ('train','val'):
        original,audit,selection = docs[split],docs['audit'][split],docs['selection_'+split]
        video_ids = {name.rsplit('_c',1)[0] for name in original['clips']}
        require(len(original['clips'])==15 and original['split']==split and
                video_ids==(training if split=='train' else set(sources)),'Different split')
        total, retained = original['total'],audit['total']
        stats = {k:row(total['links'][k]) for k in ('nearest','one_way','suggested')}
        stats.update(audit=row(retained['retained']),selected=row(selection['total']))
        require(stats['suggested']==row(retained['original']) and
                all(x['tp']+x['fn']==total['links']['positives'] for x in stats.values()),
                'Mismatched link populations')
        sets[split] = dict(clips=total['clips'],ids=total['ids'],observations=total['obs'],
                           eligible=total['links']['positives'],methods=stats)
    require(set(val['clips'])==set(docs['val']['clips'])==set(docs['tracking']['clips']),'Different clips')
    for name, result in val['clips'].items():
        require(result['tp']+result['fn']==docs['val']['clips'][name]['links']['positives']
                and result['count']==docs['tracking']['clips'][name]['selected']['joined'],
                'Mismatch between selection, tracking and handover counts for '+name)
    methods = sets['val']['methods']
    for name,expected in sources.items():
        rows = [row(r) for clip,r in val['clips'].items() if clip.rsplit('_c',1)[0]==name]
        require(pool(rows)==expected,'Source totals differ for '+name)
    require(pool(sources.values())==methods['selected'],'Different selected link totals')
    without = {s:pool(v for k,v in sources.items() if k!=s) for s in sources}
    draws = docs['robustness']['draws']
    ref = {r['prefix']:r['total'] for r in docs['sensitivity']['draws']}
    require(set(draws)==set(ref)=={'val','val-r1','val-r2','val-r3','val-r4'}
            and draws['val']==val['total'] and ref['val']==docs['val']['total'],'Different reference draws')
    noise = {}
    for key, draw in draws.items():
        a,b = row(ref[key]['links']['suggested']),row(draw)
        require(a['tp']+a['fn']==b['tp']+b['fn'],'Different replay draws')
        noise[key] = dict(suggested=a,selected=b)
    tracking,feedback = docs['tracking']['total'],docs['feedback_study']
    for key in ('suggested','audit','selected'):
        require(tracking[key]['joined']==methods[key]['count'],'Different virtual links')
    queue = feedback['val']['total']
    require(queue['suggestions']==methods['suggested']['count'] and queue['errors']==methods['suggested']['fp'],
            'Different feedback queue')
    coverage = dict(docs['val']['total']['coverage80'],identity_weight=val['total']['coverage80'])
    return dict(**sets,selected_by_source=sources,leave_one_source_out=without,noise_draws=noise,
                loss=costs(methods['suggested'],methods['selected']),coverage80=coverage,tracking=tracking,
                feedback=dict(train=feedback['train'],val=queue))


def synthetic(study, focus):
    require(set(study['regimes'])==set(REGIMES),'Missing simulated regime')
    total = study['total']
    methods = {k:row(r) for k,r in total['methods'].items()}
    for key, result in methods.items():
        rows = [row(regime['methods'][key]) for regime in study['regimes'].values()]
        require(pool(rows)==result and result['tp']+result['fn']==total['positives'],'Different synthetic counts')
        result['decoy_links'] = total['methods'][key]['decoy_links']
    return dict(clips=total['clips'],positives=total['positives'],methods=methods,
                by_regime={name:{k:row(v['methods'][k]) for k in focus} for name,v in study['regimes'].items()})


def aggregate(here=HERE):
    raw = {name:(here/(name+'.json')).read_bytes() for name in REPORTS}
    docs = {name:json.loads(content) for name,content in raw.items()}
    verify(here,docs)
    return dict(targets=TARGETS,model_sha256=MODEL,selection_sha256=SELECTION,manifest_sha256=MANIFEST,
                report_sha256={k:sha256(v).hexdigest() for k,v in raw.items()},
                sportsmot=sportsmot(docs),challenge=synthetic(docs['challenge'],('full',)),
                verification=synthetic(docs['verification'],('selected','verified')))


def rerun():
    """Only copy source, frozen training references and verified labels. No writes in the checkout."""
    check_file(HERE/'labels.sha256',MANIFEST)
    check_file(HERE.parent/'src/remontada/weights.json',MODEL)
    check_file(HERE.parent/'src/remontada/selection.json',SELECTION)
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        bench = root/'benchmark'
        bench.mkdir()
        shutil.copytree(HERE.parent/'src/remontada',root/'src/remontada',ignore=shutil.ignore_patterns('__pycache__'))
        for path in [*HERE.glob('*.py'),*HERE.glob('*.kao'),HERE/'labels.sha256',
                     HERE/'train.json',HERE/'selection_train.json',HERE/'audit.json']:
            shutil.copyfile(path,bench/path.name)
        for line in (HERE/'labels.sha256').read_text().splitlines():
            digest,relative = line.split()
            target = root/'data/sportsmot'/relative
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(HERE.parent/'data/sportsmot'/relative,target)
            check_file(target,digest)
        env = dict(os.environ,PYTHONPATH=str(root/'src'),OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',
                   OMP_NUM_THREADS='1',YOLO_AUTOINSTALL='false')
        for script,*args in STEPS:
            print('Running',script,flush=True)
            subprocess.run([sys.executable,str(bench/(script+'.py')),*args],cwd=bench,env=env,
                           stdout=subprocess.DEVNULL,check=True)
        return aggregate(bench)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,help='Save the combined report to a new file')
    parser.add_argument('--rerun',action='store_true',help='Regenerate validation using the verified local labels')
    args = parser.parse_args()
    if args.out and args.out.exists():
        parser.error('Choose a new file')
    report = rerun() if args.rerun else aggregate()
    if args.out:
        with args.out.open('x',encoding='utf-8') as output:
            output.write(json.dumps(report,indent=2,allow_nan=False)+'\n')
    sport = report['sportsmot']
    print('Target: precision >= 95%, recall >= 25%')
    for label,metric in [('SportsMOT',sport['val']['methods']['selected']),*sport['selected_by_source'].items(),
                         ('Synthetic challenge',report['challenge']['methods']['full']),
                         ('Synthetic holdout, selected',report['verification']['methods']['selected']),
                         ('Synthetic holdout, verified',report['verification']['methods']['verified'])]:
        print(f"{label:30} {metric['precision']:7.2%} {metric['recall']:7.2%}", 'PASS' if metric['passes'] else 'FAIL')
    print('Wrong join / missed link break-even',sport['loss']['break_even_wrong_to_missed'])
