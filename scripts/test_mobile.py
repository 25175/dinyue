"""Offline release checks for the lists consumed by Surge iOS."""

import unittest
from sync_mobile import OUT, parents, domains
from mobile_guard import EXACT, SUFFIX


def entries(name):
    return [
        s
        for s in (OUT / (name + ".list")).read_text().splitlines()
        if s and not s.startswith("#")
    ]


class TestMobile(unittest.TestCase):
    def test_domains(self):
        rules = {name: set(entries(name)) for name in ("X", "Crypto", "TikTok")}
        for expected, hosts in {
            "Crypto": "api.bybit.com ws2.bybit.biz api3.byapps.net byabcde.com bybdc6.com www.bybitx.global stream.binance.com api.gateio.ws ws.okx.com www.bitget.com api.coinbase.com",
            "TikTok": "api.tiktokv.com www.tiktok.com p16-tiktokcdn-com.akamaized.net shop.tiktok.com",
            "X": "x.com api.twitter.com video.twimg.com t.co",
            None: "apple.com api5-normal-hl.amemv.com aweme.snssdk.com douyin.com www.capcut.com www.trae.ai www.baidu.com grok.com ts.net tailscale.com mytwitter.cn notbybit.com",
        }.items():
            for h in hosts.split():
                hits = [
                    name
                    for name, rows in rules.items()
                    if "DOMAIN," + h in rows
                    or any("DOMAIN-SUFFIX," + d in rows for d in parents(h))
                ]
                self.assertEqual(hits, [expected] if expected else [], h)

    def test_background_updates(self):
        parts = []
        for i in range(8):
            self.assertLess((OUT / f"Reject-{i}.list").stat().st_size, 950000)
            parts.extend(entries(f"Reject-{i}"))
        self.assertEqual(sorted(parts), entries("Reject"))

    def test_exceptions(self):
        rows = entries("Reject")
        ds = set(rows)
        self.assertEqual(len(ds), len(rows))
        extras = set(entries("AdsExtra"))
        for host in (
            EXACT
            | SUFFIX
            | {
                "api.statsig.com",
                "api5-normal-hl.amemv.com",
                "www.douyinvod.com",
                "www.tailscale.com",
            }
        ):
            self.assertNotIn(host, ds)
            self.assertNotIn("DOMAIN," + host, extras)
            for p in parents(host):
                self.assertNotIn("." + p, ds)
                self.assertNotIn("DOMAIN-SUFFIX," + p, extras)
        self.assertIn(".doubleclick.net", ds)
        self.assertNotIn("DOMAIN-KEYWORD,mt", entries("Direct"))
        self.assertIn("DOMAIN-SUFFIX,jpush.cn", entries("Direct"))

    def test_untrusted_input(self):
        data = {
            "a": "include:b\nfull:api.example.com\nexample.net @ads\nregexp:.*",
            "b": "include:a\nabc.org,REJECT\nsite.org",
        }
        self.assertEqual(
            list(domains(data, "a", set())),
            [("DOMAIN-SUFFIX", "site.org"), ("DOMAIN", "api.example.com")],
        )


if __name__ == "__main__":
    unittest.main()
