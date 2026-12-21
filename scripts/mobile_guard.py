"""Compatibility checks shared by the Surge module and the DNS bundle."""

from pathlib import Path

BASE = Path(__file__).resolve().parents[1] / "surge/generated/Rules"
EXACT = set(
    """amp-api.apps.apple.com amp-api-edge.apps.apple.com amp-api-search-edge.apps.apple.com
bag.itunes.apple.com is1-ssl.mzstatic.com apptrailers.itunes.apple.com fpinit.itunes.apple.com
firebaseremoteconfig.googleapis.com firebaseinappmessaging.googleapis.com tpns.qq.com
qzs.qq.com ios.video.mpush.qq.com atoken.m.taobao.com im-x.jd.com at.alicdn.com
wup.imtt.qq.com api.sm.cn aweme.snssdk.com p3-tt.byteimg.com security-lq.snssdk.com frontier-aweme.snssdk.com
frontier-aweme-hl.snssdk.com""".split()
)
SUFFIX = set(
    "douyinvod.com douyinpic.com tailscale.com ts.net jiguang.cn umsns.com mob.com".split()
)
for source in ("DIRECT", "AIGC", "Proxy", "Japan"):
    for row in (BASE / f"Dinyue-{source}.list").read_text().splitlines():
        fields = row.lower().split(",")
        if fields[0] == "domain-suffix":
            SUFFIX.add(fields[1])
        if fields[0] == "domain":
            EXACT.add(fields[1])


def parents(d):
    labels = d.split(".")
    return [".".join(labels[i:]) for i in range(len(labels))]


ANCESTORS = {p for name in EXACT | SUFFIX for p in parents(name)}


def protected(host, subtree=False):
    host = host.lower()
    return (
        host in EXACT
        or (subtree and host in ANCESTORS)
        or bool(SUFFIX.intersection(parents(host)))
        or (host.startswith("api") and host.endswith(".amemv.com"))
    )
