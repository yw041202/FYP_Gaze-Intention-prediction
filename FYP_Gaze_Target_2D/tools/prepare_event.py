"""Extract a past-only snapshot and a clean RGB frame from one contact bracket."""

import argparse
from pathlib import Path
import re

from experiment import HORIZON_S, MAX_AGE_TICKS, MAX_CONTACT_SPAN_S, file_hash, require, write_json


def choose_snapshot(rows, camera, width, height, cutoff_tick):
    import numpy as np

    for row in rows:
        gaze = row['gaze_uv']
        if not row['gaze_valid'] or not gaze or not all(0 <= x <= 1 for x in gaze):
            continue
        ticks = {
            'rgb': row['tick_100ns'],
            'camera': row['camera_tick_100ns'],
            'gaze': row['gaze_tick_100ns'],
        }
        sides, points, hand_ticks = [], [], []
        for side in ('left','right'):
            if not row[side+'_present'] or not row[side+'_tracked']:
                continue
            palm = np.asarray(row[side+'_joints_cam'][0], dtype=float)
            if palm[2] <= 0:
                continue
            projected = camera @ palm
            uv = projected[:2] / projected[2] / [width,height]
            if np.all((uv >= 0) & (uv <= 1)):
                sides.append(side)
                points.append(uv.tolist())
                hand_ticks.append(row[side+'_tick_100ns'])
        if points and all(type(t) is int and 0 <= cutoff_tick-t <= MAX_AGE_TICKS
                          for t in [*ticks.values(), *hand_ticks]):
            return row, gaze, sides, points, {**ticks, 'hand': hand_ticks}
    raise ValueError('No valid RGB/hand/gaze snapshot within the past-only time window')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw', type=Path, default=Path('raw_data'))
    parser.add_argument('--session', required=True)
    parser.add_argument('--event', required=True)
    parser.add_argument('--source-event', type=int)
    parser.add_argument('--lower', type=int, required=True, help='Zero-based clearly pre-contact RGB frame.')
    parser.add_argument('--upper', type=int, required=True, help='Zero-based clearly in-contact RGB frame.')
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    for name in (args.session, args.event):
        require(re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]*', name), 'Use letters, numbers, hyphens or underscores in IDs')
    require(not args.out.exists(), 'Choose a new output directory to preserve previous annotation work')
    require(0 <= args.lower < args.upper, 'Invalid contact frame order')
    try:
        import cv2
        import duckdb
        import numpy as np
    except ImportError as error:
        raise SystemExit('Install requirements-data.txt for raw data preparation.') from error

    connection = duckdb.connect()
    session = connection.execute(
        'SELECT video_start_tick_100ns,intrinsics,num_frames FROM read_parquet(?) WHERE session_id=?',
        [str(args.raw/'sessions.parquet'), args.session],
    ).fetchone()
    require(session is not None, 'Session not in metadata')
    origin, intrinsics, frame_count = session
    require(args.upper < frame_count, 'Contact frame is beyond the session')
    sensor_path = str(args.raw/f'{args.session}.parquet')
    times = dict(connection.execute(
        'SELECT frame_index,time_s FROM read_parquet(?) WHERE session_id=? AND frame_index IN (?,?)',
        [sensor_path, args.session, args.lower, args.upper],
    ).fetchall())
    require(len(times) == 2, 'Contact frame timestamps not found')
    lower, upper = times[args.lower], times[args.upper]
    require(0 < upper-lower <= MAX_CONTACT_SPAN_S, 'Visual contact bracket exceeds 0.20 s or has invalid timestamps')
    cutoff = lower - HORIZON_S
    require(cutoff >= 0, 'Cutoff falls before the session')
    cutoff_tick = origin + round(cutoff*10_000_000)
    result = connection.execute(
        '''SELECT * FROM read_parquet(?) WHERE session_id=? AND time_s BETWEEN ? AND ?
           ORDER BY frame_index DESC''',
        [sensor_path, args.session, cutoff - .1, cutoff],
    )
    columns = [column[0] for column in result.description]
    rows = [dict(zip(columns, row)) for row in result.fetchall()]
    width, height = 256,144
    row, gaze, sides, points, ticks = choose_snapshot(rows, np.asarray(intrinsics), width, height, cutoff_tick)
    frame_index = row['frame_index']
    image_name = f'{args.event}_{frame_index}.png'
    cap = cv2.VideoCapture(str(args.raw/f'{args.session}.mp4'))
    try:
        require(cap.isOpened() and int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) == frame_count,
                'Video cannot be opened or frame count differs from source metadata')
        require(cap.set(cv2.CAP_PROP_POS_FRAMES, frame_index), 'Unable to seek to selected frame')
        ok, image = cap.read()
        require(ok and image.shape[:2] == (height,width), 'Video frame or dimensions differ from calibration')
        ok, encoded = cv2.imencode('.png', image)
        require(ok, 'Could not encode cutoff image')
    finally:
        cap.release()

    args.out.mkdir(parents=True, exist_ok=False)
    cutoff_image = args.out/image_name
    cutoff_image.write_bytes(encoded.tobytes())
    snapshot = {
        'sample_id': args.event, 'session_id': args.session, 'source_event_id': args.source_event,
        'contact_interval_frames': [args.lower,args.upper], 'contact_interval_s': [lower,upper],
        'video_start_tick_100ns': origin, 'inference_time_s': cutoff, 'inference_tick_100ns': cutoff_tick,
        'frame_index': frame_index, 'frame_time_s': row['time_s'], 'image_file': image_name,
        'image_size_px': [width,height], 'image_sha256': file_hash(cutoff_image),
        'source_ticks_100ns': ticks, 'hand_sides': sides, 'hand_points_uv': points, 'gaze_uv': gaze,
        'gaze_projection_distance_m': .5,
    }
    write_json(args.out/'snapshot.json', snapshot)
    print(f'Selected frame {frame_index} at {row["time_s"]:.6f} s (cutoff {cutoff:.6f} s).')
    print(f'Cutoff image: {cutoff_image.name}')
    print('Send only the image to the person drawing boxes.')


if __name__ == '__main__':
    main()
