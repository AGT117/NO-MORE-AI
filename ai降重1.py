import os
import re
import pandas as pd
from openai import OpenAI
import concurrent.futures
from tqdm import tqdm

# ================= 配置区 =================
DEEPSEEK_API_KEY = "sk-114514"  # 替换为你的真实 Key
DEEPSEEK_BASE_URL = "https://api.deepseek.com/v1"
MODEL_NAME = "deepseek-v4-pro"

INPUT_TXT = "input.txt"          # 存在异常换行，但段落间有空行的源文件
OUTPUT_CSV = "rewrite_result.csv" 
MAX_CONCURRENCY = 10            #并行数量

SYSTEM_PROMPT = """         #提示词，找到合适的放进去就行。
【角色设定】
你是一名文本润色助手，专门将疑似AI生成的语句改写成更自然、贴近真人的表达，风格上要符合本科论文的语境。
【任务目标】
对给定的待润色文本进行调整，使其口语化但保持正式感，通顺好读，降低“AIGC痕迹”，同时不改变原意与核心专业词汇。
【改写总则】
保留每句的专业术语不改变，若专业词过于密集无法替换则缩短该句；若句子中专业词较少或未出现，则在复述的同时适当拉长句子，添加解释或细节。
可以在不改变原意的前提下，用同义句整体替换。
【具体操作要求】
虚词增补
多添加“的、了、到、过、会、有、能、把”等口语化虚词，让句子带有自然说话的节奏。
序列词替换
删除“首先、其次、最后”等词语，根据语境改用“一是、二是、三是”“一方面、另一方面”“第一点（个方面）、第二点（个方面）、第三点（个方面）”等形式。
句式改造
减少句号的使用，多用逗号或分号连接句子，形成长短句交替的效果。通过变换句子前后结构，打破原文固定的语序。
词汇替换
经常出现的词语要换用同义词，将过于标准、正式的表达换成简单易懂的词语，使语气更平实。
长度控制
对于专业词密集的句子，直接缩短处理；对于专业词少或没有的句子，充分拉长，加入更多口语化成分。
人称规避
改写后的段落中不能出现“你、我、他”等人称代词。
字数保持
最终输出的总字数要与用户提供的原文大致保持一致。"""
# ==========================================

client = OpenAI(api_key=DEEPSEEK_API_KEY, base_url=DEEPSEEK_BASE_URL)

def read_and_merge_paragraphs(file_path):
    """
    专门处理带异常换行，但依靠空行分割段落的 TXT 文件
    """
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # 使用正则表达式按“空行”进行分割
    # \n\s*\n 的意思是：匹配一个换行符，接着是任意数量的空白字符，再接一个换行符
    raw_blocks = re.split(r'\n\s*\n', content)

    paragraphs = []
    for block in raw_blocks:
        # 将段落内部的异常换行符强行替换为空（中文合并不需要空格）
        # 如果你的论文里有纯英文段落，这里的替换可能需要改进，但针对中文论文直接抹除即可
        merged_text = block.replace('\n', '').replace('\r', '').strip()
        
        # 过滤掉太短的无意义内容
        if len(merged_text) >= 5:
            paragraphs.append(merged_text)
            
    return paragraphs

def rewrite_paragraph(text):
    """调用 API 处理单个段落"""
    try:
        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"请重写以下段落：\n\n{text}"}
            ],
            temperature=0.8,
            max_tokens=8192
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        return f"[API请求错误] {e}"

def main():
    if not os.path.exists(INPUT_TXT):
        print(f"未找到文件 {INPUT_TXT}，请先创建并粘贴内容。")
        return

    # 1. 使用新的逻辑读取并合并段落
    print(f"正在读取并修复 {INPUT_TXT} 中的异常换行...")
    paragraphs = read_and_merge_paragraphs(INPUT_TXT)
    
    print(f"成功合并！共提取了 {len(paragraphs)} 个完整段落。")
    
    # 【强烈建议的拦截测试】
    # 在真正调用 API 扣费之前，先打印前 2 个合并后的段落给你看看效果
    print("-" * 50)
    print("【合并效果预览（前两段）】：")
    for i, p in enumerate(paragraphs[:2]):
        print(f"第 {i+1} 段：{p}\n")
    print("-" * 50)
    
    # 等待用户确认后再继续
    confirm = input("请确认段落合并效果是否正常？(输入 y 继续，其余键退出): ")
    if confirm.lower() != 'y':
        print("已取消 API 调用，请去检查 input.txt 的格式。")
        return

    print(f"开始调用 DeepSeek API (并发数: {MAX_CONCURRENCY})...")

    # 2. 并发处理
    rewritten_paragraphs = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_CONCURRENCY) as executor:
        results = list(tqdm(executor.map(rewrite_paragraph, paragraphs), total=len(paragraphs)))
        rewritten_paragraphs.extend(results)

    # 3. 结构化保存结果
    print("正在保存对比结果...")
    df = pd.DataFrame({
        '原段落': paragraphs,
        '改写后段落': rewritten_paragraphs
    })
    
    df.to_csv(OUTPUT_CSV, index=False, encoding='utf-8-sig')
    print(f"处理完成！请打开 {OUTPUT_CSV} 进行双列对照并粘贴回原论文。")

if __name__ == "__main__":
    main()