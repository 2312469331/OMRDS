# backup_manager_py3.py
import os
import zipfile
import shutil
import fnmatch
from datetime import datetime

# ==================== 配置 ====================
# 备份文件存储目录（当前目录下的 backups 文件夹）
BACKUP_DIR = os.path.join(os.getcwd(), "backups")

# 支持通配符匹配: * 匹配任意字符, ? 匹配单个字符
ITEMS_TO_BACKUP = [
    "data",                 # data目录（完整备份）
    "pareto_csv",           # pareto_csv目录
    "pareto_plots_large",   # pareto_plots_large目录
    "pareto_plots",         # pareto_plots目录
    "plots",                # plots目录
    "logs",                 # logs目录
    "models",               # models目录
    "test/*.csv",           # test目录下所有CSV文件
    "test/*.xlsx",          # test目录下所有Excel文件
    "nx_integration/*.csv", # nx_failures.csv文件
    "mechanical/*.csv"      # 特定文件
]
# ==============================================

def create_backup(delete_after=False, zip_filename=None):
    """创建备份ZIP，可选删除源文件。返回ZIP文件名或None"""
    if zip_filename:
        if not zip_filename.lower().endswith('.zip'):
            zip_filename += '.zip'
    else:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        zip_filename = f"backup_{timestamp}.zip"
    base_dir = os.getcwd()
    
    os.makedirs(BACKUP_DIR, exist_ok=True)
    zip_full_path = os.path.join(BACKUP_DIR, zip_filename)

    print(f"\n当前工作目录: {base_dir}")
    print(f"备份存储目录: {BACKUP_DIR}")
    print(f"正在创建备份文件: {zip_filename}")

    try:
        with zipfile.ZipFile(zip_full_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for item in ITEMS_TO_BACKUP:
                # 检查是否包含通配符
                if '*' in item or '?' in item:
                    # 通配符模式 - 查找匹配的文件
                    pattern = item
                    search_dir = os.path.dirname(pattern) if os.path.dirname(pattern) else '.'
                    file_pattern = os.path.basename(pattern)
                    
                    search_full = os.path.join(base_dir, search_dir)
                    if not os.path.isdir(search_full):
                        print(f"警告: 搜索目录不存在，已跳过 - {search_dir}")
                        continue
                    
                    matched_files = []
                    for root, dirs, files in os.walk(search_full):
                        for file in files:
                            rel_path = os.path.relpath(os.path.join(root, file), base_dir)
                            if fnmatch.fnmatch(rel_path, pattern):
                                matched_files.append(rel_path)
                    
                    if not matched_files:
                        print(f"警告: 未找到匹配文件 - {pattern}")
                        continue
                    
                    for matched in matched_files:
                        full_path = os.path.join(base_dir, matched)
                        zipf.write(full_path, matched)
                        print(f"已添加文件: {matched}")
                else:
                    # 普通路径
                    full_path = os.path.join(base_dir, item)
                    if not os.path.exists(full_path):
                        print(f"警告: 路径不存在，已跳过 - {item}")
                        continue

                    if os.path.isfile(full_path):
                        zipf.write(full_path, item)
                        print(f"已添加文件: {item}")
                    elif os.path.isdir(full_path):
                        for root, dirs, files in os.walk(full_path):
                            for file in files:
                                file_full = os.path.join(root, file)
                                rel_path = os.path.relpath(file_full, base_dir)
                                zipf.write(file_full, rel_path)
                        print(f"已添加文件夹: {item}")
        print(f"备份创建成功: {zip_full_path}")
    except Exception as e:
        print(f"备份失败: {e}")
        return None

    if delete_after:
        print("\n开始清空/删除源文件...")
        for item in ITEMS_TO_BACKUP:
            full_path = os.path.join(base_dir, item)
            if not os.path.exists(full_path):
                continue
            try:
                if os.path.isfile(full_path):
                    os.remove(full_path)
                    print(f"已删除文件: {item}")
                elif os.path.isdir(full_path):
                    # ★★★ 删除文件夹内所有内容，但保留空文件夹（空壳）★★★
                    shutil.rmtree(full_path)          # 递归删除整个文件夹
                    os.makedirs(full_path, exist_ok=True)  # 重建空文件夹
                    print(f"已清空文件夹: {item}")
            except Exception as e:
                print(f"操作失败 {item}: {e}")
        print("源文件清理完成。")

def list_backup(zip_path):
    """列出ZIP中的所有文件"""
    if not os.path.exists(zip_path):
        print(f"错误: 文件 {zip_path} 不存在")
        return None
    with zipfile.ZipFile(zip_path, 'r') as zipf:
        members = zipf.namelist()
    print(f"\n备份内容列表 (共 {len(members)} 项):")
    for m in sorted(members):
        suffix = "/" if m.endswith('/') else ""
        print(f"  [{'DIR' if suffix else 'FILE'}] {m}")
    return members

def restore_backup(zip_path, target_dir=None, select_files=None, overwrite=False):
    """恢复备份"""
    if not os.path.exists(zip_path):
        print(f"错误: 备份文件 {zip_path} 不存在")
        return False

    target_dir = os.path.abspath(target_dir or os.getcwd())
    os.makedirs(target_dir, exist_ok=True)

    with zipfile.ZipFile(zip_path, 'r') as zipf:
        all_members = zipf.namelist()
        if select_files is None:
            members_to_restore = all_members
        else:
            members_to_restore = [m for m in all_members if m in select_files]

        for member in members_to_restore:
            if member.endswith('/'):
                continue
            target_path = os.path.join(target_dir, member)
            os.makedirs(os.path.dirname(target_path), exist_ok=True)

            if os.path.exists(target_path) and not overwrite:
                while True:
                    answer = input(f"文件 {member} 已存在，覆盖？(y/n/a/q): ").strip().lower()
                    if answer == 'y':
                        break
                    elif answer == 'n':
                        print(f"跳过: {member}")
                        break
                    elif answer == 'a':
                        overwrite = True
                        break
                    elif answer == 'q':
                        print("恢复中断。")
                        return False
                    else:
                        print("请输入 y(覆盖), n(跳过), a(全部覆盖), q(退出)")
                if answer == 'n':
                    continue

            with zipf.open(member) as src, open(target_path, 'wb') as dst:
                shutil.copyfileobj(src, dst)
            print(f"已恢复: {member}")
    print("恢复完成。")
    return True

def interactive_menu():
    print("\n" + "="*50)
    print("      备份与恢复工具 (Python 3.12)")
    print("="*50)
    print("1. 创建备份（保留源文件）")
    print("2. 创建备份并删除源文件")
    print("3. 列出备份内容")
    print("4. 恢复备份（完整/选择）")
    print("5. 退出")
    print("="*50)

def main():
    while True:
        interactive_menu()
        choice = input("请选择操作 [1-5]: ").strip()
        if choice == '1':
            custom_name = input("请输入备份文件名（直接回车使用默认名称）: ").strip()
            zip_name = create_backup(delete_after=False, zip_filename=custom_name)
            if zip_name:
                print(f"\n备份文件已保存: {zip_name}")
        elif choice == '2':
            print("\n警告: 此操作会删除源文件/文件夹，请确保已备份到其他地方。")
            confirm = input("确认删除源文件？(yes/no): ").strip().lower()
            if confirm == 'yes':
                custom_name = input("请输入备份文件名（直接回车使用默认名称）: ").strip()
                zip_name = create_backup(delete_after=True, zip_filename=custom_name)
                if zip_name:
                    print(f"\n备份文件已保存: {zip_name}")
            else:
                print("操作取消。")
        elif choice == '3':
            os.makedirs(BACKUP_DIR, exist_ok=True)
            zip_files = [f for f in os.listdir(BACKUP_DIR) if f.endswith('.zip')]
            if not zip_files:
                print("备份目录下没有找到备份文件。")
                continue
            print("\n找到以下备份文件:")
            for i, f in enumerate(zip_files, 1):
                print(f"  {i}. {f}")
            idx = input("请选择要查看的备份序号 (直接回车取消): ").strip()
            if not idx.isdigit():
                continue
            idx = int(idx) - 1
            if 0 <= idx < len(zip_files):
                list_backup(os.path.join(BACKUP_DIR, zip_files[idx]))
            else:
                print("无效序号。")
        elif choice == '4':
            os.makedirs(BACKUP_DIR, exist_ok=True)
            zip_files = [f for f in os.listdir(BACKUP_DIR) if f.endswith('.zip')]
            if not zip_files:
                print("备份目录下没有找到备份文件。")
                continue
            print("\n找到以下备份文件:")
            for i, f in enumerate(zip_files, 1):
                print(f"  {i}. {f}")
            idx = input("请选择要恢复的备份序号 (直接回车取消): ").strip()
            if not idx.isdigit():
                continue
            idx = int(idx) - 1
            if not (0 <= idx < len(zip_files)):
                print("无效序号。")
                continue
            zip_path = os.path.join(BACKUP_DIR, zip_files[idx])

            print("\n恢复选项:")
            print("  a. 完整恢复所有内容")
            print("  b. 选择性恢复（列出内容后输入路径）")
            mode = input("请选择 [a/b]: ").strip().lower()
            if mode == 'a':
                restore_backup(zip_path, target_dir=None, select_files=None, overwrite=False)
            elif mode == 'b':
                members = list_backup(zip_path)
                if not members:
                    continue
                print("\n请输入要恢复的文件/文件夹路径（ZIP内的路径，多个用英文逗号分隔）")
                print("提示: 支持通配符匹配，如 *.csv, data/*.json, test/*.xlsx")
                selection = input("> ").strip()
                if not selection:
                    print("未选择任何内容，取消恢复。")
                    continue
                paths = [p.strip() for p in selection.split(',') if p.strip()]
                all_members = []
                with zipfile.ZipFile(zip_path, 'r') as zipf:
                    all_names = zipf.namelist()
                for p in paths:
                    # 支持通配符匹配 (* 和 ?)
                    # 检查是否包含通配符
                    if '*' in p or '?' in p:
                        matched = [m for m in all_names if fnmatch.fnmatch(m, p)]
                    else:
                        # 匹配文件或目录
                        matched = [m for m in all_names if m == p or (p.endswith('/') and m.startswith(p)) or (not p.endswith('/') and (m == p or m.startswith(p + '/')))]
                        if not matched:
                            p_dir = p if p.endswith('/') else p + '/'
                            matched = [m for m in all_names if m.startswith(p_dir)]
                    if not matched:
                        print(f"警告: 未找到匹配项: {p}")
                    all_members.extend(matched)
                all_members = list(set(all_members))
                if not all_members:
                    print("没有有效的恢复项。")
                    continue
                print(f"将要恢复以下 {len(all_members)} 个项目:")
                for m in sorted(all_members):
                    print(f"  - {m}")
                confirm = input("确认恢复？(y/n): ").strip().lower()
                if confirm == 'y':
                    restore_backup(zip_path, target_dir=None, select_files=all_members, overwrite=False)
                else:
                    print("取消恢复。")
            else:
                print("无效选项。")
        elif choice == '5':
            print("退出。")
            break
        else:
            print("无效输入，请重试。")

if __name__ == "__main__":
    main()