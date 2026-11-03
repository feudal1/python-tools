import datetime as dt
import io
import json
from pathlib import Path
import tempfile
import unittest
from PIL import Image
from qq_learning.service import Learner, TZ, redact


class CollectorTests(unittest.TestCase):
    def test_limits_dedup_rotation_and_no_private_chat_actions(self):
        with tempfile.TemporaryDirectory() as tmp:
            learner = Learner(tmp)
            learner.config.update(groups_per_day=2, messages_per_day=3, images_per_day=1)
            now = dt.datetime(2026, 11, 3, 23, tzinfo=TZ)
            image_path = Path(tmp) / 'test.png'
            Image.new('RGB', (32, 32), 'red').save(image_path)
            calls = []
            def api(action, args=None):
                calls.append(action)
                if action == 'get_login_info': return {'user_id': 123}
                if action == 'get_group_list': return [{'group_id': 1}, {'group_id': 2}, {'group_id': 3}]
                if action == 'get_image': return {'file': str(image_path)}
                if action == 'get_group_msg_history':
                    return {'messages': [{'message_id': i, 'time': now.timestamp(), 'user_id': 123456,
                            'message': [{'type': 'text', 'data': {'text': '你好 123456'}}, {'type': 'image', 'data': {'file': 'image'}}]} for i in range(3)]}
                raise AssertionError('Not a read-only group action: ' + action)
            learner.api = api
            learner.collect(now)
            learner.collect(now)
            self.assertEqual(learner.db.execute('SELECT count(*) FROM messages').fetchone()[0], 3)
            self.assertEqual(learner.db.execute('SELECT count(*) FROM images').fetchone()[0], 1)
            self.assertEqual(calls.count('get_group_list'), 1)
            self.assertNotIn('123456', learner.db.execute('SELECT text FROM messages').fetchone()[0])
            learner.image({'file': 'image'}, now.date().isoformat(), [])
            self.assertEqual(learner.db.execute('SELECT count(*) FROM images').fetchone()[0], 1)
            learner.db.close()

    def test_invalid_images_and_unlabeled_images_never_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            learner = Learner(tmp)
            learner.db.execute('INSERT INTO images VALUES (?,?,?,?,?)', ('a'*64, '2026-11-03', 'a.gif', '[]', None))
            learner.db.execute('INSERT INTO images VALUES (?,?,?,?,?)', ('b'*64, '2026-11-03', 'b.gif', '[]', json.dumps({'isSticker': False})))
            learner.export()
            self.assertEqual(json.loads((Path(tmp) / 'catalog.json').read_text()), [])
            learner.db.close()


if __name__ == '__main__':
    unittest.main()
