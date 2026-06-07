import re
from docx import Document
import os

def format_text(raw):
    s = raw
    # 【关键修改】去掉小数点.，只对,:;!后紧跟字母数字加空格，杜绝3.0变3. 0
    s = re.sub(r'([,:;!])([a-zA-Z0-9])', r'\1 \2', s)
    # 中文 ↔ 英文/数字加空格
    s = re.sub(r'([\u4e00-\u9fa5])([a-zA-Z0-9])', r'\1 \2', s)
    s = re.sub(r'([a-zA-Z0-9])([\u4e00-\u9fa5])', r'\1 \2', s)
    # 数字+英制单位中间空格：3mm →3 mm，不会误伤3.0
    s = re.sub(r'(\d+\.?\d*)([a-zA-ZΩ℃Hz])', r'\1 \2', s)
    # 修复人为空格：3 . 5 →3.5
    s = re.sub(r'(\d) \. (\d)', r'\1.\2', s)
    # 多空格合并单个
    s = re.sub(r'\s+', ' ', s)
    return s

def format_docx(in_file, out_file):
    doc = Document(in_file)

    # 处理正文段落【保留字体格式写法】
    for para in doc.paragraphs:
        full_txt = para.text  # 提取全文纯文本做正则
        new_txt = format_text(full_txt)
        # 清空所有原有run，只留第一个run写入新文字，保住段落格式
        if para.runs:
            for r in para.runs[1:]:
                r.text = ""
            para.runs[0].text = new_txt

    # 处理表格单元格【保留字体】
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    full_txt = p.text
                    new_txt = format_text(full_txt)
                    if p.runs:
                        for r in p.runs[1:]:
                            r.text = ""
                        p.runs[0].text = new_txt
    doc.save(out_file)
    return out_file

if __name__ == "__main__":
    IN_FILE = r"f:\code\solid\biye\OMRDS\src\system2\src\doc\基于代理模型的冰箱抽屉结构优化6-6.docx"
    OUT_FILE = r"f:\code\solid\biye\OMRDS\src\system2\src\doc\基于代理模型的冰箱抽屉结构优化6-6_formatted.docx"
    
    if os.path.exists(IN_FILE):
        result = format_docx(IN_FILE, OUT_FILE)
        print("处理完成，文件已保存：", result)
    else:
        print("输入文件不存在：", IN_FILE)