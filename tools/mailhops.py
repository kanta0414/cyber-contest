#!/usr/bin/env python3
"""メール（.eml）の経路と中身を整理して表示する。

usage: python3 -I tools/mailhops.py <file.eml>

- Received ヘッダは「下が最初、上が最後」。下から順に 1番目, 2番目… と番号を振って IP を出す
  （2025 過去問「頭が肝心です」: 「経由した2番目のメールサーバ」= 下から2番目の Received の IP。
    From: ヘッダが Received の間に挟まっていても順序は Received だけで数える）
- ISO-2022-JP 等の本文をデコードし、添付ファイルを work/ 用に一覧表示する
- 送信元を偽装しやすいヘッダ（From / Return-Path / Reply-To / X-Originating-IP）も並べる
"""
import email
import email.policy
import re
import sys


def main():
    data = open(sys.argv[1], "rb").read()
    msg = email.message_from_bytes(data, policy=email.policy.default)
    hops = msg.get_all("Received") or []
    print("== Received（下から数えた順 = メールが通った順。IP番号 = IP が書かれた Received だけで数えた順）==")
    ipn = 0
    for i, h in enumerate(reversed(hops), 1):
        h = " ".join(str(h).split())
        ips = re.findall(r"\b\d{1,3}(?:\.\d{1,3}){3}\b", h)
        frm = re.search(r"from\s+(\S+)", h)
        by = re.search(r"by\s+([^\s;]+)", h)
        when = re.search(r";\s*(.+)$", h)
        ipn += bool(ips)
        tag = f"IP{ipn}番目" if ips else "IPなし "
        print(f"  {i}番目/{tag}: from={frm.group(1) if frm else '-'} {ips} → by={by.group(1) if by else '-'}"
              f"  [{when.group(1) if when else ''}]")
    print("  ※ 2025 過去問「経由した2番目のメールサーバ」の正解は IP2番目（IP なしのローカル受付は数えない）")
    print("\n== 主なヘッダ ==")
    for k in ("From", "Return-Path", "Reply-To", "To", "Subject", "Date", "Message-Id", "X-Originating-IP",
              "X-Mailer", "Authentication-Results", "DKIM-Signature"):
        for v in msg.get_all(k) or []:
            print(f"  {k}: {' '.join(str(v).split())[:200]}")
    print("\n== 本文 ==")
    try:
        body = msg.get_body(preferencelist=("plain", "html"))
        print((body.get_content() if body else "(本文なし)")[:3000])
    except Exception as e:
        print(f"(デコード失敗: {e})")
    atts = list(msg.iter_attachments())
    if atts:
        print("\n== 添付 ==")
        for part in atts:
            print(f"  {part.get_filename()} ({part.get_content_type()}, {len(part.get_payload(decode=True) or b'')} bytes)")
    flags = re.findall(rb"(?i)flag\{[^}]{1,200}\}", data)
    if flags:
        print("\n== FLAG 候補 ==", *[f.decode(errors="replace") for f in flags], sep="\n  ")


if __name__ == "__main__":
    main()
