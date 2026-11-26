"""2D target choice: reproduce the development pilot or score reviewed events."""

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

from score_targets import predict, validate

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / 'examples' / 'pilot'
CONDITIONS = ('center', 'hands', 'hands_gaze', 'hands_center')
HORIZON_S = 0.30
MAX_CONTACT_SPAN_S = 0.20
MAX_AGE_TICKS = 1_000_000


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def file_hash(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def prediction_rows(sample, target_id):
    """The predictor receives only boxes and the hand/gaze inputs."""
    choices = [
        (condition, *predict(sample['candidates'], sample['hand_points_uv'],
                             sample['gaze_uv'], condition))
        for condition in CONDITIONS
    ]
    return [
        {'event_id': sample['sample_id'], 'session_id': sample['session_id'],
         'condition': condition, 'prediction': candidate, 'target_id': target_id,
         'correct': candidate == target_id, 'tied': tied}
        for condition, candidate, tied in choices
    ]


def demo_records():
    manifest = read_json(DEMO / 'sha256.json')
    for relative, expected in manifest.items():
        require(file_hash(ROOT / relative) == expected, f'Changed frozen file: {relative}')
    labels = read_json(DEMO / 'targets.json')
    rows = []
    for sample_id, target in labels.items():
        sample = read_json(DEMO / f'{sample_id}.json')
        cutoff = sample['inference_tick_100ns']
        require('ground_truth_id' not in sample and 'target_id' not in sample, 'Target found in demo input')
        require(all(type(t) is int and 0 <= cutoff - t <= MAX_AGE_TICKS
                    for t in sample['source_ticks_100ns'].values()), f'{sample_id}: invalid source timestamp')
        rows.extend(prediction_rows(sample, target))

    with (DEMO / 'expected_predictions.csv').open(encoding='utf-8-sig', newline='') as stream:
        expected = {(r['pilot_id'], r['condition']): r for r in csv.DictReader(stream)}
    require(len(rows) == len(expected), 'Frozen prediction count differs')
    for row in rows:
        original = expected[(row['event_id'], row['condition'])]
        require(row['prediction'] == original['prediction'] and row['target_id'] == original['ground_truth']
                and str(row['tied']) == original['tied'] and str(row['correct']) == original['correct'],
                f"Frozen result differs for {row['event_id']} / {row['condition']}")
    return rows


def normalized_candidates(annotation, width, height):
    boxes = []
    for entry in annotation['candidates']:
        candidate_id = entry['id']
        require(isinstance(candidate_id, str) and bool(candidate_id.strip()), 'Empty candidate ID')
        bounds = entry['bbox_px']
        require(len(bounds) == 4 and all(type(v) is int for v in bounds), 'Expected four integer pixel coordinates')
        x1, y1, x2, y2 = bounds
        require(0 <= x1 < x2 <= width and 0 <= y1 < y2 <= height, f'Invalid pixel box: {candidate_id}')
        boxes.append({'id': candidate_id, 'bbox_uv': [x1/width, y1/height, x2/width, y2/height]})
    return boxes


def reviewed_event(folder, proposed_review=None):
    paths = {name: folder / f'{name}.json' for name in ('snapshot', 'candidates', 'target_review')}
    for name, path in paths.items():
        if name != 'target_review' or proposed_review is None:
            require(path.is_file(), f'Pending {name}.json')
    frozen = read_json(paths['snapshot'])
    annotation = read_json(paths['candidates'])
    review = proposed_review if proposed_review is not None else read_json(paths['target_review'])
    event_id = frozen['sample_id']
    require(event_id == annotation['sample_id'] == review['sample_id'], 'Mismatched event IDs')
    require(annotation['candidate_annotator'].strip() and review['target_reviewer'].strip(),
            'Record both annotator aliases')
    require(annotation['candidate_annotator'].strip().casefold() != review['target_reviewer'].strip().casefold(),
            'Use different eligible annotators for candidates and outcome')
    require(review['contact_confirmed'] is True, 'Contact review pending')
    require(review['annotation_status'] == 'adjudicated', 'Target mapping pending')
    require(annotation['candidates_annotated_without_future'] is True,
            'Candidate review must be blind to the outcome')
    require(review['candidate_sha256'] == file_hash(paths['candidates']),
            'Target review does not match the saved candidate file')
    require(annotation['image_file'] == frozen['image_file'] and
            annotation['frame_index'] == frozen['frame_index'] and
            annotation['image_size_px'] == frozen['image_size_px'], 'Candidates do not match the cutoff frame')
    require(Path(frozen['image_file']).name == frozen['image_file'], 'Expected a local cutoff image name')
    require(file_hash(folder / frozen['image_file']) == frozen['image_sha256'], 'Cutoff image hash differs')

    lower, upper = frozen['contact_interval_s']
    require(0 < upper-lower <= MAX_CONTACT_SPAN_S, 'Invalid visual contact bracket')
    require(abs((lower - frozen['inference_time_s']) - HORIZON_S) < 1e-8, 'Expected the fixed 0.30 s horizon')
    require(frozen['frame_time_s'] <= frozen['inference_time_s'], 'Frame is later than cutoff')
    target_id = review['ground_truth_id']
    require(isinstance(target_id, str) and target_id.strip(), 'Actual target is unconfirmed or outside the candidate set')
    width, height = frozen['image_size_px']
    require(type(width) is int and type(height) is int and width > 0 and height > 0, 'Invalid image size')
    sample = {
        'sample_id': event_id, 'session_id': frozen['session_id'],
        'annotation_status': review['annotation_status'],
        'candidates_annotated_without_future': True,
        'inference_time_s': frozen['inference_time_s'], 'contact_time_s': lower,
        'video_start_tick_100ns': frozen['video_start_tick_100ns'],
        'inference_tick_100ns': frozen['inference_tick_100ns'],
        'source_ticks_100ns': frozen['source_ticks_100ns'],
        'candidates': normalized_candidates(annotation, width, height),
        'hand_points_uv': frozen['hand_points_uv'], 'gaze_uv': frozen['gaze_uv'],
    }
    validate({**sample, 'ground_truth_id': target_id})
    return sample, target_id


def seal_review(args):
    folder = args.event_dir
    target_file = folder/'target_review.json'
    require(not target_file.exists(), 'Use a new event directory for a revised review')
    require(args.reviewer.strip() and args.evidence.strip(), 'Enter a reviewer alias and a brief evidence note')
    candidate_file = folder/'candidates.json'
    candidate_doc = read_json(candidate_file)
    review = {
        'sample_id': candidate_doc['sample_id'], 'target_reviewer': args.reviewer,
        'contact_confirmed': args.confirm_contact, 'annotation_status': 'adjudicated',
        'ground_truth_id': args.target, 'candidate_sha256': file_hash(candidate_file),
        'evidence_note': args.evidence,
    }
    reviewed_event(folder, review)
    write_json(target_file, review)
    print(f"Saved reviewed target for {review['sample_id']}: {review['ground_truth_id']}.")


def save_report(output, rows, rejected, kind, input_hashes=None):
    output.mkdir(parents=True, exist_ok=False)
    by_event = {}
    for row in rows:
        by_event.setdefault(row['event_id'], {})[row['condition']] = row['correct']
    summary = {'scope': kind, 'n_scored': len(by_event), 'n_rejected': len(rejected), 'conditions': {}}
    for condition in CONDITIONS:
        subset = [r for r in rows if r['condition'] == condition]
        count = sum(r['correct'] for r in subset)
        summary['conditions'][condition] = {
            'correct': count, 'n': len(subset), 'ties': sum(r['tied'] for r in subset),
            'accuracy': count / len(subset) if subset else None,
        }
    summary['paired_hands_to_hands_gaze'] = {
        'wrong_to_right': sum(not r['hands'] and r['hands_gaze'] for r in by_event.values()),
        'right_to_wrong': sum(r['hands'] and not r['hands_gaze'] for r in by_event.values()),
    }
    with (output / 'predictions.csv').open('w', newline='', encoding='utf-8-sig') as stream:
        writer = csv.DictWriter(stream,fieldnames=['event_id','session_id','condition','prediction','target_id','correct','tied'])
        writer.writeheader()
        writer.writerows(rows)
    write_json(output / 'summary.json', summary)
    write_json(output / 'rejected.json', rejected)
    if input_hashes is not None:
        write_json(output / 'input_sha256.json', input_hashes)
    print(json.dumps(summary, ensure_ascii=True, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest='command', required=True)
    demo = subcommands.add_parser('demo', help='Reproduce the three non-blind development cases.')
    demo.add_argument('--out', type=Path, required=True)
    seal = subcommands.add_parser('seal', help='Map the observed outcome to an already saved candidate ID.')
    seal.add_argument('--event-dir', type=Path, required=True)
    seal.add_argument('--target', required=True)
    seal.add_argument('--reviewer', required=True)
    seal.add_argument('--evidence', required=True)
    seal.add_argument('--confirm-contact', action='store_true', required=True)
    evaluate = subcommands.add_parser('evaluate', help='Score newly reviewed event folders.')
    evaluate.add_argument('--event-dir', type=Path, action='append', required=True)
    evaluate.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()

    if args.command == 'demo':
        rows = demo_records()
        save_report(args.out, rows, [], 'non_blind_development_pilot')
        print(f'PASS: {len(rows)} predictions match the frozen development results.')
        return
    if args.command == 'seal':
        seal_review(args)
        return

    rows, rejected, hashes = [], [], {}
    for folder in args.event_dir:
        try:
            sample, target = reviewed_event(folder)
            require(sample['sample_id'] not in hashes, 'Duplicate event ID')
            fingerprint = {name: file_hash(folder/f'{name}.json')
                           for name in ('snapshot','candidates','target_review')}
        except (ValueError, OSError, KeyError, TypeError, AttributeError) as error:
            rejected.append({'event_directory': folder.name, 'reason': str(error)})
            continue
        hashes[sample['sample_id']] = fingerprint
        rows.extend(prediction_rows(sample, target))
    save_report(args.out, rows, rejected, 'project_reviewed_2d_target_selection', hashes)
    if not rows:
        raise SystemExit('No eligible reviewed events. See rejected.json.')


if __name__ == '__main__':
    main()
