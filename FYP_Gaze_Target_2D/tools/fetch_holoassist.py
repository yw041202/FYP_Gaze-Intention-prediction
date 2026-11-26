"""Fetch a single public, compressed HoloAssist session and its metadata."""

import argparse
from pathlib import Path
import re
import tempfile
import urllib.request

from experiment import ROOT, file_hash, read_json, require, write_json

BASE_URL = 'https://huggingface.co/datasets/jeffhong98/holoassist-compressed/resolve/main/'
MAX_BYTES = 128 * 1024 * 1024


def check_file(path, expected):
    size = path.stat().st_size
    require(8 <= size <= MAX_BYTES, f'Unexpected size: {path.name}')
    with path.open('rb') as stream:
        prefix = stream.read(8)
        stream.seek(-4, 2)
        suffix = stream.read()
    is_valid = prefix[4:8] == b'ftyp' if path.suffix == '.mp4' else prefix[:4] == suffix == b'PAR1'
    require(is_valid, f'Unexpected file format: {path.name}')
    digest = file_hash(path)
    if expected:
        require(digest == expected, f'Known SHA-256 differs: {path.name}. Check the source version.')
    return {'name': path.name, 'bytes': size, 'sha256': digest}


def fetch(relative, destination, expected=None):
    url = BASE_URL + relative
    if destination.exists():
        record = check_file(destination, expected)
        return {**record, 'url': url, 'reused': True}
    temporary_path = None
    try:
        request = urllib.request.Request(url, headers={'User-Agent':'FYP-Gaze-Target-2D/1.0'})
        with urllib.request.urlopen(request, timeout=40) as response:
            require(int(response.headers.get('Content-Length') or 0) <= MAX_BYTES, 'File is above the download limit')
            with tempfile.NamedTemporaryFile(dir=destination.parent, suffix=destination.suffix, delete=False) as output:
                temporary_path = Path(output.name)
                downloaded = 0
                for chunk in iter(lambda: response.read(1024 * 1024), b''):
                    downloaded += len(chunk)
                    require(downloaded <= MAX_BYTES, 'File is above the download limit')
                    output.write(chunk)
        record = check_file(temporary_path, expected)
        temporary_path.replace(destination)
        return {**record, 'name': destination.name, 'url': url, 'reused': False}
    finally:
        if temporary_path and temporary_path.exists():
            temporary_path.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--session', required=True)
    parser.add_argument('--split', required=True, choices=['train','validation','test'])
    parser.add_argument('--out', type=Path, default=ROOT/'raw_data')
    args = parser.parse_args()
    require(re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]*', args.session), 'Invalid session ID')
    manifest = read_json(ROOT/'data_sources.json')
    pinned = [item for item in manifest['sessions'] if item['id'] == args.session]
    known = pinned[0] if pinned else {}
    require(not known or known['split'] == args.split, 'Incorrect split for this session')
    metadata_hashes = {Path(m['url']).name:m['sha256'] for m in manifest['metadata_tables']}
    args.out.mkdir(parents=True, exist_ok=True)
    targets = [
        ('meta/sessions.parquet', 'sessions.parquet', metadata_hashes['sessions.parquet']),
        ('meta/annotations.parquet', 'annotations.parquet', metadata_hashes['annotations.parquet']),
        (f'videos/{args.split}/{args.session}.mp4', f'{args.session}.mp4', known.get('video_sha256')),
        (f'data/{args.split}/{args.session}.parquet', f'{args.session}.parquet', known.get('sensor_table_sha256')),
    ]
    records = []
    for remote, name, expected in targets:
        record = fetch(remote, args.out/name, expected)
        records.append(record)
        print(f"{record['name']}: {record['bytes']:,} bytes, SHA-256 {record['sha256']}",flush=True)
    write_json(args.out/f'{args.session}_download.json', records)


if __name__ == '__main__':
    main()
