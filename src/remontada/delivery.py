"""Offline routes for tracking, analysis and audio. No commands inside packets."""
import json
from pathlib import Path
from .graph import LIMIT, Packet, pack, _name
from .scorepack import encode_notes, render_mix
from .crow import crow_message


def _save(path,content):
    with Path(path).open('xb') as f:
        f.write(content)


def _json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def _report(path,value,source='report.json'):
    data=json.dumps(value,indent=2,ensure_ascii=False,allow_nan=False).encode()+b'\n'
    _save(path,pack({source:data}) if Path(path).suffix.lower()=='.kaog' else data)


def read_report(path):
    if Path(path).suffix.lower()!='.kaog':
        return _json(path)
    packet=Packet.open(path)
    names=[k for k in packet.order if k.endswith('.json')]
    if len(names)!=1:
        raise ValueError('Expected exactly one JSON report, or unpack a specific route first')
    return json.loads(packet.read(names[0]))


def _base(args):
    return Packet.open(args.base) if args.base else None


def _note(args):
    return crow_message(args.note) if args.crow and args.note else args.note


def _files(paths):
    result={}
    size=0
    for p in paths:
        name=_name(p.name)
        if name in result or p.is_symlink() or not p.is_file():
            raise ValueError('Choose distinct regular files')
        size+=p.stat().st_size
        if size>LIMIT:
            raise ValueError('Input exceeds KAOG size limit')
        result[name]=p.read_bytes()
    return result


def _restore(packet):
    if not {'score.kns','audio.json'}<=set(packet.order):
        raise ValueError('This route needs score.kns and audio.json')
    descriptor=packet.read('audio.json')
    if len(descriptor)>2048:
        raise ValueError('Invalid mix settings')
    settings=json.loads(descriptor)
    allowed={'start_ms','duration_ms','fade_in_ms','fade_out_ms','gain_db'}
    if type(settings)!=dict or set(settings)-allowed:
        raise ValueError('Unexpected mix options')
    return render_mix(packet.read('score.kns'),**settings)


def _wire(args):
    if args.task=='pack':
        data=pack(_files(args.files),needs=_json(args.needs) if args.needs else None,
                  note=_note(args) or '',base=_base(args))
        _save(args.out,data)
        return
    if args.task=='route':
        packet=Packet.open(args.packet)
        _save(args.out,packet.send(args.target,base=_base(args),note=_note(args)))
        return
    packet=Packet.open(args.packet,base=_base(args))
    if args.task=='graph':
        _save(args.out,packet.graph_html().encode())
    else:
        if args.mix and args.target:
            raise ValueError('Choose the whole audio kit or a specific file route')
        if args.mix and 'studio.wav' in (s.lower() for s in packet.order):
            raise ValueError('studio.wav already present in packet')
        audio=_restore(packet) if args.mix else None
        packet.extract(args.out,args.target)
        if audio:
            _save(args.out/'studio.wav',audio)


def _analytics(args):
    path=args.out
    html=path.suffix.lower()=='.html'
    if args.task=='twin':
        from .twin import twin_html, demo_twin
        report=read_report(args.input) if args.input else demo_twin()
        _save(path,twin_html(report).encode())
    elif args.task=='vision':
        from .visionlab import analyse, demo_snapshot, vision_html
        scene=read_report(args.input) if args.input else demo_snapshot()
        if html:
            _save(path,vision_html(scene,trials=args.trials,seed=args.seed).encode())
        else:
            _report(path,analyse(scene,trials=args.trials,seed=args.seed),'vision.json')
    elif args.task=='shot-options':
        from .shots import options
        result=options(read_report(args.input),player=args.player,trials=args.trials,seed=args.seed)
        _report(path,result,'shot-options.json')
    elif args.task=='tactics':
        from .tactics import tactics, tactics_html
        events=read_report(args.input)
        if html:
            _save(path,tactics_html(events).encode())
        else:
            _report(path,tactics(events),'tactics.json')
    elif args.task=='enhance':
        from .trackplus import enhance
        _report(path,enhance(read_report(args.input)),'tracks.json')
    elif args.task=='calibrate':
        from .pitchauto import detect_pitch
        try:
            import cv2
        except ImportError as error:
            raise ValueError('Install opencv-python for pitch calibration') from error
        data=detect_pitch(cv2.imread(str(args.input)))
        _report(path,{str(args.frame):[data['trace_pixels'],data['metres']]},'pitch.json')


def _music(args):
    from . import football
    if args.task=='listen':
        if args.input.stat().st_size>1024*1024:
            raise ValueError('Oversized score')
        _save(args.out,render_mix(args.input.read_bytes(),gain_db=args.gain_db))
        return
    match=football.load(read_report(args.input))
    suffix=args.out.suffix.lower()
    if args.task=='query':
        if args.player:
            match=match.player(int(args.player) if args.player.isdigit() else args.player)
        passes=match.passes()
        if args.pressure:
            passes=passes.under_pressure()
        if args.lines is not None:
            passes=passes.breaking_lines(args.lines)
        passes=passes.rank_by(args.order)
        if suffix=='.svg':
            _save(args.out,passes.visualize().encode())
        elif suffix=='.csv':
            passes.export_compound(args.out)
        elif suffix=='.kns':
            _save(args.out,encode_notes(passes.compose()))
        else:
            _report(args.out,passes.results(),'passes.json')
        return
    notes=match.orchestra()
    if suffix=='.mid':
        football.orchestra_midi(notes,args.out)
    elif suffix=='.kns':
        _save(args.out,encode_notes(notes))
    elif suffix=='.wav':
        _save(args.out,render_mix(encode_notes(notes),gain_db=-4.5))
    else:
        raise ValueError('Choose .kns, .wav or .mid')


def register(commands):
    handlers={}
    def command(name,help,callback):
        item=commands.add_parser(name,help=help)
        item.add_argument('--out',required=True,type=Path)
        handlers[name]=callback
        return item
    for name,description in [('pack','Pack explicit files into a .kaog graph'),
                             ('route','Send a dependency closure or a delta relative to a base'),
                             ('unpack','Verify and extract a packet to a new directory'),
                             ('graph','Create an offline interactive dependency graph')]:
        p=command(name,description,_wire)
        if name=='pack':
            p.add_argument('files',type=Path,nargs='+')
            p.add_argument('--needs',type=Path,help='JSON mapping of filenames to required filenames')
        else:
            p.add_argument('packet',type=Path)
        p.add_argument('--base',type=Path,help='Previous complete packet available to the receiver')
        if name in ('unpack','route'):
            p.add_argument('--target',action='append',help='Include this node and upstream inputs, repeatable')
        if name in ('pack','route'):
            p.add_argument('--note',help='Optional English human-readable status')
            p.add_argument('--crow',action='store_true',help='Try optional Crowzip on status only')
        if name=='unpack':
            p.add_argument('--mix',action='store_true',help='Also reconstruct studio.wav from the audio recipe')
    for name,description in [('twin','3D track viewer, or simulation if input omitted'),
                             ('vision','Rank passing options and simulate alternate decisions'),
                             ('shot-options','Explore hypothetical passes at observed shot snapshots'),
                             ('tactics','Local team dashboard (.html) or statistics (.json, .kaog)'),
                             ('enhance','Ball trajectory and long-gap identity proposals'),
                             ('calibrate','Find the marked corners on a full-pitch image')]:
        p=command(name,description,_analytics)
        p.add_argument('input',type=Path,nargs='?' if name in ('vision','twin') else None)
        if name=='shot-options':
            p.add_argument('--player',type=int,default=5503)
        if name in ('vision','shot-options'):
            p.add_argument('--trials',type=int,default=2000)
            p.add_argument('--seed',type=int,default=10)
        if name=='calibrate':
            p.add_argument('--frame',type=int,default=0)
    for name,description in [('listen','Synthesize a .kns score to a stereo 24-bit WAV'),
                             ('query','Filter and rank completed passes, export JSON, CSV, SVG or KNS'),
                             ('orchestra','Perform a match as a score, WAV or MIDI sketch')]:
        p=command(name,description,_music)
        p.add_argument('input',type=Path)
        if name=='listen':
            p.add_argument('--gain-db',type=float,default=0.)
        if name=='query':
            p.add_argument('--player')
            p.add_argument('--pressure',action='store_true')
            p.add_argument('--lines',type=int)
            p.add_argument('--order',choices=('match','xt_proxy','expected_threat'),default='match')
    p=command('compact','Make a verified smaller MP4 delivery copy',_video)
    p.add_argument('input',type=Path)
    return handlers


def _video(args):
    from .compact import compact_video
    print(json.dumps(compact_video(args.input,args.out),indent=2))
