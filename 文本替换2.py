import docx
import pandas as pd
import re
import os

def normalize_text(text):
    """暴力去除所有空白字符，解决不可见格式符干扰"""
    if not isinstance(text, str):
        return ""
    return re.sub(r'\s+', '', text)

def auto_replace_in_word(word_path, csv_path, output_path):
    if not os.path.exists(word_path):
        print(f"错误：找不到 Word 文档 '{word_path}'")
        return
    if not os.path.exists(csv_path):
        print(f"错误：找不到 CSV 文件 '{csv_path}'")
        return

    print(f"正在加载替换对照表: {csv_path} ...")
    df = pd.read_csv(csv_path)
    
    replace_dict = {}
    for _, row in df.iterrows():
        orig = row['原段落']
        new_text = row['改写后段落']
        
        if pd.isna(orig) or pd.isna(new_text):
            continue
        if "[API返回为空]" in new_text or "[API请求错误]" in new_text:
            continue 
            
        norm_orig = normalize_text(orig)
        if norm_orig:
            replace_dict[norm_orig] = str(new_text).strip()
            
    print(f"提取出 {len(replace_dict)} 条有效替换规则。")
    print(f"正在深度扫描原版论文 (包含正文与表格): {word_path} ...")
    
    try:
        doc = docx.Document(word_path)
    except Exception as e:
        print(f"Word 文档打开失败: {e}")
        return

    replace_count = 0
    
    # ================= 核心升级 =================
    # 动作 1：扫描正文段落
    for para in doc.paragraphs:
        norm_para = normalize_text(para.text)
        if norm_para in replace_dict:
            para.text = replace_dict[norm_para]
            replace_count += 1
            # 为了防止同一个句子在文中出现多次导致字典被消耗，这里不删除 key
            
    # 动作 2：深度扫描所有表格中的单元格
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for para in cell.paragraphs:
                    norm_para = normalize_text(para.text)
                    if norm_para in replace_dict:
                        para.text = replace_dict[norm_para]
                        replace_count += 1
    # ============================================
                        
    print("-" * 40)
    print(f"替换执行完毕！总计匹配并替换了 {replace_count} 个位置。")
    
    doc.save(output_path)
    print(f"✅ 全新降重版论文已保存至: {output_path}")
    
    # 统计遗漏项
    if replace_count < len(replace_dict):
        print(f"\n[提示] 依然有少部分段落未能匹配。")
        print("这通常是因为：原 Word 文档中使用了‘软回车(Shift+Enter)’将一个视觉段落切碎了。")
        print("这极少部分请在导出的新 Word 中使用 Ctrl+F 手动替换。")

if __name__ == "__main__":
    # 配置区
    WORD_PATH = "毕业论文_v0.1.6.docx" # 使用你之前洗好的纯净版
    CSV_PATH = "rewrite_result-dspro3.csv" 
    OUTPUT_PATH = "毕业论文_终极替换版.docx" 
    
    auto_replace_in_word(WORD_PATH, CSV_PATH, OUTPUT_PATH)