#!/usr/bin/env python3
import os
import sys
import time

INTERRUPTS_FILE = "/proc/interrupts"
IRQ_BASE_PATH = "/proc/irq"

def hexmask_to_cpulist(mask_str):
    """把十六进制掩码字符串转换为CPU ID列表"""
    try:
        mask = int(mask_str.replace(",", ""), 16)
    except ValueError:
        return []
    cpus = []
    cpu = 0
    while mask:
        if mask & 1:
            cpus.append(cpu)
        mask >>= 1
        cpu += 1
    return cpus

def parse_interrupts(keyword):
    """查找匹配关键字的IRQ ID及名称"""
    matches = {}
    with open(INTERRUPTS_FILE, "r") as f:
        for line in f:
            parts = line.strip().split()
            if not parts or not parts[0].endswith(":"):
                continue
            irq_id = parts[0].strip(":")
            name = parts[-1]
            if keyword.lower() in line.lower():
                matches[irq_id] = {
                    "name": name,
                    "line": line.strip()
                }
    return matches

def read_irq_info(irq_id):
    """读取IRQ配置文件信息"""
    irq_path = os.path.join(IRQ_BASE_PATH, irq_id)
    info = {}
    files = [
        "smp_affinity",
        "effective_affinity",
        "affinity_hint",
        "node",
        "spurious"
    ]
    for f in files:
        fpath = os.path.join(irq_path, f)
        if os.path.exists(fpath):
            try:
                with open(fpath, "r") as fh:
                    raw = fh.read().strip()
                    if "affinity" in f:
                        cpus = hexmask_to_cpulist(raw)
                        info[f] = f"{raw} -> CPUs {cpus}"
                    else:
                        info[f] = raw
            except Exception as e:
                info[f] = f"<error: {e}>"
        else:
            info[f] = "<not found>"
    return info

def monitor(keyword, interval=1):
    prev_state = {}
    matches = parse_interrupts(keyword)
    if not matches:
        print(f"No IRQs found matching keyword: {keyword}")
        return

    print(f"Monitoring IRQ configuration for '{keyword}' every {interval}s...\n")
    while True:
        time.sleep(interval)
        matches = parse_interrupts(keyword)
        for irq_id, data in matches.items():
            name = data['name']
            info = read_irq_info(irq_id)
            if irq_id not in prev_state:
                print(f"[{time.strftime('%H:%M:%S')}] IRQ {irq_id} ({name}) initial state:")
                for k, v in info.items():
                    print(f"{k:25}: {v}")
                prev_state[irq_id] = info
                continue

            # 检查变化
            changed = []
            for k in info:
                if k not in prev_state[irq_id] or prev_state[irq_id][k] != info[k]:
                    changed.append((k, prev_state[irq_id].get(k, "<none>"), info[k]))
            if changed:
                print(f"\n[{time.strftime('%H:%M:%S')}] IRQ {irq_id} ({name}) changed:")
                for k, old, new in changed:
                    print(f"{k:25}: {old}  -> {new}")
                prev_state[irq_id] = info

def main():
    if len(sys.argv) < 2:
        print(f"Usage: {sys.argv[0]} <keyword> [interval]")
        sys.exit(1)

    keyword = sys.argv[1]
    interval = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    monitor(keyword, interval)

if __name__ == "__main__":
    main()

