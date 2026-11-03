"""Poll a loopback OneBot API; retain bounded samples and deduplicated images."""
import argparse
import datetime as dt
import hashlib
import io
import json
import os
from pathlib import Path
import random
import re
import sqlite3
import subprocess
import time
import urllib.request

ROOT = Path(os.environ.get('QQ_LEARNING_HOME', 'C:/my_data/feudalworld/qq-learning'))
TZ = dt.timezone(dt.timedelta(hours=8))


def write_json(path, data):
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    temp.replace(path)


def redact(text):
    text = re.sub(r'https?://\S+|\b\d{5,}\b|[\w.+-]+@[\w.-]+', '[已隐去]', str(text))
    return text[:500]


class Learner:
    def __init__(self, root=ROOT):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / 'images').mkdir(exist_ok=True)
        self.config_path = self.root / 'config.json'
        if not self.config_path.exists():
            import secrets
            write_json(self.config_path, {'api': 'http://127.0.0.1:5700', 'token': secrets.token_urlsafe(32),
                       'groups_per_day': 3, 'messages_per_day': 200, 'images_per_day': 20,
                       'study_hour': 22, 'label_command': []})
        self.config = json.loads(self.config_path.read_text(encoding='utf-8-sig'))
        if self.config['api'].rstrip('/') != 'http://127.0.0.1:5700':
            raise ValueError('QQ API must be http://127.0.0.1:5700')
        self.db = sqlite3.connect(self.root / 'samples.sqlite3')
        self.db.executescript('''
          CREATE TABLE IF NOT EXISTS messages (id TEXT PRIMARY KEY, day TEXT, group_key TEXT, author TEXT, text TEXT);
          CREATE TABLE IF NOT EXISTS images (hash TEXT PRIMARY KEY, day TEXT, filename TEXT, context TEXT, label TEXT);
          CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value TEXT);
        ''')

    def api(self, action, args=None):
        if action not in ('get_login_info', 'get_group_list', 'get_group_msg_history', 'get_image'):
            raise ValueError('Only read actions allowed')
        req = urllib.request.Request(self.config['api'] + '/' + action,
              data=json.dumps(args or {}).encode(), headers={'Content-Type': 'application/json',
              'Authorization': 'Bearer ' + self.config['token']})
        with urllib.request.urlopen(req, timeout=25) as response:
            result = json.load(response)
        if result.get('status') != 'ok' or result.get('retcode', 0) != 0:
            raise RuntimeError('QQ read action failed: ' + action)
        return result.get('data')

    def state(self, key, default=None):
        row = self.db.execute('SELECT value FROM state WHERE key=?', (key,)).fetchone()
        return json.loads(row[0]) if row else default

    def set_state(self, key, value):
        self.db.execute('INSERT OR REPLACE INTO state VALUES (?,?)', (key, json.dumps(value)))
        self.db.commit()

    def alias(self, value):
        return hashlib.sha256((self.config['token'] + str(value)).encode()).hexdigest()[:16]

    def image(self, data, day, context):
        # get_image resolves authenticated QQ media; never execute downloaded content.
        resolved = self.api('get_image', {'file': data.get('file', '')}) or {}
        source = resolved.get('file')
        blob = None
        if source and Path(source).is_file():
            if Path(source).stat().st_size <= 12_000_000:
                blob = Path(source).read_bytes()
        if blob is None:
            url = resolved.get('url') or data.get('url', '')
            from urllib.parse import urlparse
            host = (urlparse(url).hostname or '').lower()
            if not host.endswith(('.qpic.cn', '.qq.com')) or not url.startswith('https://'):
                return
            with urllib.request.urlopen(url, timeout=25) as response:
                blob = response.read(12_000_001)
        if not blob or len(blob) > 12_000_000:
            return
        from PIL import Image
        with Image.open(io.BytesIO(blob)) as im:
            ext = {'GIF': 'gif', 'PNG': 'png', 'JPEG': 'jpg', 'WEBP': 'webp'}.get(im.format)
            if not ext or im.width * im.height > 16_000_000:
                return
            im.verify()
        digest = hashlib.sha256(blob).hexdigest()
        if self.db.execute('SELECT 1 FROM images WHERE hash=?', (digest,)).fetchone():
            return
        filename = digest + '.' + ext
        (self.root / 'images' / filename).write_bytes(blob)
        self.db.execute('INSERT INTO images VALUES (?,?,?,?,NULL)', (digest, day, filename, json.dumps(context, ensure_ascii=False)))
        self.db.commit()

    def collect(self, now=None):
        now = now or dt.datetime.now(TZ)
        day = now.date().isoformat()
        login = self.api('get_login_info') or {}
        if login.get('user_id') and not self.config.get('account'):
            self.config['account'] = str(login['user_id'])
            write_json(self.config_path, self.config)
        groups = self.state('groups:' + day)
        if groups is None:
            available = self.api('get_group_list') or []
            groups = [g['group_id'] for g in random.sample(available, min(len(available), self.config['groups_per_day']))]
            self.set_state('groups:' + day, groups)
        for group in groups:
            remaining = self.config['messages_per_day'] - self.db.execute('SELECT count(*) FROM messages WHERE day=?', (day,)).fetchone()[0]
            if remaining <= 0:
                break
            history = self.api('get_group_msg_history', {'group_id': group, 'count': min(70, remaining), 'reverseOrder': False}) or {}
            context = []
            for message in sorted(history.get('messages', []), key=lambda m: m.get('time', 0)):
                if dt.datetime.fromtimestamp(message.get('time', 0), TZ).date() != now.date():
                    continue
                key = self.alias(str(group) + ':' + str(message.get('message_id')))
                if self.db.execute('SELECT 1 FROM messages WHERE id=?', (key,)).fetchone():
                    continue
                segments = message.get('message', [])
                if not isinstance(segments, list):
                    continue
                text = redact(''.join(str(s.get('data', {}).get('text', '')) for s in segments if s.get('type') == 'text'))
                author = self.alias(message.get('user_id', 'unknown'))
                context.append({'speaker': author, 'text': text})
                context = context[-6:]
                for segment in segments:
                    if self.db.execute('SELECT count(*) FROM images WHERE day=?', (day,)).fetchone()[0] >= self.config['images_per_day']:
                        break
                    if segment.get('type') == 'image':
                        self.image(segment.get('data', {}), day, context)
                self.db.execute('INSERT OR IGNORE INTO messages VALUES (?,?,?,?,?)', (key, day, self.alias(group), author, text))
                self.db.commit()
                remaining -= 1
                if remaining <= 0:
                    break
        self.status('connected', day)

    def study(self, now=None):
        now = now or dt.datetime.now(TZ)
        day = now.date().isoformat()
        command = self.config.get('label_command')
        if now.hour < self.config['study_hour'] or not command:
            return
        budget = max(0, self.config['images_per_day'] - self.state('labels:' + day, 0))
        pending = self.db.execute('SELECT hash,filename,context FROM images WHERE label IS NULL ORDER BY day LIMIT ?', (budget,)).fetchall()
        for digest, filename, context in pending:
            import base64
            from PIL import Image, ImageOps
            with Image.open(self.root / 'images' / filename) as image:
                image.seek(min(4, getattr(image, 'n_frames', 1) - 1))
                preview = ImageOps.contain(image.convert('RGB'), (640, 640))
                buffer = io.BytesIO()
                preview.save(buffer, format='JPEG', quality=85)
            payload = {'imageData': 'data:image/jpeg;base64,' + base64.b64encode(buffer.getvalue()).decode(), 'context': json.loads(context)}
            result = subprocess.run(command, input=json.dumps(payload, ensure_ascii=False), text=True, encoding='utf-8', capture_output=True, timeout=240, check=True)
            label = json.loads(result.stdout)
            if not isinstance(label, dict) or not isinstance(label.get('isSticker'), bool):
                raise ValueError('Invalid label result')
            self.db.execute('UPDATE images SET label=? WHERE hash=?', (json.dumps(label, ensure_ascii=False), digest))
            self.db.commit()
            self.set_state('labels:' + day, self.state('labels:' + day, 0) + 1)
        if not self.state('studied:' + day):
            rows = self.db.execute('SELECT group_key,author,text FROM messages WHERE day=? ORDER BY rowid', (day,)).fetchall()
            if rows:
                result = subprocess.run(command, input=json.dumps({'conversation': [{'group': g, 'speaker': a, 'text': t} for g,a,t in rows]}, ensure_ascii=False), text=True, encoding='utf-8', capture_output=True, timeout=240, check=True)
                report = json.loads(result.stdout)
                write_json(self.root / ('study-' + day + '.json'), report)
                self.set_state('studied:' + day, True)
        self.export()
        self.status('connected', day)

    def export(self):
        items = []
        for digest, filename, raw in self.db.execute('SELECT hash,filename,label FROM images WHERE label IS NOT NULL'):
            label = json.loads(raw)
            if label.get('isSticker'):
                items.append({'id': 'qq_' + digest[:20], 'file': filename, 'label': label})
        write_json(self.root / 'catalog.json', items)

    def status(self, state, day='', error=''):
        write_json(self.root / 'status.json', {'state': state, 'day': day, 'updatedAt': dt.datetime.now(TZ).isoformat(),
                   'error': error, 'images': self.db.execute('SELECT count(*) FROM images').fetchone()[0],
                   'messages': self.db.execute('SELECT count(*) FROM messages').fetchone()[0]})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--once', action='store_true')
    args = parser.parse_args()
    learner = Learner()
    # Exclusive loopback listener prevents duplicate collectors even on manual starts.
    import socket
    lock = socket.socket()
    lock.bind(('127.0.0.1', 5711))
    lock.listen(1)
    while True:
        try:
            learner.collect()
            learner.study()
        except Exception as error:
            learner.status('blocked', error=type(error).__name__)
        if args.once:
            break
        time.sleep(60)


if __name__ == '__main__':
    main()
