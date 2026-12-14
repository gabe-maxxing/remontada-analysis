# Remontada Analysis • clip analysis, one local source per invocation
import argparse, os, json, subprocess, sys
from pathlib import Path
import cv2
import numpy as np
import supervision as sv
from ultralytics import YOLO

def tracker(fps):
    return sv.ByteTrack(frame_rate=round(fps), track_activation_threshold=0.25)

def camera(old, gray):
    # Estimate the camera movement from background corners. Require agreement
    # in both directions. If uncertain, discard trail history.
    if old is None:
        return None
    p = cv2.goodFeaturesToTrack(old, 350, 0.01, 12)
    if p is None or len(p) < 15:
        return None
    q, ok, _ = cv2.calcOpticalFlowPyrLK(old, gray, p, None)
    back, valid, _ = cv2.calcOpticalFlowPyrLK(gray, old, q, None)
    keep = (ok.ravel() > 0) & (valid.ravel() > 0) & (np.linalg.norm(back-p, axis=2).ravel() < 1.5)
    if keep.sum() < 15:
        return None
    H, mask = cv2.findHomography(p[keep], q[keep], cv2.RANSAC, 3)
    if H is None or mask.mean() < .55 or not np.isfinite(H).all() or np.linalg.cond(H) > 1e8:
        return None
    return H

def run():
    parser = argparse.ArgumentParser(description='Track one local CLIP')
    parser.add_argument('--enrich',action='store_true',help='Add camera, jersey, kit group and overlap evidence')
    parser.add_argument('--live-dir',type=Path,help='Publish the latest frame to a new dedicated local directory')
    parser.add_argument('--packet',action='store_true',help='Write tracks.kaog instead of tracks.json')
    args = parser.parse_args()
    enrich = args.enrich
    if enrich or args.live_dir is not None or args.packet:
        root = Path(__file__).resolve().parent
        sys.path.insert(0,str((root.parent if root.name=='generated' else root)/'src'))
    if enrich:
        from remontada.vision import camera_offset, observations, assign_teams
        offset_xy = [0.0,0.0]
    source = Path(os.environ['CLIP'])
    output = Path('tracks.kaog' if args.packet else 'tracks.json')
    targets = (Path('review.mp4').resolve(),output.resolve())
    if source.resolve() in targets:
        raise ValueError('Gebruik een andere bestandsnaam voor je bronclip')
    if args.packet:
        from remontada.graph import pack
        if output.exists() or output.is_symlink():
            parser.error('tracks.kaog already exists. Choose a fresh working folder')
    if args.live_dir is not None:
        from remontada.live import write_live
        live = args.live_dir.resolve()
        if any(live.is_relative_to(target) or target.is_relative_to(live) for target in targets):
            parser.error('Choose a live directory separate from the output files')
        try:
            args.live_dir.mkdir(parents=True,exist_ok=False)
        except FileExistsError:
            parser.error('--live-dir requires a new directory for each run')
    video = cv2.VideoCapture(str(source))
    fps = video.get(cv2.CAP_PROP_FPS)
    if not video.isOpened() or fps <= 0:
        raise ValueError('Geen leesbare clip')
    model = YOLO(os.getenv('MODEL','yolo11n.pt'))
    cuts = set(json.loads(os.getenv('CUTS','[]')))
    limit = int(os.getenv('FRAMES','150'))
    anchors = json.loads(Path(os.environ["PITCH"]).read_text()) if "PITCH" in os.environ else {}
    field = None
    frames = []
    history = {}
    previous = None
    shot = 0
    hidden = 0
    writer = None
    try:
        for i in range(limit):
            ok, image = video.read()
            if not ok:
                break
            w = 960
            h = round(image.shape[0]*w/image.shape[1]/2)*2
            img = cv2.resize(image,(w,h))
            gray = cv2.cvtColor(img,cv2.COLOR_BGR2GRAY)
            if i == 0:
                writer = subprocess.Popen(['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{w}x{h}','-r',str(fps),'-i','-','-vcodec','libx264','-pix_fmt','yuv420p','-movflags','+faststart','review.mp4'],stdin=subprocess.PIPE)
            H = camera(previous,gray)
            new_shot = H is None or i in cuts or cv2.absdiff(gray,previous).mean() > 38
            if new_shot:
                shot += 1
                tracks = tracker(fps)
                history.clear()
                field = None
            elif field is not None:
                field = field @ np.linalg.inv(H)
            if str(i) in anchors:
                pixels, metres = anchors[str(i)]
                field, _ = cv2.findHomography(np.float32(pixels),np.float32(metres))
                if field is None:
                    raise ValueError("Ongeldige veldpunten")
            previous = gray
            pred = model.predict(img, classes=[0,32], imgsz=960, conf=.15, verbose=False)[0]
            det = sv.Detections.from_ultralytics(pred)
            people = tracks.update_with_detections(det[det.class_id==0])
            balls = det[det.class_id==32]
            if enrich:
                offset_xy = camera_offset(offset_xy,None if new_shot else H,w,h)
                evidence = observations(img,people.xyxy)
            current = {}
            visible = []
            for j,(box, ident, conf) in enumerate(zip(people.xyxy,people.tracker_id,people.confidence)):
                x1,y1,x2,y2 = box
                foot = [int((x1+x2)/2),int(y2)]
                pts = history.get(ident,[])
                if pts:
                    pts = cv2.perspectiveTransform(np.float32([pts]),H)[0].tolist()
                    if not np.isfinite(pts).all() or np.linalg.norm(np.subtract(foot,pts[-1])) > max(18,(y2-y1)*.65):
                        pts = []
                pts.append(foot)
                current[ident] = pts[-16:]
                if len(pts) < 3:
                    hidden += 1
                    continue
                key = f'{shot}.{ident}'
                pitch = None
                if field is not None:
                    loc = cv2.perspectiveTransform(np.float32([[foot]]),field)[0,0]
                    if not (0 <= loc[0] <= 105 and 0 <= loc[1] <= 68):
                        hidden += 1
                        continue
                    pitch = [round(float(z),2) for z in loc]
                visible.append(dict(id=key,xy=foot,metres=pitch,confidence=round(float(conf),3)))
                if enrich:
                    visible[-1].update(evidence[j])
                    visible[-1]['box'] = [round(float(z),2) for z in box]
                cv2.polylines(img,[np.int32(pts)],False,(76,231,255),2,cv2.LINE_AA)
                cv2.ellipse(img,foot,(10,4),0,0,360,(255,239,94),2,cv2.LINE_AA)
                cv2.putText(img,str(ident),(foot[0]-6,int(y1)-5),0,.45,(255,255,255),1,cv2.LINE_AA)
            history = current
            frames.append(dict(frame=i,seconds=i/fps,shot=shot,people=visible,ball_candidates=balls.xyxy.tolist()))
            if enrich:
                frames[-1]['camera'] = offset_xy
            if args.live_dir is not None:
                write_live(args.live_dir,dict(width=w,height=h,fps=fps,frames=[frames[-1]]))
            if field is not None and h >= 144:
                offset = h - 540
                cv2.rectangle(img,(360,397+offset),(600,537+offset),(36,48,25),-1)
                cv2.rectangle(img,(375,399+offset),(585,535+offset),(153,169,152),1)
                cv2.line(img,(480,399+offset),(480,535+offset),(153,169,152),1)
                cv2.circle(img,(480,467+offset),18,(153,169,152),1)
                for person in visible:
                    mx,my = person["metres"]
                    cv2.circle(img,(375+round(mx*2),399+offset+round(my*2)),3,(255,239,94),-1)
            writer.stdin.write(img.tobytes())
    finally:
        video.release()
        if writer is not None:
            try:
                writer.stdin.close()
            finally:
                writer.wait()
    if not frames:
        raise ValueError('Lege clip')
    if writer.returncode != 0:
        raise RuntimeError('FFmpeg')
    if enrich:
        assign_teams(frames)
    report = dict(width=w,height=h,fps=fps,shots=shot,hidden_observations=hidden,frames=frames)
    data = json.dumps(report)
    if args.packet:
        payload = pack({'tracks.json':data.encode('utf-8')})
        with output.open('xb') as archive:
            archive.write(payload)
    else:
        output.write_text(data)
    print(f'{len(frames)} frames • {shot} segmenten • {sum(len(f["people"]) for f in frames)} zichtbare observaties')
run()
