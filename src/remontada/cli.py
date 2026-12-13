"""Run local exports without changing the existing analysis scripts."""
import argparse
import json
from pathlib import Path
from .identity import rank_ids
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
    args=parser.parse_args()
    try:
        if args.task=='rank':
            result=rank_ids(json.loads(args.report.read_text(encoding='utf-8')))
            with args.out.open('x',encoding='utf-8') as output:
                output.write(json.dumps(result,indent=2,allow_nan=False)+'\n')
            print(f"{len(result['tracks'])} IDs, {sum(x['suggested'] for x in result['links'])} provisional links")
        elif args.task=='review':
            report=json.loads(args.report.read_text(encoding='utf-8'))
            if args.decisions:
                labels=json.loads(args.decisions.read_text(encoding='utf-8'))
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
            notes=score(json.loads(args.events.read_text(encoding='utf-8')),args.player,bpm=args.bpm)
            if Path(args.output).suffix.lower() in (".mid",".midi"):
                write_midi(args.output,notes,bpm=args.bpm)
            elif Path(args.output).suffix.lower()==".wav":
                write_wav(args.output,render_audio(notes))
            else:
                raise ValueError("Choose .wav or .mid")
            print(f'{len(notes)} notes')
        else:
            print(tribute(args.events,args.logo,args.out,video=not args.no_video))
    except (ValueError,OSError) as exc:
        parser.error(str(exc))


if __name__=='__main__':
    main()
