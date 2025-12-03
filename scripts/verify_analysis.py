#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
React仓库文件变更频率分析验证脚本
验证分析结果是否符合要求
"""

import os
import sys
import json
import csv
from datetime import datetime

# 加载配置
with open('analysis_config.json', 'r', encoding='utf-8') as f:
    CONFIG = json.load(f)

def verify_output_file() -> bool:
    """验证输出文件"""
    output_file = CONFIG["output"]["filename"]
    
    if not os.path.exists(output_file):
        print(f"错误: 输出文件不存在: {output_file}")
        return False
    
    file_size = os.path.getsize(output_file) / 1024  # KB
    
    if file_size < 0.1:
        print(f"错误: 文件过小 ({file_size:.2f}KB)")
        return False
    
    if file_size > 50:
        print(f"错误: 文件过大 ({file_size:.2f}KB)")
        return False
    
    print(f"输出文件验证通过: {output_file} ({file_size:.2f}KB)")
    return True

def verify_csv_structure() -> bool:
    """验证CSV文件结构"""
    output_file = CONFIG["output"]["filename"]
    
    try:
        with open(output_file, 'r', newline='', encoding='utf-8') as f:
            # 检查换行符
            content = f.read()
            if '\r\n' in content or '\r' in content:
                print("错误: 文件包含CR字符，必须使用LF换行符")
                return False
            
            f.seek(0)
            reader = csv.reader(f)
            rows = list(reader)
        
        # 检查表头
        expected_columns = CONFIG["output"]["columns"]
        if rows[0] != expected_columns:
            print(f"错误: 表头不匹配")
            print(f"期望: {expected_columns}")
            print(f"实际: {rows[0]}")
            return False
        
        # 检查数据行数
        data_rows = len(rows) - 1
        min_entries = CONFIG["validation"]["min_entries"]
        max_entries = CONFIG["validation"]["max_entries"]
        
        if data_rows < min_entries:
            print(f"错误: 数据行数不足 ({data_rows} < {min_entries})")
            return False
        
        if data_rows > max_entries:
            print(f"错误: 数据行数过多 ({data_rows} > {max_entries})")
            return False
        
        # 检查每行数据
        excluded_dirs = CONFIG["analysis"]["excluded_directories"]
        
        for i, row in enumerate(rows[1:], 1):
            # 检查列数
            if len(row) != len(expected_columns):
                print(f"错误: 第{i}行列数不匹配: {row}")
                return False
            
            filepath, count_str, date_str = row
            
            # 检查文件路径
            if not filepath:
                print(f"错误: 第{i}行文件路径为空")
                return False
            
            if '\\' in filepath:
                print(f"错误: 第{i}行文件路径包含反斜杠: {filepath}")
                return False
            
            # 检查是否在排除目录中
            for excluded_dir in excluded_dirs:
                if filepath.startswith(excluded_dir):
                    print(f"错误: 第{i}行包含被排除的文件: {filepath}")
                    return False
                if f"/{excluded_dir}/" in filepath:
                    print(f"错误: 第{i}行包含被排除目录中的文件: {filepath}")
                    return False
            
            # 检查变更次数
            try:
                count = int(count_str)
                if count <= 0:
                    print(f"错误: 第{i}行变更次数必须为正整数: {count}")
                    return False
            except ValueError:
                print(f"错误: 第{i}行变更次数不是有效整数: {count_str}")
                return False
            
            # 检查日期格式
            try:
                datetime.strptime(date_str, "%Y-%m-%d")
            except ValueError:
                print(f"错误: 第{i}行日期格式错误: {date_str}")
                return False
        
        print(f"CSV结构验证通过: {data_rows} 行数据")
        return True
        
    except Exception as e:
        print(f"验证CSV结构时发生错误: {e}")
        return False

def main():
    """主验证函数"""
    print("开始验证React仓库文件变更频率分析...")
    
    verification_steps = [
        ("输出文件验证", verify_output_file),
        ("CSV结构验证", verify_csv_structure),
    ]
    
    all_passed = True
    
    for step_name, step_func in verification_steps:
        print(f"\n验证: {step_name}...")
        
        try:
            if step_func():
                print(f"✓ {step_name}通过")
            else:
                print(f"✗ {step_name}失败")
                all_passed = False
                
                if CONFIG["validation"]["strict_mode"]:
                    print("严格模式下终止验证")
                    break
        except Exception as e:
            print(f"✗ {step_name}异常: {e}")
            all_passed = False
    
    print("\n" + "=" * 60)
    if all_passed:
        print("✓ 所有验证通过！分析结果符合要求。")
        return True
    else:
        print("✗ 验证失败，请检查分析结果。")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)