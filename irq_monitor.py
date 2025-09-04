#!/usr/bin/env python3
import time
import argparse
import re

def parse_interrupts(filter_pattern=None):
    """解析 /proc/interrupts，返回 {irq: (name, counts)}"""
    data = {}
    pattern = re.compile(filter_pattern) if filter_pattern else None

    with open("/proc/interrupts") as f:
        lines = f.readlines()

    # 第一行类似: "           CPU0       CPU1 ..."
    header = lines[0].split()
    cpu_count = len(header)

    for line in lines[1:]:
        parts = line.strip().split()
        if len(parts) < 2:
            continue

        irq = parts[0].strip(":")
        counts = []
        name_index = None

        for idx, val in enumerate(parts[1:], start=1):
            try:
                counts.append(int(val))
            except ValueError:
                name_index = idx
                break

        if not counts or name_index is None:
            continue

        name = " ".join(parts[name_index:])

        if pattern and not pattern.search(line):
            continue

        data[irq] = (name, counts)
    return data, cpu_count

def monitor_interrupts(interval=1.0, filter_pattern=None, topn=None, hide_zero=False):
    prev, cpu_count = parse_interrupts(filter_pattern)
    while True:
        time.sleep(interval)
        curr, _ = parse_interrupts(filter_pattern)

        stats = []
        for irq, (name, counts) in curr.items():
            if irq in prev:
                prev_counts = prev[irq][1]
                deltas = [c - p for c, p in zip(counts, prev_counts)]
                total = sum(deltas)
                rate = total / interval
                if hide_zero and rate == 0:
                    continue
                stats.append((irq, name, rate, deltas))

        # 排序
        stats.sort(key=lambda x: x[2], reverse=True)
        if topn:
            stats = stats[:topn]

        print(f"\n=== Interrupt stats (last {interval:.1f}s) ===")
        for irq, name, rate, deltas in stats:
            cpu_info = ", ".join(
                f"CPU{cpu}:{d/interval:.1f}"
                for cpu, d in enumerate(deltas) if d > 0
            )
            print(f"IRQ {irq:>4} | {name:<30} | {rate:>10.2f} irq/s | {cpu_info}")

        prev = curr

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Monitor IRQ rate from /proc/interrupts")
    parser.add_argument("-i", "--interval", type=float, default=1.0, help="Refresh interval (seconds)")
    parser.add_argument("-f", "--filter", type=str, help="Regex to filter interrupt name/line")
    parser.add_argument("-n", "--topn", type=int, help="Show only top N interrupts by rate")
    parser.add_argument("--hide-zero", action="store_true", help="Hide interrupts with 0 rate")
    args = parser.parse_args()

    monitor_interrupts(
        interval=args.interval,
        filter_pattern=args.filter,
        topn=args.topn,
        hide_zero=args.hide_zero,
    )

