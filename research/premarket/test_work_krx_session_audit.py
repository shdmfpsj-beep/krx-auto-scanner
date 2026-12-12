from unittest import TestCase
from work_krx_session_audit import compare, check_offline


class SessionAudit(TestCase):
    prior = dict(asof='20261210', source_sha256='a'*64)
    first = dict(asof='20261211', source_sha256='b'*64)
    second = dict(asof='20261214', source_sha256='c'*64)

    def test_replay(self):
        self.assertEqual(compare([self.prior])['remaining'], 2)

    def test_repeat(self):
        self.assertEqual(compare([self.first]*2)['remaining'], 1)

    def test_pair_never_authorizes(self):
        result = compare([self.second,self.first,self.prior])
        self.assertEqual(result['remaining'], 0)
        self.assertFalse(result['delivery_authorized'])

    def test_date_relabel(self):
        with self.assertRaises(ValueError):
            compare([self.prior, dict(self.prior, asof='20261211')])

    def test_changed_source(self):
        with self.assertRaises(ValueError):
            compare([self.first, dict(self.second, asof='20261211')])

    def test_side_effects(self):
        flags = dict(live_delivery=False, trade_approved=False, production_applied=False,
                     orders_enabled=False, telegram_sends=0)
        check_offline(flags)
        for field in flags:
            with self.assertRaises(ValueError):
                check_offline({**flags, field:1})
