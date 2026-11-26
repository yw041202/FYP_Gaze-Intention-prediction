"""CPU-only controlled target-choice baselines on HUMAN-ANNOTATED JSONL.

No detector, no trained intent model, no automatic contact/target labels.
Ground truth is used only after prediction. Scores are not probabilities.
"""
import argparse
import csv
import json
import math
import time
from pathlib import Path


def validate(sample):
    if sample.get('annotation_status') != 'adjudicated':
        raise ValueError('Human annotation and adjudication not complete')
    if not sample.get('candidates_annotated_without_future'):
        raise ValueError('Candidate annotation must be blind to future outcome')
    cutoff = sample['inference_tick_100ns']
    if not isinstance(cutoff, int):
        raise ValueError('Store 100ns timestamps as integers')
    origin = sample['video_start_tick_100ns']
    if not isinstance(origin,int):
        raise ValueError('Missing integer video clock origin')
    for key in ['contact_time_s','inference_time_s']:
        if not math.isfinite(sample[key]) or sample[key]<0:
            raise ValueError(f'Invalid {key}')
    if abs(cutoff-origin-round(sample['inference_time_s']*10000000))>10000:
        raise ValueError('Relative time and absolute cutoff disagree (>1ms)')
    ticks = sample['source_ticks_100ns']
    for key in ['rgb', 'camera', 'gaze', 'hand']:
        values = ticks[key] if isinstance(ticks[key],list) else [ticks[key]]
        if not values:
            raise ValueError(f'Missing {key} timestamp')
        for tick in values:
            if not isinstance(tick, int) or tick > cutoff:
                raise ValueError(f'Future or invalid {key} timestamp')
            if (cutoff-tick)/10000 > 100:
                raise ValueError(f'Stale {key} input (>100ms)')
    if abs(sample['contact_time_s'] - sample['inference_time_s'] - 0.3)>1e-6:
        raise ValueError('Main run requires a fixed 0.3s pre-contact horizon; do not mix horizons')
    if len(sample['candidates']) < 2:
        raise ValueError('At least two observable candidate objects required')
    ids = [c['id'] for c in sample['candidates']]
    if len(set(ids)) != len(ids) or sample['ground_truth_id'] not in ids:
        raise ValueError('Duplicate candidates or target outside candidate set')
    for candidate in sample['candidates']:
        x1,y1,x2,y2 = candidate['bbox_uv']
        if not (0 <= x1 < x2 <= 1 and 0 <= y1 < y2 <= 1):
            raise ValueError('Invalid normalized observed bounding box')
    if not sample['hand_points_uv']:
        raise ValueError('Missing observed hands')
    hand_ticks = ticks['hand'] if isinstance(ticks['hand'],list) else [ticks['hand']]
    if len(hand_ticks)!=len(sample['hand_points_uv']):
        raise ValueError('Each hand point requires its own source timestamp')
    for point in sample['hand_points_uv'] + [sample['gaze_uv']]:
        if len(point)!=2 or not all(math.isfinite(v) and 0<=v<=1 for v in point):
            raise ValueError('Missing or out-of-view point')


def distance(point, box):
    x,y = point; x1,y1,x2,y2 = box
    return math.hypot(max(x1-x,0,x-x2), max(y1-y,0,y-y2))


def predict(candidates, hands, gaze, condition, sigma=0.15):
    def score(points, box):
        d = min(distance(p,box) for p in points)
        return math.exp(-d*d/(2*sigma*sigma))
    scores = []
    for c in candidates:
        h = score(hands,c['bbox_uv'])
        if condition == 'center':
            value = score([[0.5,0.5]],c['bbox_uv'])
        elif condition == 'hands':
            value = h
        elif condition == 'hands_gaze':
            value = 0.5*h+0.5*score([gaze],c['bbox_uv'])
        elif condition == 'hands_center':
            value = 0.5*h+0.5*score([[0.5,0.5]],c['bbox_uv'])
        else:
            raise ValueError('Unknown condition')
        scores.append((value,c['id']))
    scores.sort(key=lambda pair:(-pair[0],pair[1]))
    tied = sum(abs(value-scores[0][0])<1e-12 for value,_ in scores)>1
    return scores[0][1],tied


def self_check():
    s={'annotation_status':'adjudicated','candidates_annotated_without_future':True,
       'inference_tick_100ns':10000000,'video_start_tick_100ns':0,
       'source_ticks_100ns':dict.fromkeys(['rgb','camera','gaze','hand'],9900000),
       'inference_time_s':1.0,'contact_time_s':1.3,
       'candidates':[{'id':'a','bbox_uv':[0.1,0.1,0.3,0.3]},
                     {'id':'b','bbox_uv':[0.7,0.7,0.9,0.9]}],
       'ground_truth_id':'a','hand_points_uv':[[0.2,0.2]],'gaze_uv':[0.8,0.8]}
    validate(s)
    assert predict(s['candidates'],s['hand_points_uv'],s['gaze_uv'],'hands')[0]=='a'
    first=predict(s['candidates'],s['hand_points_uv'],s['gaze_uv'],'hands_gaze')
    s['ground_truth_id']='b'
    assert first==predict(s['candidates'],s['hand_points_uv'],s['gaze_uv'],'hands_gaze')
    s['source_ticks_100ns']['gaze']=10000001
    try:
        validate(s)
    except ValueError:
        print('PASS: valid contract accepted; predictions do not read labels; future gaze rejected.')
        return
    raise AssertionError('Future gaze not rejected')


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--events',type=Path)
    parser.add_argument('--out',type=Path)
    parser.add_argument('--self-check',action='store_true')
    args=parser.parse_args()
    if args.self_check:
        self_check();return
    if not args.events or not args.out:
        parser.error('--events and --out required')
    conditions=['center','hands','hands_gaze','hands_center']
    predictions, rejected=[],[]
    seen=set()
    for line in args.events.read_text(encoding='utf-8-sig').splitlines():
        if not line.strip():continue
        sample=json.loads(line)
        try:
            validate(sample)
            if sample['sample_id'] in seen:raise ValueError('Duplicate sample ID')
            seen.add(sample['sample_id'])
        except (ValueError,KeyError,TypeError) as e:
            rejected.append({'sample_id':sample.get('sample_id'),'reason':str(e)})
            continue
        for condition in conditions:
            started=time.perf_counter()
            prediction,tied=predict(sample['candidates'],sample['hand_points_uv'],sample['gaze_uv'],condition)
            elapsed_ms=(time.perf_counter()-started)*1000
            predictions.append({'sample_id':sample['sample_id'],'session_id':sample['session_id'],
                                'condition':condition,'prediction':prediction,
                                'ground_truth':sample['ground_truth_id'],
                                'correct':prediction==sample['ground_truth_id'],'tied':tied,
                                'scoring_elapsed_ms':elapsed_ms})
    args.out.mkdir(parents=True,exist_ok=True)
    if not predictions:
        (args.out/'rejected.json').write_text(json.dumps(rejected,ensure_ascii=False,indent=2),encoding='utf-8')
        raise SystemExit('No eligible human-annotated events; no accuracy reported.')
    with (args.out/'predictions.csv').open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=list(predictions[0]));w.writeheader();w.writerows(predictions)
    summaries={}
    for condition in conditions:
        rows=[r for r in predictions if r['condition']==condition]
        summaries[condition]={'n':len(rows),'correct':sum(r['correct'] for r in rows),
                              'accuracy':sum(r['correct'] for r in rows)/len(rows),
                              'ties':sum(r['tied'] for r in rows)}
    by_id={}
    for row in predictions:by_id.setdefault(row['sample_id'],{})[row['condition']]=row['correct']
    summaries['paired_changes']={'wrong_to_right':sum(not r['hands'] and r['hands_gaze'] for r in by_id.values()),
                                'right_to_wrong':sum(r['hands'] and not r['hands_gaze'] for r in by_id.values())}
    (args.out/'summary.json').write_text(json.dumps({'conditions':summaries,'rejected':rejected},ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(summaries,ensure_ascii=False))


if __name__=='__main__':main()
