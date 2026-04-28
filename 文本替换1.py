import docx
import pandas as pd
import re
import os

def normalize_text(text):
    """
    归一化文本：暴力去除所有空格、换行符、制表符。
    目的：防止因为 Word 中不可见的格式符导致匹配失败。
    """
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
    
    # 1. 构建映射字典 {归一化后的原文本 : 改写后的新文本}
    replace_dict = {}
    for _, row in df.iterrows():
        orig = row['原段落']
        new_text = row['改写后段落']
        
        # 过滤掉空值
        if pd.isna(orig) or pd.isna(new_text):
            continue
            
        # 过滤掉 API 请求失败的行
        if "[API返回为空]" in new_text or "[API请求错误]" in new_text:
            continue 
            
        norm_orig = normalize_text(orig)
        if norm_orig:
            replace_dict[norm_orig] = str(new_text).strip()
            
    print(f"有效替换规则提取完毕，共 {len(replace_dict)} 条待替换段落。")
    print(f"正在打开并扫描原版论文: {word_path} ...")
    
    try:
        doc = docx.Document(word_path)
    except Exception as e:
        print(f"Word 文档打开失败，请确保文件未被占用: {e}")
        return

    replace_count = 0
    
    # 2. 遍历文档中的所有段落进行匹配替换
    for para in doc.paragraphs:
        # 对 Word 中的段落文本也进行无视空格的归一化处理
        norm_para = normalize_text(para.text)
        
        # 如果能在字典里找到完全对应的原段落
        if norm_para in replace_dict:
            # 执行替换！
            # para.text = new_text 会保留首行缩进、行距等段落格式，清空原有的颜色/粗体等内联格式
            para.text = replace_dict[norm_para]
            replace_count += 1
            
    print("-" * 40)
    print(f"替换执行完毕！成功匹配并替换了 {replace_count} 个段落。")
    
    # 3. 保存为新文档，绝对不覆盖原文件
    doc.save(output_path)
    print(f"✅ 全新降重版论文已保存至: {output_path}")
    
    if replace_count < len(replace_dict):
        print(f"\n[提示] 有 {len(replace_dict) - replace_count} 个段落没有在 Word 中被找到。")
        print("原因可能是：你在 txt 里修改了原文的字，或者这些段落存在于 Word 的表格/页眉中（本脚本默认只扫描正文段落）。")

if __name__ == "__main__":
    # 【配置区】
    # 1. 这里必须填你原本干净的论文路径，千万别填 PaperPass 标红的报告！
    WORD_PATH = "毕业论文_v0.1.6.docx" 
    
    # 2. 这是你跑完 API 后生成的对照表
    CSV_PATH = "rewrite_result-dspro3.csv" 
    
    # 3. 最终输出的安全文件名
    OUTPUT_PATH = "毕业论文_v0.1.6_降重替换版.docx" 
    
    auto_replace_in_word(WORD_PATH, CSV_PATH, OUTPUT_PATH)