#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
文件清理脚本：删除迭代过程中的临时文件

规则：
- 删除文件名中包含 iter_数字_model_数字 模式的文件（如 iter_1_model_2.log）
- 保留文件名中只包含 model_数字 的文件（如 model_4.step）
- 保留文件名中包含 'final_test' 的文件

同时清理CSV缓存文件：
- data/nx_failures.csv - 删除匹配的文件名记录
- mechanical/simulation_cache.csv - 删除 step_path 包含被删除文件名的行
- data/simulation_failed.csv - 删除匹配的记录（不删除文件）
"""

import os
import re
import argparse
import csv

def clean_nx_failures_csv(deleted_files, dry_run=False):
    """清理 nx_failures.csv 中匹配的文件名记录
    
    两种清理方式：
    1. 清理 deleted_files 列表中已删除的文件对应的记录
    2. 直接清理文件名中匹配 iter_数字_model_数字 模式的记录（即使文件已不存在）
    """
    csv_path = os.path.join(os.path.dirname(__file__), "..", "data", "nx_failures.csv")
    if not os.path.exists(csv_path):
        return 0
    
    # 匹配 iter_数字_model_数字 或 iterfinal_model_数字 模式（要删除）
    iter_model_pattern = re.compile(r'iter(?:_\d+|final)_model_\d+', re.IGNORECASE)
    
    deleted_in_csv = 0
    remaining_lines = []
    
    with open(csv_path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            
            # 规则1：包含 final_test 的行保留
            if 'final_test' in line.lower():
                remaining_lines.append(line)
                continue
            
            # 规则2：匹配 iter_数字_model_数字 模式的行删除
            if iter_model_pattern.search(line):
                deleted_in_csv += 1
                if dry_run:
                    print(f"[预览删除缓存] nx_failures.csv: {line}")
                continue
            
            # 规则3：其他行保留（如仅 model_数字 的文件）
            remaining_lines.append(line)
    
    if not dry_run and deleted_in_csv > 0:
        with open(csv_path, 'w', encoding='utf-8', newline='') as f:
            for line in remaining_lines:
                f.write(line + '\n')
    
    return deleted_in_csv

def clean_simulation_cache_csv(deleted_files, dry_run=False):
    """清理 simulation_cache.csv 中 step_path 包含被删除文件名的行"""
    csv_path = os.path.join(os.path.dirname(__file__), "..", "mechanical", "simulation_cache.csv")
    if not os.path.exists(csv_path):
        return 0
    
    # 匹配 iter_数字_model_数字 或 iterfinal_model_数字 模式（要删除）
    iter_model_pattern = re.compile(r'iter(?:_\d+|final)_model_\d+', re.IGNORECASE)
    
    deleted_in_csv = 0
    remaining_rows = []
    
    with open(csv_path, 'r', encoding='utf-8') as f:
        reader = csv.reader(f)
        header = next(reader)
        remaining_rows.append(header)
        
        for row in reader:
            if len(row) == 0:
                continue
            
            # 找到 step_path 列的索引
            step_path_idx = -1
            for i, col in enumerate(header):
                if 'step_path' in col.lower():
                    step_path_idx = i
                    break
            
            if step_path_idx >= 0 and step_path_idx < len(row):
                step_path = row[step_path_idx]
                
                # 规则1：包含 final_test 的行保留
                if 'final_test' in step_path.lower():
                    remaining_rows.append(row)
                    continue
                
                # 规则2：step_path 中匹配 iter_数字_model_数字 模式的行删除
                if iter_model_pattern.search(step_path):
                    deleted_in_csv += 1
                    if dry_run:
                        print(f"[预览删除缓存] simulation_cache.csv: {step_path}")
                    continue
                
                # 规则3：其他行保留
                remaining_rows.append(row)
            else:
                remaining_rows.append(row)
    
    if not dry_run and deleted_in_csv > 0:
        with open(csv_path, 'w', encoding='utf-8', newline='') as f:
            writer = csv.writer(f)
            writer.writerows(remaining_rows)
    
    return deleted_in_csv

def clean_simulation_failed_csv(deleted_files, dry_run=False):
    """清理 simulation_failed.csv 中记录
    
    删除以下记录：
    1. step_path 中包含 iter_数字_model_数字 模式的记录
    2. step_path 对应的文件已不存在的记录
    
    保留：
    1. 包含 final_test 的记录
    """
    csv_path = os.path.join(os.path.dirname(__file__), "..", "data", "simulation_failed.csv")
    if not os.path.exists(csv_path):
        return 0, 0
    
    # 匹配 iter_数字_model_数字 或 iterfinal_model_数字 模式（要删除）
    iter_model_pattern = re.compile(r'iter(?:_\d+|final)_model_\d+', re.IGNORECASE)
    
    csv_deleted_count = 0
    remaining_rows = []
    
    with open(csv_path, 'r', encoding='utf-8') as f:
        reader = csv.reader(f)
        header = next(reader)
        remaining_rows.append(header)
        
        for row in reader:
            if len(row) == 0:
                continue
            
            # 获取 step_path
            step_path = row[0] if len(row) > 0 else ""
            
            if not step_path:
                remaining_rows.append(row)
                continue
            
            # 规则1：包含 final_test 的记录保留
            if 'final_test' in step_path.lower():
                remaining_rows.append(row)
                continue
            
            # 规则2：step_path 中匹配 iter_数字_model_数字 模式的记录删除
            if iter_model_pattern.search(step_path):
                csv_deleted_count += 1
                if dry_run:
                    print(f"[预览删除CSV记录] simulation_failed.csv: {os.path.basename(step_path)}")
                continue
            
            # 规则3：step_path 对应的文件已不存在的记录删除
            if not os.path.exists(step_path):
                csv_deleted_count += 1
                if dry_run:
                    print(f"[预览删除CSV记录] simulation_failed.csv: {os.path.basename(step_path)} (文件不存在)")
                continue
            
            # 规则4：其他记录保留
            remaining_rows.append(row)
    
    # 更新 CSV 文件
    if not dry_run and csv_deleted_count > 0:
        with open(csv_path, 'w', encoding='utf-8', newline='') as f:
            writer = csv.writer(f)
            writer.writerows(remaining_rows)
    
    return 0, csv_deleted_count

def clean_step_files(base_path=None, dry_run=False):
    """
    清理step_files目录中的临时文件
    
    Args:
        base_path: 要清理的目录路径，默认为 data/step_files
        dry_run: 是否仅预览，不实际删除
    """
    if base_path is None:
        base_path = os.path.join(os.path.dirname(__file__), "..", "data", "step_files")
    
    if not os.path.exists(base_path):
        print(f"错误：目录不存在: {base_path}")
        return
    
    # 匹配 iter_数字_model_数字 或 iterfinal_model_数字 模式（要删除）
    iter_model_pattern = re.compile(r'iter(?:_\d+|final)_model_\d+', re.IGNORECASE)
    
    deleted_count = 0
    kept_count = 0
    skipped_count = 0
    deleted_files = []  # 记录被删除的文件名，用于同步清理CSV缓存
    
    print(f"正在扫描目录: {base_path}")
    print("-" * 60)
    
    for filename in os.listdir(base_path):
        file_path = os.path.join(base_path, filename)
        
        if os.path.isdir(file_path):
            skipped_count += 1
            continue
        
        # 规则1：包含 final_test 的文件保留
        if 'final_test' in filename.lower():
            print(f"[保留] {filename} (包含 final_test)")
            kept_count += 1
            continue
        
        # 规则2：匹配 iter_数字_model_数字 模式的文件删除
        if iter_model_pattern.search(filename):
            if dry_run:
                print(f"[预览删除] {filename}")
            else:
                try:
                    os.remove(file_path)
                    print(f"[已删除] {filename}")
                except Exception as e:
                    print(f"[删除失败] {filename}: {e}")
                    skipped_count += 1
                    continue
            deleted_files.append(filename)
            deleted_count += 1
        else:
            # 规则3：其他文件（包括仅 model_数字 的文件）保留
            print(f"[保留] {filename}")
            kept_count += 1
    
    print("-" * 60)
    print(f"文件清理统计：")
    print(f"  删除文件: {deleted_count}")
    print(f"  保留文件: {kept_count}")
    print(f"  跳过项: {skipped_count}")
    
    # 同步清理CSV缓存（始终执行，即使没有删除任何文件）
    print("\n正在同步清理CSV缓存...")
    nx_deleted = clean_nx_failures_csv(deleted_files, dry_run)
    sim_deleted = clean_simulation_cache_csv(deleted_files, dry_run)
    failed_deleted, failed_csv_deleted = clean_simulation_failed_csv(deleted_files, dry_run)
    print(f"  nx_failures.csv 删除记录: {nx_deleted}")
    print(f"  simulation_cache.csv 删除记录: {sim_deleted}")
    print(f"  simulation_failed.csv 删除记录: {failed_csv_deleted}")
    
    print("\n清理完成！")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='清理step_files目录中的临时文件')
    parser.add_argument('--path', '-p', help='要清理的目录路径')
    parser.add_argument('--dry-run', '-d', action='store_true', help='仅预览，不实际删除')
    args = parser.parse_args()
    
    clean_step_files(args.path, args.dry_run)