#!/usr/bin/env python3
"""Publish the latest round's first-prize stores from public per-round data; never invent values."""
import json, pathlib, urllib.request, datetime

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / 'lotto-stores.json'
RESULTS_URLS = [
    'https://smok95.github.io/lotto/results/all.json',
    'https://raw.githubusercontent.com/smok95/lotto/main/results/all.json',
]
STORE_URLS = [
    'https://smok95.github.io/lotto/winning-stores/{}.json',
    'https://raw.githubusercontent.com/smok95/lotto/main/winning-stores/{}.json',
]
METHODS = ('자동', '수동', '반자동')
REGIONS = ('서울', '경기', '인천', '부산', '대구', '광주', '대전', '울산', '세종',
           '강원', '충북', '충남', '전북', '전남', '경북', '경남', '제주')
# 동행복권 표기 중 광주를 전남과 붙여 쓰는 주소
COMBINED = {'전남광주': '광주'}


def get_json(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'LottoAILab/1.0 (public data updater)'})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.load(resp)


def latest_round():
    for url in RESULTS_URLS:
        try:
            data = get_json(url)
            rows = data if isinstance(data, list) else next((v for v in data.values() if isinstance(v, list)), [])
            rounds = [int(r.get('draw_no') or r.get('drwNo') or r.get('round') or 0) for r in rows if isinstance(r, dict)]
            rounds = [n for n in rounds if n > 0]
            if rounds:
                return max(rounds)
        except Exception as e:
            print('당첨번호 자료 접속 실패:', url, type(e).__name__, str(e)[:100])
    raise ValueError('최신 회차를 확인할 수 없습니다')


def region_of(address):
    a = (address or '').strip()
    for key, name in COMBINED.items():
        if a.startswith(key):
            return name
    for name in REGIONS:
        if a.startswith(name):
            return name
    return None


def normalize(row):
    if not isinstance(row, dict):
        return None
    name = str(row.get('name') or '').strip()
    address = str(row.get('address') or '').strip()
    method = str(row.get('combination') or row.get('method') or '').strip()
    if not name or not address or method not in METHODS:
        return None
    if '동행복권' in address or '인터넷' in name:
        return {'online': True, 'name': name, 'address': address, 'method': method}
    region = region_of(address)
    if not region:
        return None  # 지역을 확인할 수 없는 기록은 게시하지 않습니다
    return {'online': False, 'name': name, 'address': address, 'method': method, 'region': region}


def fetch_stores(no):
    for tpl in STORE_URLS:
        url = tpl.format(no)
        try:
            rows = get_json(url)
        except Exception as e:
            print('판매점 자료 접속 실패:', url, type(e).__name__, str(e)[:100])
            continue
        if isinstance(rows, list) and rows:
            return rows, url
        print('판매점 자료 없음:', url)
    return None, None


def main():
    try:
        no = latest_round()
    except ValueError as e:
        print('판매점 갱신 보류:', e)
        return
    print('최신 회차', no)
    rows, url = fetch_stores(no)
    if rows is None:
        print('판매점 자료를 받지 못했습니다. 기존 lotto-stores.json 유지')
        return
    records = [r for r in (normalize(x) for x in rows) if r]
    offline = [r for r in records if not r['online']]
    if not 1 <= len(offline) <= 100:
        print('비정상 판매점 수', len(offline), '- 게시하지 않습니다')
        return
    merged = {}
    for r in offline:
        key = (r['name'], r['address'])
        if key in merged:
            merged[key]['wins'] += 1
        else:
            merged[key] = {'name': r['name'], 'address': r['address'], 'method': r['method'], 'region': r['region'], 'wins': 1}
    stores = sorted(merged.values(), key=lambda s: (-s['wins'], s['region'], s['name']))
    payload = {
        'round': no,
        'checked_at': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),
        'source': url,
        'scope': '제%d회 1등 배출 판매점(오프라인) 공개 자료. 인터넷 구매 당첨은 online_first_winners로 집계.' % no,
        'first_prize_games': len(records),
        'online_first_winners': len(records) - len(offline),
        'store_count': len(stores),
        'stores': stores,
    }
    if OUT.exists():
        try:
            old = json.loads(OUT.read_text(encoding='utf-8'))
        except Exception:
            old = {}
        if int(old.get('round') or 0) >= no:
            print('이미 같은 회차 이상의 자료가 있습니다(제%s회). 파일 유지' % old.get('round'))
            return
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('제%d회 판매점 %d곳 저장 (1등 %d게임, 인터넷 %d게임)' % (no, len(stores), len(records), payload['online_first_winners']))


if __name__ == '__main__':
    main()
