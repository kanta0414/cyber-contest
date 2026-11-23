@AGENTS.md

## Claude Code 固有
- ジャンル別サブエージェント（crypto / forensics / web / rev）が `.claude/agents/` にある。調査の並列化に使う。
- 問題の一覧化は `/triage`、1問を解くのは `/solve <問題ディレクトリ>`。
- 通信系コマンドは `.claude/hooks/scope_guard.py` が `scope.txt` と照合する。ブロックされたら回避せず人間に確認する。
