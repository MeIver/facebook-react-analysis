#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
React仓库文件变更频率分析脚本
分析facebook/react仓库在过去30天内变更最频繁的文件
"""

import os
import re
import sys
import json
import csv
import base64
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Set
import requests
from dotenv import load_dotenv

# 加载配置
with open('analysis_config.json', 'r', encoding='utf-8') as f:
    CONFIG = json.load(f)

def get_github_headers() -> Dict[str, str]:
    """获取GitHub API请求头"""
    load_dotenv(".mcp_env")
    token = os.getenv("GITHUB_ACCESS_TOKEN")
    if not token:
        raise ValueError("GITHUB_ACCESS_TOKEN环境变量未设置")
    
    return {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github.v3+json",
        "User-Agent": "React-File-Analysis/1.0"
    }

def call_github_api(endpoint: str, headers: Dict[str, str], params: Dict = None) -> Tuple[bool, Dict]:
    """调用GitHub API"""
    owner = CONFIG["repository"]["owner"]
    repo = CONFIG["repository"]["name"]
    url = f"https://api.github.com/repos/{owner}/{repo}/{endpoint}"
    
    try:
        response = requests.get(url, headers=headers, params=params, timeout=30)
        if response.status_code == 200:
            return True, response.json()
        else:
            print(f"API错误 {endpoint}: {response.status_code}", file=sys.stderr)
            return False, {}
    except Exception as e:
        print(f"API请求失败 {endpoint}: {e}", file=sys.stderr)
        return False, {}

def get_recent_commits(headers: Dict[str, str]) -> List[Dict]:
    """获取最近30天的提交"""
    since_date = (datetime.now() - timedelta(days=30)).isoformat()
    
    commits = []
    page = 1
    
    while True:
        params = {
            "since": since_date,
            "per_page": 100,
            "page": page
        }
        
        success, data = call_github_api("commits", headers, params)
        if not success or not data:
            break
        
        commits.extend(data)
        
        if len(data) < 100:
            break
        
        page += 1
    
    return commits

def get_commit_files(commit_sha: str, headers: Dict[str, str]) -> Set[str]:
    """获取单次提交修改的文件列表"""
    success, data = call_github_api(f"commits/{commit_sha}", headers)
    
    if not success or "files" not in data:
        return set()
    
    files = set()
    excluded_dirs = CONFIG["analysis"]["excluded_directories"]
    
    for file_info in data["files"]:
        filename = file_info.get("filename", "")
        
        # 检查是否在排除目录中
        exclude = False
        for excluded_dir in excluded_dirs:
            if filename.startswith(excluded_dir):
                exclude = True
                break
        
        if not exclude and filename:
            files.add(filename)
    
    return files

def analyze_file_changes(headers: Dict[str, str]) -> Dict[str, Dict]:
    """分析文件变更频率"""
    print("获取最近30天的提交...")
    commits = get_recent_commits(headers)
    print(f"找到 {len(commits)} 个提交")
    
    # 统计文件变更次数
    file_changes = {}
    
    for i, commit in enumerate(commits):
        sha = commit.get("sha")
        if not sha:
            continue
        
        # 显示进度
        if i % 10 == 0:
            print(f"分析提交 {i+1}/{len(commits)}...")
        
        files = get_commit_files(sha, headers)
        
        for filename in files:
            if filename not in file_changes:
                file_changes[filename] = {
                    "count": 0,
                    "last_modified": commit.get("commit", {}).get("author", {}).get("date", "")
                }
            
            file_changes[filename]["count"] += 1
            
            # 更新最后修改时间
            commit_date = commit.get("commit", {}).get("author", {}).get("date", "")
            if commit_date > file_changes[filename]["last_modified"]:
                file_changes[filename]["last_modified"] = commit_date
    
    return file_changes

def format_date(iso_date: str) -> str:
    """格式化日期为YYYY-MM-DD"""
    if not iso_date:
        return ""
    
    try:
        dt = datetime.fromisoformat(iso_date.replace('Z', '+00:00'))
        return dt.strftime("%Y-%m-%d")
    except ValueError:
        return ""

def save_results(file_changes: Dict[str, Dict]) -> None:
    """保存分析结果到CSV文件"""
    # 按变更次数排序
    sorted_files = sorted(
        file_changes.items(),
        key=lambda x: x[1]["count"],
        reverse=True
    )[:CONFIG["analysis"]["output_limit"]]
    
    output_file = CONFIG["output"]["filename"]
    
    with open(output_file, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        
        # 写入表头
        writer.writerow(CONFIG["output"]["columns"])
        
        # 写入数据
        for filename, data in sorted_files:
            writer.writerow([
                filename,
                data["count"],
                format_date(data["last_modified"])
            ])
    
    print(f"\n分析完成！结果已保存到 {output_file}")
    print(f"共分析 {len(file_changes)} 个文件，输出前 {len(sorted_files)} 个变更最频繁的文件")

def main():
    """主函数"""
    print("开始分析React仓库文件变更频率...")
    print(f"时间范围: {CONFIG['analysis']['time_period']}")
    print(f"排除目录: {', '.join(CONFIG['analysis']['excluded_directories'])}")
    
    try:
        headers = get_github_headers()
        
        # 分析文件变更
        file_changes = analyze_file_changes(headers)
        
        if not file_changes:
            print("未找到符合条件的文件变更")
            sys.exit(1)
        
        # 保存结果
        save_results(file_changes)
        
        print("\n分析统计:")
        print(f"- 分析时间段: {CONFIG['analysis']['time_period']}")
        print(f"- 分析提交数: 基于最近提交历史")
        print(f"- 分析文件数: {len(file_changes)}")
        print(f"- 输出文件数: {min(CONFIG['analysis']['output_limit'], len(file_changes))}")
        
    except Exception as e:
        print(f"分析过程中发生错误: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()