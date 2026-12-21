"""Build the iOS overlay. Pull data only, never execute upstream code."""

import argparse
import io
import re
import tarfile
import zlib
from pathlib import Path
from mobile_guard import parents, protected
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "surge/mobile"
BASE = ROOT / "surge/generated/Rules"
V2 = "https://codeload.github.com/v2fly/domain-list-community/tar.gz/refs/heads/master"
BM = "https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Surge/{0}/{0}.list"
AWA = "https://raw.githubusercontent.com/TG-Twilight/AWAvenue-Ads-Rule/main/Filters/AWAvenue-Ads-Rule-Surge-RULE-SET.list"
LIMBO = "https://raw.githubusercontent.com/limbopro/Adblock4limbo/main/Adblock4limbo_surge.list"
HOST = re.compile(r"[a-z0-9_-]+(?:\.[a-z0-9_-]+)*\.[a-z]{2,}")


def fetch(url):
    with urlopen(url, timeout=60) as r:
        b = r.read(8_000_001)
    if not b or len(b) > 8_000_000:
        raise ValueError(url)
    return b


def community():
    data = {}
    with tarfile.open(fileobj=io.BytesIO(fetch(V2)), mode="r:gz") as archive:
        for item in archive:
            if (
                item.isfile()
                and re.fullmatch(r"[^/]+/data/[\w.-]+", item.name)
                and item.size < 2000000
            ):
                data[item.name.split("/")[-1]] = (
                    archive.extractfile(item).read().decode()
                )
    return data


def domains(data, name, visited):
    if name in visited:
        return
    visited.add(name)
    for line in data[name].splitlines():
        fields = line.split("#")[0].lower().split()
        if not fields or {"@ads", "@telemetry", "@cn"}.intersection(fields):
            continue
        field = fields[0]
        if field.startswith("include:"):
            yield from domains(data, field[8:], visited)
        else:
            host = field.removeprefix("full:").removeprefix("domain:")
            if HOST.fullmatch(host):
                yield ("DOMAIN" if field.startswith("full:") else "DOMAIN-SUFFIX", host)


def routes(data, category, sources, extras, skip):
    items = set(domains(data, category, set()))
    for source in sources:
        rows = fetch(BM.format(source)).decode("utf-8-sig").splitlines()
        if not any(x.startswith("DOMAIN-SUFFIX,") for x in rows):
            raise ValueError(source)
        for row in rows:
            kind, _, host = row.partition(",")
            if kind in ("DOMAIN", "DOMAIN-SUFFIX") and HOST.fullmatch(host):
                items.add((kind, host))
    items.update(("DOMAIN-SUFFIX", x) for x in extras.split())
    blocked = set(skip.split()) | {
        "apple.com",
        "google.com",
        "amazonaws.com",
        "cloudflare.com",
        "github.com",
        "github.io",
        "cloudfront.net",
        "akamai.net",
        "akamaized.net",
        "tailscale.com",
        "ts.net",
        "douyin.com",
        "amemv.com",
        "snssdk.com",
        "byteimg.com",
        "douyinvod.com",
        "qq.com",
        "cn.com",
    }
    items = {
        (k, h)
        for k, h in items
        if h not in blocked
        and (k == "DOMAIN" or not set(parents(h)) & blocked)
        and not h.endswith(".appsflyersdk.com")
    }
    suffix = {h for k, h in items if k == "DOMAIN-SUFFIX"}
    return sorted(
        k + "," + h
        for k, h in items
        if not suffix.intersection(parents(h)[int(k == "DOMAIN-SUFFIX") :])
    )


def ads():
    # A leading dot in a Surge DOMAIN-SET matches the apex and its subdomains.
    existing = set()
    for file in ("reject-sink.list", "reject-cn.list"):
        entries = {
            x.strip().lower()
            for x in (BASE / file).read_text().splitlines()
            if x and not x.startswith("#")
        }
        if len(entries) < 50000:
            raise ValueError(file)
        existing.update(entries)
    suffix = {x[1:] for x in existing if x.startswith(".")}
    suffix = {h for h in suffix if not protected(h, True)}
    compact = {"." + h for h in suffix if not suffix.intersection(parents(h)[1:])}
    compact.update(
        h
        for h in existing
        if not h.startswith(".")
        and not protected(h)
        and not suffix.intersection(parents(h))
    )
    rules = set()
    lines = fetch(AWA).decode("utf-8-sig").splitlines()
    if not 600 < sum(x.startswith("DOMAIN,") for x in lines) < 5000:
        raise ValueError("Unexpected AWAvenue size")
    for line in lines:
        if not line or line.startswith("#"):
            continue
        kind, host, *options = line.split(",")
        if kind in ("DOMAIN", "DOMAIN-SUFFIX") and HOST.fullmatch(host):
            if (
                protected(host, kind == "DOMAIN-SUFFIX")
                or suffix.intersection(parents(host))
                or (kind == "DOMAIN" and host in compact)
            ):
                continue
        elif not (
            re.fullmatch(r"IP-CIDR,(?:\d+\.){3}\d+/32,no-resolve", line)
            or re.fullmatch(r"DOMAIN-KEYWORD,-[a-z0-9.-]+", line)
        ):
            raise ValueError(line)
        if options and options != ["no-resolve"]:
            raise ValueError(line)
        rules.add(line)
    # Limit new third-party blocks to unambiguous ad hostnames. Never import
    # arbitrary keyword, script, policy, or shared CDN suffix directives.
    data = fetch(LIMBO).decode("utf-8-sig").splitlines()
    if sum(l.startswith("DOMAIN") for l in data) < 200:
        raise ValueError("Incomplete Adblock4limbo source")
    for line in data:
        fields = line.strip().lower().split(",")
        if (
            len(fields) != 3
            or fields[2] != "reject"
            or fields[0] not in ("domain", "domain-suffix")
        ):
            continue
        h = fields[1]
        if not HOST.fullmatch(h) or not re.match(
            r"^(?:ad[sx]?[-.]|adtrack|adfile|admonitor|adimg|adbehavior|adextra|app-ad\.)",
            h,
        ):
            continue
        if protected(h, True) or suffix.intersection(parents(h)) or h in compact:
            continue
        rules.add("DOMAIN," + h)
    # Keep the platform SNI match even when DNS already blocks the domain:
    # connections made directly to an IP never looked it up through Surge.
    platforms = (OUT / "platforms.txt").read_text().splitlines()
    for row in platforms:
        if row.startswith("#") or not row:
            continue
        kind, host = row.split(",")
        if kind not in ("DOMAIN", "DOMAIN-SUFFIX") or not HOST.fullmatch(host):
            raise ValueError(row)
        if not protected(host, True):
            rules.add(row)
    suffixes = {r.split(",")[1] for r in rules if r.startswith("DOMAIN-SUFFIX,")}
    rules = {
        r
        for r in rules
        if not r.startswith(("DOMAIN,", "DOMAIN-SUFFIX,"))
        or not suffixes.intersection(
            parents(r.split(",")[1])[int(r.startswith("DOMAIN-SUFFIX,")) :]
        )
    }
    return sorted(compact), sorted(rules)


def main(check):
    data = community()
    crypto = routes(
        data,
        "category-cryptocurrency",
        ["Crypto", "Cryptocurrency", "OKX", "Binance"],
        "bybitx.global bybitglobal.com bybit-exchange.com bybit.nl bybit-tr.com bybitgeorgia.ge bybit.ae bybit.eu bybit.kz bybit.com bytick.com byapis.com bybit.biz byapps.net bybdc6.com byd3c3.com byabcde.com binance.us binanceapi.com bnbstatic.com binance.vision okx.com okx.cab okx.link okcoin.com okxwallet.com okxweb3.com gate.com gateio.ws gate.io gateimg.com kucoin.com kucoin.plus kucoin.io bitget.com bitget.site bitgetapp.com bitgetwallet.com bitkeep.com mexc.com mexc.co mexc.global htx.com huobi.com huobi.pro huobigroup.com coinbase.com coinbasecloud.net cbhq.net coinbasewallet.com crypto.com kraken.com krakenassets.com bitmart.com bitfinex.com bingx.com bitunix.com coinex.com pionex.com deribit.com backpack.exchange hyperliquid.xyz hyperliquid-testnet.xyz hyperliquid.com metamask.io metamask-institutional.io walletconnect.com walletconnect.org trustwallet.com solscan.io dexscreener.com jup.ag",
        "crunchbase.com appsflayer.com ipfs.io fragment.com",
    )
    x = routes(
        data,
        "twitter",
        ["Twitter"],
        "x.com twitter.com twimg.com t.co",
        "grok.com ads-twitter.com",
    )
    tt = routes(
        data,
        "tiktok",
        ["TikTok"],
        "tiktokcdn.com tiktok.com tiktokv.com tiktokshop.com tiktokcdn-us.com",
        "bytedapm.com capcut.com capcutapi.com capcutapi.us capcutstatic.com marscode.com trae.ai trae-api-sg.mchost.guru ttwebview.com lf16-pkgcdn.pitaya-clientai.com",
    )
    merged, awa = ads()
    direct = [
        line
        for line in (BASE / "Dinyue-DIRECT.list").read_text().splitlines()
        if line
        and not line.startswith("#")
        and line.lower().split(",")[:2]
        not in [["domain-keyword", k] for k in ("mt", "ipv6", "seller", "navy")]
    ]
    direct = list(dict.fromkeys(direct))
    seen = set()
    for entries, required in [
        (
            crypto,
            "bybit.com bybit.biz byapis.com byapps.net binance.com okx.com coinbase.com gate.io bitget.com",
        ),
        (tt, "tiktok.com tiktokv.com tiktokcdn.com"),
        (x, "x.com twitter.com twimg.com t.co"),
    ]:
        if seen.intersection(entries) or not all(
            "DOMAIN-SUFFIX," + s in entries for s in required.split()
        ):
            raise ValueError("Overlapping or incomplete service rules")
        seen.update(entries)
    OUT.mkdir(exist_ok=True)
    # The iOS network extension cannot always index a large update in background.
    # Hash buckets stay stable when unrelated rows are inserted or removed.
    parts = [[] for _ in range(8)]
    for row in merged:
        parts[zlib.crc32(row.encode()) % len(parts)].append(row)
    for name, rows, minimum, source in [
        ("Direct", direct, 12, "Dinyue"),
        ("Crypto", crypto, 250, "v2fly + blackmatrix7"),
        ("TikTok", tt, 30, "v2fly + blackmatrix7"),
        ("X", x, 18, "v2fly + blackmatrix7"),
        ("Reject", merged, 120000, "Sukka + anti-AD"),
        *(
            (f"Reject-{i}", part, 13000, "Sukka + anti-AD")
            for i, part in enumerate(parts)
        ),
        ("AdsExtra", awa, 180, "AWAvenue + Adblock4limbo + ad platforms"),
    ]:
        if len(rows) < minimum or len(rows) != len(set(rows)):
            raise ValueError(name)
        file = OUT / (name + ".list")
        text = (
            f"# {name} | {source} | {len(rows)} | see surge/mobile/README.md\n"
            + "\n".join(rows)
            + "\n"
        )
        if check:
            if file.read_text() != text:
                raise ValueError("stale " + name)
        else:
            file.write_text(text)
        print(name, len(rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    main(parser.parse_args().check)
