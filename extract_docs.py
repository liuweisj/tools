import os
import shutil
import subprocess
import argparse
import tempfile
import hashlib
from collections import defaultdict

# Supported file types
exts = {".doc", ".docx", ".pdf", ".txt",
        ".xls", ".xlsx", ".ppt", ".pptx",
        ".odt", ".csv", ".png", ".jpg",
        ".jpeg", ".md"}

# Supported archive types
archives = {".zip", ".rar", ".7z", ".tar", ".gz", ".tgz", ".bz2"}
archives = {".zip", ".rar", ".7z"}

# Global file registry for duplicates
file_registry = []

def ensure_dir(path):
    os.makedirs(path, exist_ok=True)

def md5(file_path):
    """Compute MD5 hash of a file"""
    hash_md5 = hashlib.md5()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):
            hash_md5.update(chunk)
    return hash_md5.hexdigest()

def copy_file(src_path, rel_path, target):
    dest_path = os.path.join(target, rel_path)
    ensure_dir(os.path.dirname(dest_path))
    shutil.copy2(src_path, dest_path)
    # Save info for duplicate detection
    file_registry.append({
        "rel_path": rel_path,
        "name": os.path.basename(rel_path),
        "abs_path": dest_path,
        "md5": md5(dest_path)
    })
    print(f"COPIED: {src_path} -> {dest_path}")

def extract_archive(file_path, dest):
    """Use tar to extract all archive files"""
    try:
        subprocess.run(["tar", "-xf", file_path, "-C", dest], check=True,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        print(f"EXTRACTED: {file_path} -> {dest}")
    except Exception as e:
        print(f"FAILED to extract {file_path}: {e}")

def process_path(path, rel_base, target, tmp_base):
    """Recursively process path"""
    if os.path.isfile(path):
        ext = os.path.splitext(path)[1].lower()
        if ext in exts:
            copy_file(path, rel_base, target)
        elif ext in archives:
            name = os.path.splitext(os.path.basename(path))[0]
            tmp_dir = os.path.join(tmp_base, f"{name}_unpack")
            ensure_dir(tmp_dir)
            extract_archive(path, tmp_dir)
            # Recursively process extracted files
            for root, _, files in os.walk(tmp_dir):
                for f in files:
                    abs_file = os.path.join(root, f)
                    rel_path_inside = os.path.relpath(abs_file, tmp_dir)
                    final_rel_path = os.path.join(rel_base, name + "_content", rel_path_inside)
                    process_path(abs_file, final_rel_path, target, tmp_base)
            shutil.rmtree(tmp_dir)
    elif os.path.isdir(path):
        for item in os.listdir(path):
            process_path(os.path.join(path, item),
                         os.path.join(rel_base, item),
                         target,
                         tmp_base)

def find_empty_dirs(path):
    empty_dirs = []
    for root, dirs, files in os.walk(path):
        if not files and not dirs:
            empty_dirs.append(root)
    return empty_dirs

def find_duplicates(mode="name"):
    """Find duplicate files according to mode"""
    dup_map = defaultdict(list)
    if mode == "name":
        for f in file_registry:
            dup_map[f["name"]].append(f["abs_path"])
    elif mode == "md5":
        for f in file_registry:
            dup_map[f["md5"]].append(f["abs_path"])
    elif mode == "name+md5":
        for f in file_registry:
            key = f"{f['name']}|{f['md5']}"
            dup_map[key].append(f["abs_path"])
    else:
        print(f"Unknown duplicate mode: {mode}")
        return

    duplicates = {k: v for k, v in dup_map.items() if len(v) > 1}
    if duplicates:
        print(f"\nDUPLICATE FILES FOUND (mode={mode}):")
        for key, paths in duplicates.items():
            print(f"{key}:")
            for p in paths:
                print(f"  {p}")
    else:
        print(f"\nNo duplicate files found (mode={mode}).")

def find_name_dir_conflicts(target):
    """
    Find files whose name (without extension) matches any directory name anywhere in the target tree.
    """
    # Step 1: collect all directory names
    dir_names = set()
    for root, dirs, _ in os.walk(target):
        for d in dirs:
            dir_names.add(d.lower())  # ignore case

    # Step 2: check files
    conflicts = []
    for root, _, files in os.walk(target):
        for f in files:
            name_no_ext = os.path.splitext(f)[0].lower()
            if name_no_ext in dir_names:
                conflicts.append(os.path.join(root, f))

    # Step 3: report
    if conflicts:
        print("\nFILES WITH NAME MATCHING ANY DIRECTORY NAME:")
        for f in conflicts:
            print(f"  {f}")
    else:
        print("\nNo files with name matching any directory name found.")


def walk_source(source, target):
    tmp_base = tempfile.mkdtemp(prefix="extract_tmp_")
    try:
        process_path(source, "", target, tmp_base)
    finally:
        if os.path.exists(tmp_base):
            shutil.rmtree(tmp_base)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Recursive extraction with duplicate, empty dir, and name-dir conflict detection")
    parser.add_argument("source", help="Source directory path")
    parser.add_argument("target", help="Target directory path")
    parser.add_argument("--dup-mode", default="name",
                        choices=["name", "md5", "name+md5"],
                        help="Duplicate detection mode: name / md5 / name+md5")
    args = parser.parse_args()

    walk_source(args.source, args.target)
    find_duplicates(args.dup_mode)
    empty_dirs = find_empty_dirs(args.target)
    if empty_dirs:
        print("\nEMPTY DIRECTORIES FOUND:")
        for d in empty_dirs:
            print(f"  {d}")
    else:
        print("\nNo empty directories found.")
    find_name_dir_conflicts(args.source)

