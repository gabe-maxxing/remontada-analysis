"""Local match preparation, transmission and review."""
import json
from pathlib import Path
from .delivery import _json, read_report, _save, _report
from .messi import MessiClip, make_clip
from .touch import analyse, _follow
from .kitview import MODES, contrast_video
from .follow import follow_html, _pack


def _review(path,player):
    report=read_report(path)
    # A saved review includes decisions made before KRT1 rounding. Never infer
    # a new carrier from the display coordinates when changing the focus.
    if ('focus' in report and 'illustrative' in report and report.get('frames')
            and all('owner' in f and 'reason' in f for f in report['frames'])):
        checked=_pack(report,player)
        if player is not None:
            report=dict(report,focus=_follow(checked['frames'],str(player)))
        return report
    return analyse(report,player)


def run(args):
    task=args.task
    path=args.out
    if task=='messi':
        report=read_report(args.tracks) if args.tracks else None
        mode=args.profile or ('pitch' if report is not None else 'av1')
        result=make_clip(args.input,path,report,profile=mode,crf=args.crf)
        print(json.dumps(result,indent=2))
    elif task=='unmessi':
        clip=MessiClip.open(args.input)
        if path.suffix.lower()=='.messi':
            clip.tactics(path)
        else:
            clip.extract(path)
    elif task=='ball':
        from .seedball import trace_ball
        _report(path,trace_ball(args.input,read_report(args.tracks),_json(args.seeds)),'tracks.json')
    elif task=='teams':
        from .shirtref import calibrate_teams
        _report(path,calibrate_teams(read_report(args.input),_json(args.seeds)),'tracks.json')
    elif task=='contrast':
        if args.tracks.suffix.lower()=='.messi':
            report=MessiClip.open(args.tracks).tracks
            if report is None:
                raise ValueError('This clip has no track stream')
        else:
            report=_review(args.tracks,args.player)
        contrast_video(args.input,report,path,args.mode,args.player)
    elif args.input.suffix.lower()=='.messi':
        if path.suffix.lower()!='.html':
            raise ValueError('Use .html to watch or unmessi to extract the stored review')
        _save(path,MessiClip.open(args.input).review(args.player).encode())
    else:
        analysis=_review(args.input,args.player)
        if path.suffix.lower()=='.html':
            _save(path,follow_html(analysis,player=args.player).encode())
        else:
            _report(path,analysis,'review.json')


def register_match(commands):
    handlers={}
    for task,help in [('messi','Pack a football video and optional timed tracks in .messi'),
                      ('unmessi','Extract a .messi clip to a new directory or send a tactical .messi'),
                      ('ball','Track a ball from manual anchors in report pixels'),
                      ('teams','Calibrate two shirt groups per shot from labelled IDs'),
                      ('contrast','Render a contrast-enhanced MP4 with labelled teams'),
                      ('follow','Review player paths and possible control in HTML, JSON or KAOG')]:
        p=commands.add_parser(task,help=help)
        p.add_argument('input',type=Path)
        p.add_argument('--out',type=Path,required=True)
        if task=='messi':
            p.add_argument('--tracks',type=Path)
            p.add_argument('--profile',choices=('copy','pitch','pitch-slow','av1','graphics'))
            p.add_argument('--crf',type=int)
        if task in ('ball','contrast'):
            p.add_argument('tracks',type=Path)
        if task in ('ball','teams'):
            p.add_argument('--seeds',type=Path,required=True)
        if task in ('contrast','follow'):
            p.add_argument('--player')
        if task=='contrast':
            p.add_argument('--mode',choices=MODES,default='contrast')
        handlers[task]=run
    return handlers
