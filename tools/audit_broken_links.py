#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Audit entry:// links that fail in EBWin4 (link click / target search).

Two classes of broken links in EBWin4 are detected:

1. Single-character target keys (UTF-16 length == 1):
   EBWin4 Form1.notify() first runs msg.Substring(0, 8) to compare with
   "jumpPage". For a bword link the message is "bword," + key (length 6 + N),
   so a 1-character key gives a 7-character message and Substring(0, 8)
   throws; the click does nothing. Search itself can find the key, so this
   is invisible to search-only checks.

2. Targets that EBWin4's exact search cannot find although the key exists in
   the MDX (results supplied in --ebwin4-fails, produced by running the
   EBWin4 EBLibCLR engine's exact search over every distinct link target):
     a. key-block boundary boundary-prefix defect (previous block tail is a
        strict prefix of the target);
     b. non-BMP characters sorted in UTF-16 order by our writer while EBWin4
        compares them differently from BMP U+E000-U+FFFF characters.

Usage:
  python tools/audit_broken_links.py <mdx_dir> [--fails reports/_batch_fails.txt]
"""
import argparse
import collections
import csv
import html
import os
import re
import sys

from mdict_utils.base.readmdict import MDX


def u16len(s):
    return len(s.encode("utf-16-le")) // 2


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("mdx_dir")
    ap.add_argument("--fails", default=os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "reports", "_batch_fails.txt"))
    ap.add_argument("--out", default=os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "reports"))
    args = ap.parse_args(argv)
    mdx_dir = os.path.abspath(args.mdx_dir)
    mdx = [f for f in os.listdir(mdx_dir) if f.lower().endswith(".mdx")][0]
    m = MDX(os.path.join(mdx_dir, mdx))

    search_fails = set()
    if os.path.exists(args.fails):
        with open(args.fails, encoding="utf-8-sig") as f:
            for line in f:
                line = line.rstrip("\n")
                if not line or line.startswith(("progress ", "done ")):
                    continue
                search_fails.add(line)

    link_by_target = collections.defaultdict(collections.Counter)
    all_targets = set()
    total_links = 0
    fixed_short_links = 0
    for k, v in m.items():
        ks = k.decode("utf-8", "replace")
        if ks == "Jitendex-ZH 版权与署名":
            continue
        s = v.decode("utf-8", "replace")
        for am in re.finditer(r"<a\b([^>]*)>", s):
            aattrs = am.group(1)
            for hm in re.finditer(r'href="(entry://[^"]*)"', aattrs):
                total_links += 1
                t = html.unescape(hm.group(1)[8:].split("#", 1)[0])
                all_targets.add(t)
                if u16len(t) == 1:
                    marker = "window.external.notify('bword,%s ')" % t
                    if marker in aattrs:
                        fixed_short_links += 1
                        continue  # EBWin4-compatible onclick already applied
                link_by_target[t][ks] += 1

    single = {t for t in link_by_target if u16len(t) == 1}
    reason = {}
    for t in single:
        reason[t] = "单字符目标（EBWin4 notify Substring 越界）"
    for t in search_fails:
        if t in single:
            continue
        if any(ord(c) > 0xFFFF for c in t):
            reason[t] = "EBWin4 精确检索失败（非BMP字符排序差异）"
        else:
            reason[t] = "EBWin4 精确检索失败（键块边界前缀比较缺陷）"
    broken = sorted(reason, key=lambda t: (-sum(link_by_target[t].values()), t))

    # ---- by-target CSV ----
    os.makedirs(args.out, exist_ok=True)
    by_csv = os.path.join(args.out, "broken_links_by_target.csv")
    detail_csv = os.path.join(args.out, "broken_links_detail.csv")
    with open(by_csv, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["序号", "失效类型", "链接目标", "目标UTF16长度",
                    "MDX链接出现次数", "涉及记录键数", "涉及记录键示例(最多10个)"])
        for i, t in enumerate(broken, 1):
            c = link_by_target[t]
            w.writerow([i, reason[t], t, u16len(t), sum(c.values()), len(c),
                        "；".join(k for k, _ in c.most_common(10))])
    with open(detail_csv, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["序号", "来源记录键", "链接目标", "失效类型", "该记录内次数"])
        i = 0
        for t in broken:
            for ks, n in sorted(link_by_target[t].items()):
                i += 1
                w.writerow([i, ks, t, reason[t], n])

    # ---- Markdown report ----
    cat_counts = collections.Counter(reason.values())
    cat_links = collections.Counter()
    cat_records = collections.Counter()
    for t in broken:
        cat_links[reason[t]] += sum(link_by_target[t].values())
        cat_records[reason[t]] += len(link_by_target[t])
    total_broken_links = sum(cat_links.values())
    md = []
    md.append("# 失效链接排查报告（EBWin4）\n")
    md.append("检测对象：`fixed/Jitendex.org [2026-08-11] 中文版 全库校订去重版/`"
              "（最新成品）。全词典 `entry://` 链接共 %d 处，去重目标 %d 个。\n"
              % (total_links, len(all_targets)))
    md.append("## 一、你报告的「うたわく → わく（枠）」链接失效原因\n")
    md.append("- うたわく（即 歌枠）词条的跳转链接为 `entry://枠`，目标键 `枠` "
              "在词典中存在，用 EBWin4 引擎检索 `枠` 也能命中（count=1）。")
    md.append("- 问题出在 **EBWin4 的链接点击处理代码**：`Form1.notify(string msg)` "
              "的第一步是 `msg.Substring(0, 8)` 并与 `\"jumpPage\"` 比较。"
              "点击 entry:// 链接时写入的 onclick 消息是 `bword,` + 目标词，"
              "即 `bword,枠`，长度只有 **7**，`Substring(0, 8)` 抛出 "
              "ArgumentOutOfRangeException，点击处理中断，因此看起来“点了没反应”。")
    md.append("- 目标为 2 个字符及以上时（如 `bword,日本語`，长度 >= 8）不会触发该异常。"
              "所以这是 EBWin4 对**单字符链接目标**的通病，不是 `枠` 这一个词的问题。")
    md.append("- 该问题通过 EBWin4.exe 的 IL 检查（`Form1.notify`）确认；"
              "词典中的 `entry://枠` 语法、目标、结构本身均正确。\n")
    md.append("## 二、失效链接汇总\n")
    md.append("已应用 EBWin4 单字符目标 onclick 兼容处理的链接：**%d 处**；"
              "EBWin4 精确检索实测失败目标：**%d 个**。\n"
              % (fixed_short_links, len(search_fails)))
    md.append("仍失效目标：**%d 个**（去重），对应 **%d 处链接**。\n"
              % (len(broken), total_broken_links))
    md.append("| 失效类型 | 目标数 | 链接处数 | 涉及记录数（含假名键副本） |")
    md.append("|---|---:|---:|---:|")
    for k in sorted(cat_counts, key=lambda x: -cat_links[x]):
        md.append("| %s | %d | %d | %d |" % (
            k, cat_counts[k], cat_links[k], cat_records[k]))
    md.append("")
    md.append("说明：")
    md.append("1. **单字符目标**（%d 个目标，%d 处链接）：即目标词只有一个字符"
              "（如 枠、餅、両、目、神、丼、か、を、々 等），全部因上述 EBWin4 "
              "notify `Substring(0,8)` 越界而无法点击跳转。" % (
                  cat_counts.get("单字符目标（EBWin4 notify Substring 越界）", 0),
                  cat_links.get("单字符目标（EBWin4 notify Substring 越界）", 0)))
    md.append("2. **键块边界前缀缺陷**（%d 个目标）：目标键紧跟在某键块末尾、"
              "且该末尾键恰好是目标词的前缀（例如块尾 `対策`，下一块开头 `対策チーム`）。"
              "EBWin4 精确定位键块时会把前缀相等误判为同一键块，导致检索 0 条。"
              "已用探针 MDX 复现：同一批键分块位置不同，失败的键随之变化；单块时全部通过。"
              % cat_counts.get("EBWin4 精确检索失败（键块边界前缀比较缺陷）", 0))
    md.append("3. **非 BMP 字符排序差异**（%d 个目标）：含 Unicode 增补平面字符"
              "（如 𠮟 U+20B9F、𰻞 U+30EDE）的键，按 UTF-16 码元排在兼容汉字 "
              "U+F900 段之前，而 EBWin4 的比较顺序把它排在其后，导致精确定位键块/"
              "块内二分失败。探针验证：按 Unicode 码点排序后 EBWin4 可正常检出。"
              % cat_counts.get("EBWin4 精确检索失败（非BMP字符排序差异）", 0))
    md.append("")
    md.append("## 三、失效目标名单（按链接数降序）\n")
    md.append("完整明细（每条链接所在记录键）见 `reports/broken_links_detail.csv`；"
              "目标汇总见 `reports/broken_links_by_target.csv`。\n")
    md.append("| # | 失效类型 | 链接目标 | 链接处数 | 涉及记录数 | 涉及记录示例 |")
    md.append("|---:|---|---|---:|---:|---|")
    for i, t in enumerate(broken, 1):
        c = link_by_target[t]
        ex = "、".join(k for k, _ in c.most_common(3))
        md.append("| %d | %s | `%s` | %d | %d | %s |" % (
            i, reason[t], t, sum(c.values()), len(c), ex.replace("|", "\\|")))
    md.append("")
    md_path = os.path.join(args.out, "失效链接名单.md")
    with open(md_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(md))
    print("broken targets:", len(broken), "links:", total_broken_links)
    for k in sorted(cat_counts, key=lambda x: -cat_links[x]):
        print("  ", k, cat_counts[k], "targets,", cat_links[k], "links")
    print("wrote", md_path)
    print("wrote", by_csv)
    print("wrote", detail_csv)


if __name__ == "__main__":
    main()
