"""Run local exports without changing the existing analysis scripts."""
import argparse
import json
from pathlib import Path
from .delivery import register, read_report, _report
from .matchcli import register_match
from .identity import rank_ids
from .selection import select_ids
from .recall import recall_ids
from .hybrid import hybrid_ids
from .verification import verify_ids
from .feedback import fit_feedback, review_queue
from .review import review_html, review_summary
from .media import probe, contact_sheet
from .score import score,render_audio,write_wav,write_midi
from .tribute import tribute


def main():
    parser=argparse.ArgumentParser(prog='remontada')
    commands=parser.add_subparsers(dest='task',required=True)
    rank=commands.add_parser('rank',help='Rank IDs and suggest links for offline review')
    rank.add_argument('report',type=Path)
    rank.add_argument('--out',type=Path,required=True)
    select=commands.add_parser('select',help='Score observations, tracks and candidate handovers')
    select.add_argument('report',type=Path)
    select.add_argument('--out',type=Path,required=True)
    select.add_argument('--fast',action='store_true',help='Reuse feature calculations with --hybrid')
    select.add_argument('--team-guard',action='store_true',help='Withhold hybrid motion links across conflicting team votes')
    mode=select.add_mutually_exclusive_group()
    mode.add_argument('--recall',action='store_true',help='Re-score handovers using motion and nearby tracks, keeping the previous decisions for comparison')
    mode.add_argument('--hybrid',action='store_true',help='Use mutual kit and motion matches where supported and fall back to recall elsewhere')
    mode.add_argument('--verify',action='store_true',help='Also run the experimental kit and motion check')
    fit=commands.add_parser('feedback',help='Fit a local adapter from one or more report and labels pairs')
    fit.add_argument('--sample',nargs=2,type=Path,action='append',required=True,metavar=('REPORT','LABELS'))
    fit.add_argument('--out',type=Path,required=True)
    queue=commands.add_parser('queue',help='Prioritise unreviewed suggestions')
    queue.add_argument('report',type=Path)
    queue.add_argument('--adapter',type=Path)
    queue.add_argument('--decisions',type=Path)
    queue.add_argument('--order',choices=('lowest','uncertainty'),default='lowest')
    queue.add_argument('--out',type=Path,required=True)
    review=commands.add_parser('review',help='Inspect suggested links or check saved labels')
    review.add_argument('report',type=Path)
    mode=review.add_mutually_exclusive_group(required=True)
    mode.add_argument('--out',type=Path,help='Create a standalone HTML inspector')
    mode.add_argument('--decisions',type=Path,help='Validate a downloaded JSON file and print counts')
    view=commands.add_parser('probe',help='Inspect the first local video stream')
    view.add_argument('path')
    sheet=commands.add_parser('sheet',help='Export labelled thumbnails')
    sheet.add_argument('path')
    sheet.add_argument('output')
    sheet.add_argument('--count',type=int,default=6)
    song=commands.add_parser('song',help='Sonify one player in a StatsBomb match')
    song.add_argument('events',type=Path)
    song.add_argument('player',type=int)
    song.add_argument('output')
    song.add_argument('--bpm',type=float,default=100)
    demo=commands.add_parser('tribute',help='Build both Para Leo prints and the player')
    demo.add_argument('--events',default='data/events')
    demo.add_argument('--logo',default='assets/statsbomb.png')
    demo.add_argument('--out',default='renders')
    demo.add_argument('--no-video',action='store_true')
    handlers=register(commands)
    handlers.update(register_match(commands))
    args=parser.parse_args()
    def load(path):
        return read_report(path) if path else None

    try:
        if args.task in handlers:
            handlers[args.task](args)
            print(args.out)
        elif args.task in ('select','queue','feedback'):
            if args.task=='select':
                selector=recall_ids if args.recall else verify_ids if args.verify else select_ids
                if args.hybrid:
                    selector=hybrid_ids
                if args.fast:
                    if not args.hybrid:
                        raise ValueError('Use --fast with --hybrid')
                    from .prepared import prepared_ids
                    selector=prepared_ids
                if args.team_guard and not args.hybrid:
                    raise ValueError('Use --team-guard with --hybrid')
                report=load(args.report)
                result=selector(report,team_guard=args.team_guard) if args.hybrid else selector(report)
                message=f"{sum(e['selected'] for e in result['links'])} selected links"
                if args.hybrid:
                    message+=f", {sum(e['verified'] for e in result['links'])} visual matches, {sum(e['decision']=='motion' for e in result['links'])} motion only"
                    if args.team_guard:
                        message+=f", {sum(e['decision']=='team_conflict' for e in result['links'])} team conflicts"
                if args.recall:
                    message+=f", {sum(e['previous_selected'] for e in result['links'])} previously selected"
                if args.verify:
                    message+=f", {sum(e['verified'] for e in result['links'])} independent visual matches"
            elif args.task=='feedback':
                result=fit_feedback([(load(report),load(labels)) for report,labels in args.sample])
                message=json.dumps(result['counts'])
            else:
                result=review_queue(load(args.report),load(args.adapter),load(args.decisions),order=args.order)
                message=f"{len(result)} pending links"
            _report(args.out,result)
            print(message)
        elif args.task=='rank':
            result=rank_ids(load(args.report))
            _report(args.out,result)
            print(f"{len(result['tracks'])} IDs, {sum(x['suggested'] for x in result['links'])} provisional links")
        elif args.task=='review':
            report=load(args.report)
            if args.decisions:
                labels=load(args.decisions)
                print(json.dumps(review_summary(report,labels),indent=2))
            else:
                html=review_html(report)
                with args.out.open('x',encoding='utf-8') as output:
                    output.write(html)
                print(args.out)
        elif args.task=='probe':
            print(json.dumps(probe(args.path),indent=2))
        elif args.task=='sheet':
            contact_sheet(args.path,count=args.count).save(args.output)
        elif args.task=='song':
            notes=score(load(args.events),args.player,bpm=args.bpm)
            if Path(args.output).suffix.lower() in (".mid",".midi"):
                write_midi(args.output,notes,bpm=args.bpm)
            elif Path(args.output).suffix.lower()==".kns":
                from .scorepack import encode_notes
                with Path(args.output).open('xb') as output:
                    output.write(encode_notes(notes))
            elif Path(args.output).suffix.lower()==".wav":
                write_wav(args.output,render_audio(notes))
            else:
                raise ValueError("Choose .wav, .mid or .kns")
            print(f'{len(notes)} notes')
        else:
            print(tribute(args.events,args.logo,args.out,video=not args.no_video))
    except (ValueError,OSError) as exc:
        parser.error(str(exc))


if __name__=='__main__':
    main()
