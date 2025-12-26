#!/usr/bin/env python3
"""
使用PyInstaller构建GUI程序的构建脚本
"""

import os
import sys
import subprocess
import shutil
from pathlib import Path

def main():
    """主构建函数"""
    print("开始构建GUI程序...")
    
    # 项目根目录
    project_root = Path(__file__).parent
    src_file = project_root / "src" / "main.py"
    
    # 检查源文件是否存在
    if not src_file.exists():
        print(f"错误: 源文件 {src_file} 不存在")
        sys.exit(1)
    
    # 构建输出目录
    dist_dir = project_root / "dist"
    build_dir = project_root / "build"
    
    # 清理之前的构建
    if dist_dir.exists():
        print("清理旧的构建目录...")
        shutil.rmtree(dist_dir)
    if build_dir.exists():
        shutil.rmtree(build_dir)
    
    # PyInstaller命令参数
    pyinstaller_args = [
        "pyinstaller",
        "--onefile",           # 打包为单个可执行文件
        # "--windowed",          # GUI程序，不显示控制台窗口
        "--name=PyDevServer",  # 可执行文件名
        "--distpath=dist",     # 输出目录
        "--workpath=build",    # 工作目录
        "--clean",             # 清理临时文件
        str(src_file)          # 入口文件
    ]
    
    # 执行构建
    print("执行PyInstaller构建...")
    try:
        result = subprocess.run(pyinstaller_args, cwd=project_root, check=True, capture_output=True, text=True)
        print("构建输出:")
        print(result.stdout)
        if result.stderr:
            print("警告/错误:")
            print(result.stderr)
    except subprocess.CalledProcessError as e:
        print(f"构建失败: {e}")
        print(f"错误输出: {e.stderr}")
        sys.exit(1)
    
    # 检查构建结果
    exe_file = dist_dir / "PyDevServer.exe"
    if exe_file.exists():
        print(f"构建成功! 可执行文件位于: {exe_file}")
        print(f"文件大小: {exe_file.stat().st_size / 1024 / 1024:.2f} MB")
    else:
        print("构建失败: 未找到可执行文件")
        sys.exit(1)

if __name__ == "__main__":
    main()