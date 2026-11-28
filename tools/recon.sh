#!/usr/bin/env bash
# usage: tools/recon.sh <challenges/genre/name> [...]
# 配布ファイルに定番の下調べを機械的にかけ、work/recon.md に書く。通信は一切しない。
# AI に解かせる前に走らせると、file/strings/埋め込み検出の往復が減って速くなる。
set -uo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
PFX="${FLAG_PREFIX:-flag}"
has() { command -v "$1" >/dev/null 2>&1; }
sec() { printf '\n### %s\n```\n' "$1"; }
end() { printf '```\n'; }

recon_one() {
  local d="${1%/}" out f
  [ -d "$d/files" ] || { echo "skip: $d/files がない" >&2; return; }
  mkdir -p "$d/work"; out="$d/work/recon.md"
  {
    echo "# recon: $d"
    echo "生成: $(date '+%F %T')  フラグ接頭辞: ${PFX}{"
    sec "ファイル一覧"; (cd "$d/files" && find . -type f -exec ls -l {} + 2>/dev/null); end
    sec "フラグ形式の直接ヒット"; "$here/flaggrep.sh" "$d/files" 2>/dev/null | head -20; end
    sec "定番パターンの自動解法（quickwins: XOR / RSA）"; timeout 60 python3 "$here/quickwins.py" "$d" 2>&1 | head -10; end
    while IFS= read -r -d '' f; do
      local ft; ft="$(file -b "$f")"
      echo; echo "## ${f#"$d/files/"}"; echo "file: \`$ft\`"
      sec "strings（長さ8以上、先頭40行）"; strings -n 8 "$f" | head -40; end
      sec "xxd 先頭"; xxd "$f" | head -8; end
      has binwalk && { sec "binwalk（埋め込み検出・展開はしない）"; binwalk "$f" 2>/dev/null | head -20; end; }
      has exiftool && { sec "exiftool"; exiftool "$f" 2>/dev/null | grep -viE 'File (Name|Size|Modification|Access|Inode|Permissions)|Directory|ExifTool Version' | head -25; end; }
      case "$ft" in
        *PNG*)  has pngcheck && { sec "pngcheck"; pngcheck -v "$f" 2>&1 | tail -15; end; }
                has zsteg && { sec "zsteg"; timeout 60 zsteg "$f" 2>/dev/null | head -25; end; } ;;
        *JPEG*) has steghide && { sec "steghide（空パスワード）"; steghide info -p '' "$f" 2>&1 | head -10; end; } ;;
        *Zip*|*7-zip*|*RAR*|*gzip*|*tar*) sec "アーカイブ一覧"; (7z l "$f" 2>/dev/null || unzip -l "$f" 2>/dev/null) | tail -25; end ;;
        *pcap*|*capture*) has tshark && { sec "tshark プロトコル階層"; timeout 60 tshark -r "$f" -qz io,phs 2>/dev/null | head -40; end
                          sec "tshark HTTP リクエスト"; timeout 60 tshark -r "$f" -Y http.request -T fields -e ip.dst -e http.request.method -e http.request.uri 2>/dev/null | head -30; end; } ;;
        *ELF*)  sec "ELF 情報"; (has checksec && checksec --file="$f" 2>/dev/null); readelf -h "$f" 2>/dev/null | grep -E 'Class|Machine|Type'; nm -D "$f" 2>/dev/null | head -30; end ;;
        *PE32*) sec "PE"; strings -el "$f" | head -20; end ;;
        *python*byte*|*byte-compiled*) sec "pyc マジック"; xxd -l 16 "$f"; end ;;
        *ASCII*|*text*|*Unicode*) sec "多重エンコード総当たり"; timeout 30 python3 "$here/autodecode.py" "$f" 2>/dev/null | head -5; end ;;
      esac
    done < <(find "$d/files" -type f -print0)
  } > "$out" 2>&1
  echo "$out"
}

[ $# -ge 1 ] || { echo "usage: $0 <challenges/genre/name> [...]"; exit 1; }
for d in "$@"; do recon_one "$d"; done
