"""Export numbered RGB frames for a human reviewer selecting a contact bracket."""

import argparse
import csv
from html import escape
from pathlib import Path
import re

from experiment import require


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw', type=Path, default=Path('raw_data'))
    parser.add_argument('--session', required=True)
    parser.add_argument('--list-grabs', action='store_true', help='List source grab intervals as viewing hints.')
    parser.add_argument('--start', type=float, help='Start time in the full video, in seconds.')
    parser.add_argument('--end', type=float, help='End time in the full video, in seconds.')
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    require(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*',args.session), 'Invalid session ID')

    import duckdb
    db = duckdb.connect()
    if args.list_grabs:
        rows = db.execute('''SELECT event_id,start_s,end_s,noun FROM read_parquet(?)
                          WHERE session_id=? AND category='fine_action' AND verb='grab' ORDER BY start_s''',
                          [str(args.raw/'annotations.parquet'),args.session]).fetchall()
        print('source_event_id,start_s,end_s,noun')
        for event, start, end, noun in rows:
            print(f'{event},{start:.3f},{end:.3f},{noun}')
        return

    require(args.start is not None and args.end is not None and args.out is not None,
            'Specify --start, --end and --out to export frames')
    require(0 <= args.start < args.end and args.end-args.start <= 6, 'Use a positive window of at most six seconds')
    require(not args.out.exists(), 'Use a new output directory for evidence frames')
    rows = db.execute('''SELECT frame_index,time_s FROM read_parquet(?)
                      WHERE session_id=? AND time_s BETWEEN ? AND ? ORDER BY frame_index''',
                      [str(args.raw/f'{args.session}.parquet'),args.session,args.start,args.end]).fetchall()
    require(bool(rows), 'No frames in the requested interval')

    import cv2
    video = args.raw/f'{args.session}.mp4'
    capture = cv2.VideoCapture(str(video))
    cards = []
    try:
        require(capture.isOpened(), 'Could not open video')
        args.out.mkdir(parents=True, exist_ok=False)
        for frame, seconds in rows:
            require(capture.set(cv2.CAP_PROP_POS_FRAMES,frame), f'Could not seek to frame {frame}')
            ok, bgr = capture.read()
            require(ok, f'Could not decode frame {frame}')
            ok, encoded = cv2.imencode('.png',bgr)
            require(ok, f'Could not encode frame {frame}')
            image = f'{frame}.png'
            (args.out/image).write_bytes(encoded.tobytes())
            cards.append(f'<figure><a href="{image}"><img loading="lazy" src="{image}" alt="帧 {frame}"></a>'
                         f'<figcaption>{frame} 帧 · {seconds:.6f} 秒</figcaption></figure>')
    finally:
        capture.release()
    with (args.out/'frames.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.writer(stream)
        writer.writerow(['frame_index_0based','time_s'])
        writer.writerows(rows)
    html = f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>人工复核接触帧</title>
<style>body{{font:16px/1.7 system-ui,sans-serif;color:#193644;max-width:1100px;margin:24px auto;padding:0 16px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(245px,1fr));gap:12px}}
figure{{margin:0;background:#eef4f6;padding:8px}}img{{width:100%;image-rendering:pixelated}}video{{max-width:100%;width:620px}}</style>
<h1>人工复核接触帧</h1><p>{escape(args.session)} · {args.start:.3f}–{args.end:.3f} 秒。帧号从 0 起算。</p>
<p>找一帧清楚的未接触画面，再找一帧清楚的已接触画面。遮挡时保留不确定记录。</p>
<video controls preload="none" src="{escape(video.resolve().as_uri())}#t={args.start},{args.end}"></video>
<div class="grid">{''.join(cards)}</div></html>'''
    (args.out/'index.html').write_text(html,encoding='utf-8')
    print(f'Exported {len(rows)} frames. Open {args.out/"index.html"}')


if __name__ == '__main__':
    main()
